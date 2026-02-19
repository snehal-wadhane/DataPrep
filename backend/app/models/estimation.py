from sqlalchemy import Column, Integer, String, Float, DateTime, JSON, ForeignKey, Text, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from app.database import Base


class EstimationStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    done = "done"
    error = "error"


class EstimationModel(str, enum.Enum):
    regression = "regression"
    time_series = "time_series"
    statistical = "statistical"
    boq = "boq"


class Estimation(Base):
    __tablename__ = "estimations"

    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(Integer, ForeignKey("datasets.id"), nullable=False)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    model_type = Column(Enum(EstimationModel), nullable=False)
    target_column = Column(String, nullable=True)
    feature_columns = Column(JSON, nullable=True)
    config = Column(JSON, nullable=True)

    status = Column(Enum(EstimationStatus), default=EstimationStatus.pending)
    progress = Column(Integer, default=0)

    # Results
    predictions = Column(JSON, nullable=True)
    metrics = Column(JSON, nullable=True)
    feature_importance = Column(JSON, nullable=True)
    scenario_analysis = Column(JSON, nullable=True)
    charts_data = Column(JSON, nullable=True)
    summary = Column(Text, nullable=True)

    error_message = Column(Text, nullable=True)

    owner = relationship("User", back_populates="estimations")
    dataset = relationship("Dataset", back_populates="estimations")

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
