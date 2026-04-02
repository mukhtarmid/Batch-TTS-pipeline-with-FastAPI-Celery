from pydantic import BaseModel
from datetime import datetime
from app.models import JobStatus


class AudioJobResponse(BaseModel):
    """Returned by the API for each audio job."""
    id: int
    text: str
    file_name: str
    audio_path: str | None
    status: JobStatus
    error: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BatchSubmitResponse(BaseModel):
    """Returned after uploading and queuing an Excel file."""
    message: str
    total_rows: int
    queued: int
    skipped: int  # Rows already in DB (duplicate file_name)