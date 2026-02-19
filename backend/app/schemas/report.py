from pydantic import BaseModel
from typing import Optional, Any
from datetime import datetime
from app.models.report import ReportStatus, ReportTemplate


class ReportCreate(BaseModel):
    dataset_id: int
    estimation_id: Optional[int] = None
    title: str
    template: ReportTemplate = ReportTemplate.standard
    language: str = "en"


class ReportOut(BaseModel):
    id: int
    dataset_id: int
    estimation_id: Optional[int]
    owner_id: int
    title: str
    template: ReportTemplate
    language: str
    status: ReportStatus
    pdf_path: Optional[str]
    docx_path: Optional[str]
    pptx_path: Optional[str]
    narrative: Optional[str]
    sections: Optional[Any]
    error_message: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True
