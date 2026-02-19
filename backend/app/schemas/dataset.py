from pydantic import BaseModel
from typing import Optional, List, Any, Dict
from datetime import datetime
from app.models.dataset import DatasetStatus, FileType, AnomalySeverity, AnomalyStatus


class DatasetOut(BaseModel):
    id: int
    name: str
    original_filename: str
    file_type: FileType
    file_size: int
    status: DatasetStatus
    row_count: Optional[int]
    column_count: Optional[int]
    schema_info: Optional[Any]
    cleaning_log: Optional[Any]
    quality_score: Optional[float]
    null_percentage_before: Optional[float]
    null_percentage_after: Optional[float]
    duplicate_count: Optional[int]
    error_message: Optional[str]
    owner_id: int
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


class DatasetPreview(BaseModel):
    id: int
    name: str
    columns: List[str]
    rows: List[Dict[str, Any]]
    total_rows: int
    page: int
    page_size: int


class AnomalyFlagOut(BaseModel):
    id: int
    dataset_id: int
    row_index: Optional[int]
    column_name: Optional[str]
    value: Optional[str]
    reason: str
    severity: AnomalySeverity
    status: AnomalyStatus
    fraud_score: Optional[float]
    anomaly_type: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class AnomalyReview(BaseModel):
    status: AnomalyStatus
    notes: Optional[str] = None
