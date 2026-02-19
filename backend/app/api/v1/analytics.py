from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.models.user import User, UserRole
from app.models.dataset import Dataset, AnomalyFlag, DatasetStatus
from app.models.estimation import Estimation
from app.models.report import Report
from app.core.auth import get_current_user
from datetime import datetime, timedelta

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/dashboard")
def dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    is_admin = current_user.role == UserRole.admin

    ds_q = db.query(Dataset) if is_admin else db.query(Dataset).filter(Dataset.owner_id == current_user.id)
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

    total_datasets   = ds_q.count()
    datasets_today   = ds_q.filter(Dataset.created_at >= today).count()

    avg_quality = db.query(func.avg(Dataset.quality_score)).scalar()
    avg_quality = round(float(avg_quality or 0), 1)

    anom_q = db.query(AnomalyFlag)
    if not is_admin:
        anom_q = anom_q.join(Dataset).filter(Dataset.owner_id == current_user.id)
    total_anomalies = anom_q.count()
    pending_review  = anom_q.filter(AnomalyFlag.status == "pending").count()

    rep_q = db.query(Report) if is_admin else db.query(Report).filter(Report.owner_id == current_user.id)
    total_reports = rep_q.count()

    # Estimated analyst hours saved (rough estimate: 30 min per dataset)
    hours_saved = round(total_datasets * 0.5, 1)

    # Recent activity
    recent_ds = ds_q.order_by(Dataset.created_at.desc()).limit(10).all()
    activity = []
    for ds in recent_ds:
        activity.append({
            "dataset_id": ds.id,
            "dataset_name": ds.name,
            "action": ds.status.value,
            "timestamp": ds.updated_at.isoformat() if ds.updated_at else ds.created_at.isoformat(),
        })

    # Anomaly breakdown by type
    anom_by_type = []
    if is_admin:
        rows = db.query(AnomalyFlag.anomaly_type, func.count(AnomalyFlag.id)).group_by(AnomalyFlag.anomaly_type).all()
    else:
        rows = (db.query(AnomalyFlag.anomaly_type, func.count(AnomalyFlag.id))
                .join(Dataset).filter(Dataset.owner_id == current_user.id)
                .group_by(AnomalyFlag.anomaly_type).all())
    for anomaly_type, count in rows:
        anom_by_type.append({"type": anomaly_type or "unknown", "count": count})

    return {
        "total_datasets": total_datasets,
        "datasets_today": datasets_today,
        "avg_quality_score": avg_quality,
        "total_anomalies": total_anomalies,
        "pending_review": pending_review,
        "total_reports": total_reports,
        "hours_saved": hours_saved,
        "recent_activity": activity,
        "anomaly_breakdown": anom_by_type,
    }


@router.get("/quality-trend")
def quality_trend(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Dataset)
    if current_user.role != UserRole.admin:
        q = q.filter(Dataset.owner_id == current_user.id)

    datasets = (q.filter(Dataset.quality_score != None)
                 .order_by(Dataset.created_at.desc())
                 .limit(20).all())
    datasets = list(reversed(datasets))

    trend = []
    for i, ds in enumerate(datasets):
        trend.append({
            "index": i + 1,
            "dataset_id": ds.id,
            "name": ds.name[:30],
            "quality_score": ds.quality_score,
            "created_at": ds.created_at.isoformat(),
        })
    return {"trend": trend}
