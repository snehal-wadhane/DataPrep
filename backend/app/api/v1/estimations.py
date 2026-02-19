import os
import logging
import traceback
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User, UserRole
from app.models.dataset import Dataset, DatasetStatus
from app.models.estimation import Estimation, EstimationStatus
from app.schemas.estimation import EstimationCreate, EstimationOut
from app.core.auth import get_current_user, require_analyst_or_admin
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/estimations", tags=["Estimations"])


def _run_estimation_bg(estimation_id: int, db_url: str):
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker

    log = logging.getLogger("estimation_runner")
    log.info(f"[EST-{estimation_id}] Background task started")

    engine = create_engine(
        db_url,
        connect_args={"check_same_thread": False} if "sqlite" in db_url else {},
        pool_pre_ping=True,
    )

    # Enable WAL mode for SQLite to avoid locking conflicts
    if "sqlite" in db_url:
        with engine.connect() as conn:
            conn.execute(text("PRAGMA journal_mode=WAL"))
            conn.execute(text("PRAGMA busy_timeout=15000"))
            conn.commit()

    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()

    try:
        est = db.query(Estimation).filter(Estimation.id == estimation_id).first()
        if not est:
            log.error(f"[EST-{estimation_id}] Estimation record not found")
            return

        est.status = EstimationStatus.running
        est.progress = 10
        db.commit()
        log.info(f"[EST-{estimation_id}] Status → running, model={est.model_type}")

        # Load dataset
        ds = db.query(Dataset).filter(Dataset.id == est.dataset_id).first()
        if not ds:
            raise ValueError(f"Dataset {est.dataset_id} not found")

        file_path = ds.cleaned_file_path or ds.file_path
        if not file_path or not os.path.exists(file_path):
            raise ValueError(
                f"Dataset file not found at '{file_path}'. "
                "Ensure the dataset has been fully processed (status: cleaned)."
            )

        import pandas as pd
        if file_path.endswith(".csv"):
            df = pd.read_csv(file_path)
        else:
            from app.services.parser import parse_file
            result = parse_file(file_path, ds.original_filename)
            if not result["success"]:
                raise ValueError(f"Could not load dataset: {result.get('error')}")
            df = result["df"]

        log.info(f"[EST-{estimation_id}] Loaded data: {len(df)} rows × {len(df.columns)} cols")

        if df.empty:
            raise ValueError("Dataset is empty — cannot run estimation")

        est.progress = 40
        db.commit()

        # Get model type as plain string (handles both enum member and raw string)
        model_type = est.model_type.value if hasattr(est.model_type, "value") else str(est.model_type)

        import re

        def _normalize_col(name: str) -> str:
            """Apply the same normalization as clean_columns() in the cleaner service."""
            n = re.sub(r"[^\w]", "_", str(name))
            n = re.sub(r"_+", "_", n).strip("_").lower()
            return n

        # Validate columns exist; fall back to normalized name for backward compatibility
        if est.target_column and est.target_column not in df.columns:
            normalized = _normalize_col(est.target_column)
            if normalized in df.columns:
                log.info(
                    f"[EST-{estimation_id}] target_column '{est.target_column}' "
                    f"auto-normalized to '{normalized}'"
                )
                est.target_column = normalized
            else:
                raise ValueError(
                    f"Target column '{est.target_column}' not found in dataset. "
                    f"Available columns: {', '.join(df.columns[:10])}"
                )
        if est.feature_columns:
            resolved = []
            missing = []
            for c in est.feature_columns:
                if c in df.columns:
                    resolved.append(c)
                else:
                    norm = _normalize_col(c)
                    if norm in df.columns:
                        log.info(f"[EST-{estimation_id}] feature column '{c}' auto-normalized to '{norm}'")
                        resolved.append(norm)
                    else:
                        missing.append(c)
            if missing:
                raise ValueError(f"Feature columns not found: {', '.join(missing)}")
            est.feature_columns = resolved

        from app.services.estimator import run_estimation
        log.info(f"[EST-{estimation_id}] Running {model_type} estimation")

        result = run_estimation(
            df=df,
            model_type=model_type,
            target_col=est.target_column,
            feature_cols=est.feature_columns,
            config=est.config or {},
        )

        log.info(f"[EST-{estimation_id}] Estimation done. metrics={result.get('metrics')}")

        est.progress = 90
        est.predictions       = result.get("predictions")
        est.metrics           = result.get("metrics")
        est.feature_importance = result.get("feature_importance")
        est.scenario_analysis  = result.get("scenario_analysis")
        est.charts_data = {
            "historical": result.get("historical"),
            "forecast":   result.get("forecast"),
            "ci_lower":   result.get("ci_lower"),
            "ci_upper":   result.get("ci_upper"),
            "items":      result.get("items"),            # BOQ line items
        }
        est.summary  = _build_summary(result)
        est.status   = EstimationStatus.done
        est.progress = 100
        db.commit()
        log.info(f"[EST-{estimation_id}] DONE")

    except Exception as e:
        log.error(f"[EST-{estimation_id}] EXCEPTION: {e}\n{traceback.format_exc()}")
        try:
            db.rollback()
            est = db.query(Estimation).filter(Estimation.id == estimation_id).first()
            if est:
                est.status = EstimationStatus.error
                est.error_message = str(e)[:500]
                db.commit()
        except Exception as inner:
            log.error(f"[EST-{estimation_id}] Could not save error status: {inner}")
    finally:
        db.close()
        engine.dispose()


