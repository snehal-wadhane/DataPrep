import os
from typing import List
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User, UserRole
from app.models.dataset import Dataset
from app.models.estimation import Estimation
from app.models.report import Report, ReportStatus
from app.schemas.report import ReportCreate, ReportOut
from app.core.auth import get_current_user, require_analyst_or_admin
from app.config import settings

router = APIRouter(prefix="/reports", tags=["Reports"])


def _generate_report_bg(report_id: int, db_url: str):
    import logging, traceback
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker

    log = logging.getLogger("report_generator")
    log.info(f"[RPT-{report_id}] Report generation started")

    bg_engine = create_engine(
        db_url,
        connect_args={"check_same_thread": False} if "sqlite" in db_url else {},
        pool_pre_ping=True,
    )
    if "sqlite" in db_url:
        with bg_engine.connect() as conn:
            conn.execute(text("PRAGMA journal_mode=WAL"))
            conn.execute(text("PRAGMA busy_timeout=10000"))
            conn.commit()

    BgSession = sessionmaker(bind=bg_engine)
    db = BgSession()
    try:
        report = db.query(Report).filter(Report.id == report_id).first()
        if not report:
            return

        report.status = ReportStatus.generating
        db.commit()

        ds = db.query(Dataset).filter(Dataset.id == report.dataset_id).first()
        estimation_data = None
        if report.estimation_id:
            est = db.query(Estimation).filter(Estimation.id == report.estimation_id).first()
            if est and est.metrics:
                estimation_data = {
                    "model_used": est.model_type.value,
                    "metrics": est.metrics,
                    "scenario_analysis": est.scenario_analysis,
                    "feature_importance": est.feature_importance,
                }

        dataset_info = {
            "name": ds.name,
            "row_count": ds.row_count or 0,
            "column_count": ds.column_count or 0,
            "quality_score": ds.quality_score or 0,
            "null_pct_before": ds.null_percentage_before or 0,
            "null_pct_after": ds.null_percentage_after or 0,
        }

        schema_info = ds.schema_info or []

        anomaly_flags_raw = [
            {
                "row_index": f.row_index,
                "column": f.column_name,
                "value": f.value,
                "reason": f.reason,
                "severity": f.severity.value if hasattr(f.severity, "value") else f.severity,
                "anomaly_type": f.anomaly_type,
            }
            for f in ds.anomaly_records[:50]
        ]

        from app.services.reporter import generate_report
        paths = generate_report(
            output_dir=settings.OUTPUT_DIR,
            report_id=report_id,
            dataset_info=dataset_info,
            schema_info=schema_info,
            cleaning_log=ds.cleaning_log or [],
            anomaly_flags=anomaly_flags_raw,
            estimation=estimation_data,
            template=report.template.value,
            language=report.language,
        )

        report.pdf_path  = paths.get("pdf")
        report.docx_path = paths.get("docx")
        report.pptx_path = paths.get("pptx")
        report.narrative = paths.get("narrative")
        report.sections  = paths.get("sections")
        report.status    = ReportStatus.done
        db.commit()
        log.info(f"[RPT-{report_id}] Done")

    except Exception as e:
        log.error(f"[RPT-{report_id}] EXCEPTION: {e}\n{traceback.format_exc()}")
        try:
            db.rollback()
            report = db.query(Report).filter(Report.id == report_id).first()
            if report:
                report.status = ReportStatus.error
                report.error_message = str(e)[:500]
                db.commit()
        except Exception as inner:
            log.error(f"[RPT-{report_id}] Could not save error: {inner}")
    finally:
        db.close()
        bg_engine.dispose()


@router.post("/", response_model=ReportOut, status_code=201)
def create_report(
    payload: ReportCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_analyst_or_admin),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if not ds:
        raise HTTPException(404, "Dataset not found")
    if current_user.role != UserRole.admin and ds.owner_id != current_user.id:
        raise HTTPException(403, "Access denied")

    report = Report(
        dataset_id=payload.dataset_id,
        estimation_id=payload.estimation_id,
        owner_id=current_user.id,
        title=payload.title,
        template=payload.template,
        language=payload.language,
        status=ReportStatus.pending,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    background_tasks.add_task(_generate_report_bg, report.id, settings.DATABASE_URL)
    return report


@router.get("/", response_model=List[ReportOut])
def list_reports(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Report)
    if current_user.role != UserRole.admin:
        q = q.filter(Report.owner_id == current_user.id)
    return q.order_by(Report.created_at.desc()).all()


@router.get("/{report_id}", response_model=ReportOut)
def get_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(404, "Report not found")
    if current_user.role != UserRole.admin and report.owner_id != current_user.id:
        raise HTTPException(403, "Access denied")
    return report


@router.get("/{report_id}/download/{format}")
def download_report(
    report_id: int,
    format: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(404, "Report not found")
    if current_user.role != UserRole.admin and report.owner_id != current_user.id:
        raise HTTPException(403, "Access denied")

    path_map = {
        "pdf":  (report.pdf_path,  "application/pdf", ".pdf"),
        "docx": (report.docx_path, "application/vnd.openxmlformats-officedocument.wordprocessingml.document", ".docx"),
        "pptx": (report.pptx_path, "application/vnd.openxmlformats-officedocument.presentationml.presentation", ".pptx"),
    }

    if format not in path_map:
        raise HTTPException(400, "Format must be pdf, docx, or pptx")

    file_path, media_type, ext = path_map[format]
    if not file_path or not os.path.exists(file_path):
        raise HTTPException(404, f"{format.upper()} file not yet generated")

    filename = f"report_{report_id}_{report.title[:30]}{ext}".replace(" ", "_")
    return FileResponse(file_path, media_type=media_type, filename=filename)


@router.post("/{report_id}/regenerate", response_model=ReportOut)
def regenerate_report(
    report_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_analyst_or_admin),
    db: Session = Depends(get_db),
):
    """Delete old generated files and re-run report generation with the current code."""
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(404, "Report not found")
    if current_user.role != UserRole.admin and report.owner_id != current_user.id:
        raise HTTPException(403, "Access denied")

    # Delete old files so stale files aren't served during regeneration
    for path in [report.pdf_path, report.docx_path, report.pptx_path]:
        if path and os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass

    report.status       = ReportStatus.pending
    report.pdf_path     = None
    report.docx_path    = None
    report.pptx_path    = None
    report.error_message = None
    db.commit()
    db.refresh(report)

    background_tasks.add_task(_generate_report_bg, report.id, settings.DATABASE_URL)
    return report
