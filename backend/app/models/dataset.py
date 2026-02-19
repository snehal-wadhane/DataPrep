from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, JSON, ForeignKey, Text, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from app.database import Base


class DatasetStatus(str, enum.Enum):
    pending = "pending"
    parsing = "parsing"
    parsed = "parsed"
    cleaning = "cleaning"
    cleaned = "cleaned"
    error = "error"


class FileType(str, enum.Enum):
    csv = "csv"
    excel = "excel"
    json = "json"
    xml = "xml"
    yaml = "yaml"
    pdf = "pdf"
    txt = "txt"
    docx = "docx"
    image = "image"
    tsv = "tsv"
    jsonl = "jsonl"


class AnomalySeverity(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"


class AnomalyStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class Dataset(Base):
    __tablename__ = "datasets"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    original_filename = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    cleaned_file_path = Column(String, nullable=True)
    file_type = Column(Enum(FileType), nullable=False)
    file_size = Column(Integer, nullable=False)
    status = Column(Enum(DatasetStatus), default=DatasetStatus.pending)

    # Parsed metadata
    row_count = Column(Integer, nullable=True)
    column_count = Column(Integer, nullable=True)
    schema_info = Column(JSON, nullable=True)        # Column-level metadata
    cleaning_log = Column(JSON, nullable=True)       # Array of cleaning actions
    anomaly_flags = Column(JSON, nullable=True)      # Legacy, use AnomalyFlag table
    quality_score = Column(Float, nullable=True)
    null_percentage_before = Column(Float, nullable=True)
    null_percentage_after = Column(Float, nullable=True)
    duplicate_count = Column(Integer, nullable=True)

    # Preview data
    preview_data = Column(JSON, nullable=True)       # First N rows

    # Error info
    error_message = Column(Text, nullable=True)

    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    owner = relationship("User", back_populates="datasets")
    anomaly_records = relationship("AnomalyFlag", back_populates="dataset", cascade="all, delete-orphan")
    estimations = relationship("Estimation", back_populates="dataset")
    reports = relationship("Report", back_populates="dataset")
    image_jobs = relationship("ImageJob", back_populates="dataset")


class AnomalyFlag(Base):
    __tablename__ = "anomaly_flags"

    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(Integer, ForeignKey("datasets.id"), nullable=False)
    row_index = Column(Integer, nullable=True)
    column_name = Column(String, nullable=True)
    value = Column(String, nullable=True)
    reason = Column(Text, nullable=False)
    severity = Column(Enum(AnomalySeverity), default=AnomalySeverity.medium)
    status = Column(Enum(AnomalyStatus), default=AnomalyStatus.pending)
    fraud_score = Column(Float, nullable=True)
    anomaly_type = Column(String, nullable=True)
    reviewed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    dataset = relationship("Dataset", back_populates="anomaly_records")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    action = Column(String, nullable=False)
    entity_type = Column(String, nullable=True)
    entity_id = Column(Integer, nullable=True)
    details = Column(JSON, nullable=True)
    ip_address = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", back_populates="audit_logs")