def _build_summary(result: dict) -> str:
    model = result.get("model_used", "model")
    metrics = result.get("metrics", {})
    r2        = metrics.get("r2")
    rmse      = metrics.get("rmse")
    slope     = metrics.get("trend_slope")
    cols      = metrics.get("columns_analyzed")
    items     = metrics.get("line_items")
    scenario  = result.get("scenario_analysis", {})

    parts = [f"Model: {model}"]
    if r2 is not None:
        parts.append(f"R²={r2}")
    if rmse is not None:
        parts.append(f"RMSE={rmse}")
    if slope is not None:
        parts.append(f"Trend slope={slope}")
    if cols is not None:
        parts.append(f"{cols} columns analyzed")
    if items is not None:
        parts.append(f"{items} line items")
    if scenario:
        base = scenario.get("base") or scenario.get("grand_total")
        if base is not None:
            parts.append(f"Base estimate: {base:,.2f}" if isinstance(base, (int, float)) else f"Base: {base}")
    return " | ".join(parts)


@router.post("/", response_model=EstimationOut, status_code=201)
def create_estimation(
    payload: EstimationCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_analyst_or_admin),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if not ds:
        raise HTTPException(404, "Dataset not found")
    if current_user.role != UserRole.admin and ds.owner_id != current_user.id:
        raise HTTPException(403, "Access denied")
    if ds.status not in (DatasetStatus.parsed, DatasetStatus.cleaned):
        raise HTTPException(
            400,
            f"Dataset must be parsed or cleaned before running estimation "
            f"(current status: {ds.status}). Please wait for processing to complete."
        )

    # Validate target column exists if specified
    if payload.target_column and ds.schema_info:
        known_cols = [c["name"] for c in ds.schema_info]
        if payload.target_column not in known_cols:
            raise HTTPException(
                400,
                f"Column '{payload.target_column}' not found in dataset. "
                f"Available: {', '.join(known_cols[:10])}"
            )

    est = Estimation(
        dataset_id=payload.dataset_id,
        owner_id=current_user.id,
        model_type=payload.model_type,
        target_column=payload.target_column,
        feature_columns=payload.feature_columns,
        config=payload.config,
        status=EstimationStatus.pending,
        progress=0,
    )
    db.add(est)
    db.commit()
    db.refresh(est)

    background_tasks.add_task(_run_estimation_bg, est.id, settings.DATABASE_URL)
    logger.info(f"Estimation {est.id} queued for dataset {est.dataset_id} model={est.model_type}")
    return est


@router.get("/", response_model=List[EstimationOut])
def list_estimations(
    dataset_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Estimation)
    if current_user.role != UserRole.admin:
        q = q.filter(Estimation.owner_id == current_user.id)
    if dataset_id:
        q = q.filter(Estimation.dataset_id == dataset_id)
    return q.order_by(Estimation.created_at.desc()).all()


@router.get("/{estimation_id}", response_model=EstimationOut)
def get_estimation(
    estimation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    est = db.query(Estimation).filter(Estimation.id == estimation_id).first()
    if not est:
        raise HTTPException(404, "Estimation not found")
    if current_user.role != UserRole.admin and est.owner_id != current_user.id:
        raise HTTPException(403, "Access denied")
    return est
