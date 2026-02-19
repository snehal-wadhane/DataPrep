from sqlalchemy import Column, Integer, String, DateTime, JSON, ForeignKey, Text, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from app.database import Base


class ReportStatus(str, enum.Enum):
    pending = "pending"
    generating = "generating"
    done = "done"
    error = "error"


class ReportTemplate(str, enum.Enum):
    standard = "standard"
    executive = "executive"
    detailed = "detailed"
    government = "government"


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(Integer, ForeignKey("datasets.id"), nullable=False)
    estimation_id = Column(Integer, ForeignKey("estimations.id"), nullable=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    title = Column(String, nullable=False)
    template = Column(Enum(ReportTemplate), default=ReportTemplate.standard)
    language = Column(String, default="en")
    status = Column(Enum(ReportStatus), default=ReportStatus.pending)

    # File paths
    pdf_path = Column(String, nullable=True)
    docx_path = Column(String, nullable=True)
    pptx_path = Column(String, nullable=True)

    # Content
    narrative = Column(Text, nullable=True)
    sections = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)

    owner = relationship("User", back_populates="reports")
    dataset = relationship("Dataset", back_populates="reports")

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
