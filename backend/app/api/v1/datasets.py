import os
import uuid
import json
import zipfile
import logging
import traceback
import numpy as np
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User, UserRole
from app.models.dataset import Dataset, AnomalyFlag, AuditLog, DatasetStatus, FileType, AnomalyStatus
from app.schemas.dataset import DatasetOut, DatasetPreview, AnomalyFlagOut, AnomalyReview
from app.core.auth import get_current_user, require_analyst_or_admin
from app.config import settings
from app.services import parser, cleaner, anomaly as anomaly_svc
from datetime import datetime

logger = logging.getLogger(__name__)


def _jsonify(obj):
    """Recursively convert numpy/pandas types to JSON-serializable Python natives."""
    if isinstance(obj, dict):
        return {k: _jsonify(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_jsonify(v) for v in obj]
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        return float(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    return obj


router = APIRouter(prefix="/datasets", tags=["Datasets"])


def _save_upload(file: UploadFile) -> tuple[str, int]:
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    uid = uuid.uuid4().hex
    safe_name = "".join(c for c in file.filename if c.isalnum() or c in "._-")
    dest = os.path.join(settings.UPLOAD_DIR, f"{uid}_{safe_name}")
    size = 0
    with open(dest, "wb") as f:
        while chunk := file.file.read(1024 * 64):
            size += len(chunk)
            if size > settings.max_upload_bytes:
                os.remove(dest)
                raise HTTPException(400, f"File exceeds {settings.MAX_UPLOAD_SIZE_MB}MB limit")
            f.write(chunk)
    return dest, size


def _process_dataset(dataset_id: int, db_url: str):
    """Background processing: parse → clean → detect anomalies."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker

    log = logging.getLogger("dataset_processor")
    log.info(f"[DS-{dataset_id}] Background task started")

    bg_engine = create_engine(
        db_url,
        connect_args={"check_same_thread": False} if "sqlite" in db_url else {},
        pool_pre_ping=True,
    )
    # Enable WAL mode for SQLite so background writes don't conflict
    if "sqlite" in db_url:
        with bg_engine.connect() as conn:
            conn.execute(text("PRAGMA journal_mode=WAL"))
            conn.execute(text("PRAGMA busy_timeout=10000"))
            conn.commit()

    BgSession = sessionmaker(bind=bg_engine)
    db = BgSession()
    try:
        ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not ds:
            log.error(f"[DS-{dataset_id}] Dataset not found in DB")
            return

        # 1. Parse
        log.info(f"[DS-{dataset_id}] Step 1: Parsing {ds.original_filename}")
        ds.status = DatasetStatus.parsing
        db.commit()

        result = parser.parse_file(ds.file_path, ds.original_filename)
        if not result["success"]:
            ds.status = DatasetStatus.error
            ds.error_message = result.get("error", "Parsing failed")
            db.commit()
            log.error(f"[DS-{dataset_id}] Parse failed: {ds.error_message}")
            return

        df = result["df"]
        log.info(f"[DS-{dataset_id}] Parsed OK: {result['row_count']} rows × {result['column_count']} cols")
        ds.row_count    = result["row_count"]
        ds.column_count = result["column_count"]
        ds.schema_info  = _jsonify(result["schema_info"])
        ds.preview_data = _jsonify(result["preview_data"])
        ds.status       = DatasetStatus.parsed
        db.commit()

        # 2. Clean
        log.info(f"[DS-{dataset_id}] Step 2: Cleaning")
        ds.status = DatasetStatus.cleaning
        db.commit()

        log.info(f"[DS-{dataset_id}] Running clean_dataframe...")
        clean_result = cleaner.clean_dataframe(df)
        cleaned_df   = clean_result["df"]
        log.info(f"[DS-{dataset_id}] clean_dataframe done. Quality={clean_result['quality_score']}")

        # Save cleaned CSV
        cleaned_path = os.path.join(settings.UPLOAD_DIR, f"{dataset_id}_cleaned.csv")
        cleaned_df.to_csv(cleaned_path, index=False)
        log.info(f"[DS-{dataset_id}] Cleaned CSV saved: {cleaned_path}")

        ds.cleaned_file_path      = cleaned_path
        ds.cleaning_log           = _jsonify(clean_result["cleaning_log"])
        ds.quality_score          = float(clean_result["quality_score"])
        ds.null_percentage_before = float(clean_result["null_pct_before"])
        ds.null_percentage_after  = float(clean_result["null_pct_after"])
        ds.duplicate_count        = int(clean_result["duplicate_count"])
        ds.preview_data           = _jsonify(cleaned_df.head(100).fillna("").astype(str).to_dict(orient="records"))
        ds.column_count           = len(cleaned_df.columns)
        ds.row_count              = len(cleaned_df)
        # Update schema_info to reflect normalized column names from the cleaned DataFrame
        ds.schema_info            = _jsonify(parser.build_schema_info(cleaned_df))

        # 3. Anomaly detection
        log.info(f"[DS-{dataset_id}] Step 3: Anomaly detection")
        anom_result  = anomaly_svc.run_anomaly_detection(cleaned_df)
        domain_flags = clean_result.get("domain_flags", [])
        all_flags    = anom_result["flags"] + domain_flags
        log.info(f"[DS-{dataset_id}] Anomaly detection done. Flags={len(all_flags)}")

        for flag_data in all_flags[:200]:  # cap at 200
            flag = AnomalyFlag(
                dataset_id=dataset_id,
                row_index=flag_data.get("row_index"),
                column_name=flag_data.get("column"),
                value=str(flag_data.get("value", ""))[:255],
                reason=flag_data.get("reason", "")[:500],
                severity=flag_data.get("severity", "medium"),
                status="pending",
                fraud_score=flag_data.get("fraud_score", 0),
                anomaly_type=flag_data.get("anomaly_type"),
            )
            db.add(flag)

        ds.status = DatasetStatus.cleaned
        db.commit()
        log.info(f"[DS-{dataset_id}] DONE — status=cleaned")

    except Exception as e:
        log.error(f"[DS-{dataset_id}] EXCEPTION: {e}\n{traceback.format_exc()}")
        try:
            db.rollback()
            ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
            if ds:
                ds.status = DatasetStatus.error
                ds.error_message = str(e)[:500]
                db.commit()
        except Exception as inner:
            log.error(f"[DS-{dataset_id}] Could not save error status: {inner}")
    finally:
        db.close()
        bg_engine.dispose()


def _handle_zip_upload(
    zip_path: str,
    owner_id: int,
    db: Session,
    background_tasks: BackgroundTasks,
) -> List[Dataset]:
    """
    Extract a ZIP file and create one Dataset per valid extracted file.
    Skips directories, hidden files, nested ZIPs, and unsupported types.
    Images in the ZIP are each processed as individual image datasets.
    """
    created: List[Dataset] = []
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            members = zf.infolist()
            logger.info(f"ZIP contains {len(members)} entries")

            for member in members:
                # Skip directories
                if member.is_dir():
                    continue

                # Use only the base filename (ignore folder structure inside ZIP)
                filename = os.path.basename(member.filename)

                # Skip hidden/system files
                if not filename or filename.startswith(".") or filename.startswith("__"):
                    continue

                # Only process supported types (not nested ZIPs)
                file_type_str = parser.detect_file_type(filename)
                if file_type_str in ("unknown", "zip"):
                    logger.info(f"ZIP: skipping '{filename}' (unsupported type)")
                    continue

                # Check per-file size limit
                if member.file_size > settings.max_upload_bytes:
                    logger.warning(
                        f"ZIP: skipping '{filename}' — "
                        f"uncompressed size {member.file_size / 1024 / 1024:.1f}MB "
                        f"exceeds {settings.MAX_UPLOAD_SIZE_MB}MB limit"
                    )
                    continue

                # Extract file content
                uid = uuid.uuid4().hex
                safe_name = "".join(c for c in filename if c.isalnum() or c in "._-")
                dest = os.path.join(settings.UPLOAD_DIR, f"{uid}_{safe_name}")

                with zf.open(member) as src:
                    content = src.read()

                with open(dest, "wb") as dst:
                    dst.write(content)

                size = len(content)

                ds = Dataset(
                    name=os.path.splitext(filename)[0],
                    original_filename=filename,
                    file_path=dest,
                    file_type=file_type_str,
                    file_size=size,
                    status=DatasetStatus.pending,
                    owner_id=owner_id,
                )
                db.add(ds)
                db.commit()
                db.refresh(ds)

                background_tasks.add_task(_process_dataset, ds.id, settings.DATABASE_URL)
                created.append(ds)
                logger.info(f"ZIP: extracted and queued '{filename}' as dataset {ds.id}")

    except zipfile.BadZipFile:
        raise HTTPException(400, "Invalid or corrupted ZIP file")

    if not created:
        raise HTTPException(
            400,
            "No processable files found in ZIP. "
            "Supported formats inside ZIP: CSV, Excel, JSON, XML, YAML, PDF, TXT, DOCX, PNG, JPG, TIFF"
        )

    return created


@router.post("/upload", response_model=List[DatasetOut], status_code=201)
async def upload_files(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    current_user: User = Depends(require_analyst_or_admin),
    db: Session = Depends(get_db),
):
    created = []
    for file in files:
        filename_lower = (file.filename or "").lower()
        file_type_str = parser.detect_file_type(file.filename)

        # ── ZIP: extract and process each contained file ──────────────────────
        if file_type_str == "zip":
            dest, _ = _save_upload(file)
            try:
                zip_datasets = _handle_zip_upload(dest, current_user.id, db, background_tasks)
                created.extend(zip_datasets)
                log = AuditLog(
                    user_id=current_user.id,
                    action="upload_zip",
                    entity_type="dataset",
                    entity_id=None,
                    details={
                        "filename": file.filename,
                        "extracted_count": len(zip_datasets),
                        "dataset_ids": [d.id for d in zip_datasets],
                    },
                )
                db.add(log)
                db.commit()
            finally:
                # Always remove the ZIP after extraction
                if os.path.exists(dest):
                    os.remove(dest)
            continue

        # ── Regular file ──────────────────────────────────────────────────────
        if file_type_str == "unknown":
            raise HTTPException(400, f"Unsupported file type: {file.filename}")

        dest, size = _save_upload(file)

        ds = Dataset(
            name=os.path.splitext(file.filename)[0],
            original_filename=file.filename,
            file_path=dest,
            file_type=file_type_str,
            file_size=size,
            status=DatasetStatus.pending,
            owner_id=current_user.id,
        )
        db.add(ds)
        db.commit()
        db.refresh(ds)

        background_tasks.add_task(_process_dataset, ds.id, settings.DATABASE_URL)
        created.append(ds)

        log = AuditLog(
            user_id=current_user.id,
            action="upload",
            entity_type="dataset",
            entity_id=ds.id,
            details={"filename": file.filename},
        )
        db.add(log)
    db.commit()
    return created


@router.get("/", response_model=List[DatasetOut])
def list_datasets(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Dataset)
    if current_user.role != UserRole.admin:
        q = q.filter(Dataset.owner_id == current_user.id)
    q = q.order_by(Dataset.created_at.desc())
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    return items


@router.get("/{dataset_id}", response_model=DatasetOut)
def get_dataset(
    dataset_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(404, "Dataset not found")
    if current_user.role != UserRole.admin and ds.owner_id != current_user.id:
        raise HTTPException(403, "Access denied")
    return ds


@router.get("/{dataset_id}/preview", response_model=DatasetPreview)
def preview_dataset(
    dataset_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(404, "Dataset not found")
    if current_user.role != UserRole.admin and ds.owner_id != current_user.id:
        raise HTTPException(403, "Access denied")

    preview = ds.preview_data or []
    total = len(preview)
    start = (page - 1) * page_size
    end = start + page_size
    rows = preview[start:end]
    columns = list(rows[0].keys()) if rows else []

    return {
        "id": ds.id,
        "name": ds.name,
        "columns": columns,
        "rows": rows,
        "total_rows": ds.row_count or total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/{dataset_id}/anomalies", response_model=List[AnomalyFlagOut])
def get_anomalies(
    dataset_id: int,
    status: Optional[str] = None,
    severity: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(404, "Dataset not found")
    if current_user.role != UserRole.admin and ds.owner_id != current_user.id:
        raise HTTPException(403, "Access denied")

    q = db.query(AnomalyFlag).filter(AnomalyFlag.dataset_id == dataset_id)
    if status:
        q = q.filter(AnomalyFlag.status == status)
    if severity:
        q = q.filter(AnomalyFlag.severity == severity)
    return q.order_by(AnomalyFlag.created_at.desc()).limit(200).all()


@router.post("/{dataset_id}/anomalies/{flag_id}/review")
def review_anomaly(
    dataset_id: int,
    flag_id: int,
    payload: AnomalyReview,
    current_user: User = Depends(require_analyst_or_admin),
    db: Session = Depends(get_db),
):
    flag = db.query(AnomalyFlag).filter(
        AnomalyFlag.id == flag_id, AnomalyFlag.dataset_id == dataset_id
    ).first()
    if not flag:
        raise HTTPException(404, "Anomaly flag not found")

    flag.status = payload.status
    flag.reviewed_by = current_user.id
    flag.reviewed_at = datetime.utcnow()
    db.commit()
    return {"message": f"Flag {flag_id} marked as {payload.status}"}


@router.get("/{dataset_id}/download")
def download_dataset(
    dataset_id: int,
    format: str = Query("cleaned", description="'cleaned' for the cleaned CSV, 'original' for the raw upload"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(404, "Dataset not found")
    if current_user.role != UserRole.admin and ds.owner_id != current_user.id:
        raise HTTPException(403, "Access denied")

    if format == "cleaned" and ds.cleaned_file_path and os.path.exists(ds.cleaned_file_path):
        file_path = ds.cleaned_file_path
        filename = f"{ds.name}_cleaned.csv"
        media_type = "text/csv"
    elif ds.file_path and os.path.exists(ds.file_path):
        file_path = ds.file_path
        filename = ds.original_filename
        media_type = "application/octet-stream"
    else:
        raise HTTPException(404, "File not found on disk")

    return FileResponse(
        path=file_path,
        filename=filename,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/{dataset_id}", status_code=204)
def delete_dataset(
    dataset_id: int,
    current_user: User = Depends(require_analyst_or_admin),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(404, "Dataset not found")
    if current_user.role != UserRole.admin and ds.owner_id != current_user.id:
        raise HTTPException(403, "Access denied")

    # Soft delete: archive files
    archive_dir = os.path.join(settings.UPLOAD_DIR, "archive")
    os.makedirs(archive_dir, exist_ok=True)
    for path in [ds.file_path, ds.cleaned_file_path]:
        if path and os.path.exists(path):
            dest = os.path.join(archive_dir, os.path.basename(path))
            os.rename(path, dest)

    db.delete(ds)
    db.commit()


@router.get("/{dataset_id}/query")
def query_dataset(
    dataset_id: int,
    filters: Optional[str] = Query(None, description="JSON-encoded filter dict"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Human-readable filtering on cleaned data."""
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(404, "Dataset not found")
    if current_user.role != UserRole.admin and ds.owner_id != current_user.id:
        raise HTTPException(403, "Access denied")

    if not ds.cleaned_file_path or not os.path.exists(ds.cleaned_file_path):
        raise HTTPException(400, "Dataset not yet cleaned or file missing")

    import pandas as pd
    df = pd.read_csv(ds.cleaned_file_path)

    if filters:
        try:
            filter_dict = json.loads(filters)
            for col, val in filter_dict.items():
                if col not in df.columns:
                    continue
                if isinstance(val, str) and "-" in val:
                    parts = val.split("-")
                    if len(parts) == 2:
                        try:
                            lo, hi = float(parts[0]), float(parts[1])
                            df = df[pd.to_numeric(df[col], errors="coerce").between(lo, hi)]
                            continue
                        except ValueError:
                            pass
                df = df[df[col].astype(str).str.contains(str(val), case=False, na=False)]
        except Exception:
            pass

    total = len(df)
    start = (page - 1) * page_size
    rows = df.iloc[start:start + page_size].fillna("").astype(str).to_dict(orient="records")
    return {"total": total, "page": page, "page_size": page_size, "rows": rows}
