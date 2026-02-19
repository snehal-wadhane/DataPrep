from pydantic import BaseModel
from typing import Optional, List, Any, Dict
from datetime import datetime
from app.models.image_job import ImageJobStatus


class PipelineConfig(BaseModel):
    resize_width: int = 224
    resize_height: int = 224
    noise_method: str = "gaussian"   # none / gaussian / median / bilateral
    noise_kernel: int = 5
    color_space: str = "rgb"         # rgb / grayscale / hsv / lab
    segmentation_method: str = "otsu"  # otsu / canny / both
    features: List[str] = ["pixel", "color_histogram", "statistical"]
    detect_faces: bool = True
    detect_contours: bool = True
    dominant_colors: bool = True


class ImageJobCreate(BaseModel):
    dataset_id: int
    config: Optional[PipelineConfig] = None


class ImageJobOut(BaseModel):
    id: int
    dataset_id: int
    owner_id: int
    status: ImageJobStatus
    progress: int
    pipeline_config: Optional[Any]
    stage_results: Optional[Any]
    output_csv_path: Optional[str]
    error_message: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True
