import os
import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User, UserRole
from app.models.dataset import Dataset, DatasetStatus, FileType
from app.models.image_job import ImageJob, ImageJobStatus
from app.schemas.image_job import ImageJobCreate, ImageJobOut
from app.core.auth import get_current_user, require_analyst_or_admin
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/image-processing", tags=["Image Processing"])


@router.post("/", response_model=ImageJobOut, status_code=201)
def create_image_job(
    payload: ImageJobCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_analyst_or_admin),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if not ds:
        raise HTTPException(404, "Dataset not found")
    if current_user.role != UserRole.admin and ds.owner_id != current_user.id:
        raise HTTPException(403, "Access denied")

    file_type_val = ds.file_type.value if hasattr(ds.file_type, "value") else str(ds.file_type)
    if file_type_val != "image":
        raise HTTPException(400, f"Dataset must be file_type=image (got '{file_type_val}')")

    status_val = ds.status.value if hasattr(ds.status, "value") else str(ds.status)
    if status_val != "cleaned":
        raise HTTPException(
            400,
            f"Dataset must be status=cleaned before running image pipeline "
            f"(current status: {status_val})"
        )

    cfg = payload.config.model_dump() if payload.config else {}

    job = ImageJob(
        dataset_id=payload.dataset_id,
        owner_id=current_user.id,
        pipeline_config=cfg,
        status=ImageJobStatus.pending,
        progress=0,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    from app.services.image_processor import run_image_pipeline
    background_tasks.add_task(run_image_pipeline, job.id, settings.DATABASE_URL)
    logger.info(f"ImageJob {job.id} queued for dataset {job.dataset_id}")
    return job


@router.get("/", response_model=List[ImageJobOut])
def list_image_jobs(
    dataset_id: Optional[int] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(ImageJob)
    if current_user.role != UserRole.admin:
        q = q.filter(ImageJob.owner_id == current_user.id)
    if dataset_id:
        q = q.filter(ImageJob.dataset_id == dataset_id)
    return q.order_by(ImageJob.created_at.desc()).all()


@router.get("/{job_id}", response_model=ImageJobOut)
def get_image_job(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(ImageJob).filter(ImageJob.id == job_id).first()
    if not job:
        raise HTTPException(404, "Image job not found")
    if current_user.role != UserRole.admin and job.owner_id != current_user.id:
        raise HTTPException(403, "Access denied")
    return job


@router.delete("/{job_id}", status_code=204)
def delete_image_job(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(ImageJob).filter(ImageJob.id == job_id).first()
    if not job:
        raise HTTPException(404, "Image job not found")
    if current_user.role != UserRole.admin and job.owner_id != current_user.id:
        raise HTTPException(403, "Access denied")

    if job.output_csv_path and os.path.exists(job.output_csv_path):
        try:
            os.remove(job.output_csv_path)
        except OSError:
            pass

    db.delete(job)
    db.commit()


@router.get("/{job_id}/download")
def download_image_features(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(ImageJob).filter(ImageJob.id == job_id).first()
    if not job:
        raise HTTPException(404, "Image job not found")
    if current_user.role != UserRole.admin and job.owner_id != current_user.id:
        raise HTTPException(403, "Access denied")
    if not job.output_csv_path or not os.path.exists(job.output_csv_path):
        raise HTTPException(404, "Output CSV not found — pipeline may not have completed")

    filename = f"image_features_{job_id}.csv"
    return FileResponse(
        path=job.output_csv_path,
        media_type="text/csv",
        filename=filename,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
