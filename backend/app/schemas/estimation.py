from pydantic import BaseModel
from typing import Optional, List, Any, Dict
from datetime import datetime
from app.models.estimation import EstimationStatus, EstimationModel


class EstimationCreate(BaseModel):
    dataset_id: int
    model_type: EstimationModel
    target_column: Optional[str] = None
    feature_columns: Optional[List[str]] = None
    config: Optional[Dict[str, Any]] = None


class EstimationOut(BaseModel):
    id: int
    dataset_id: int
    owner_id: int
    model_type: EstimationModel
    target_column: Optional[str]
    feature_columns: Optional[Any]
    config: Optional[Any]
    status: EstimationStatus
    progress: int
    predictions: Optional[Any]
    metrics: Optional[Any]
    feature_importance: Optional[Any]
    scenario_analysis: Optional[Any]
    charts_data: Optional[Any]
    summary: Optional[str]
    error_message: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True
