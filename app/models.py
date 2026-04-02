import datetime
from sqlalchemy import Integer, String, DateTime, Text, Enum
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
import enum


class JobStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"


class AudioJob(Base):
    """
    One row per Excel row.
    Tracks the TTS job from queued → done/failed.
    """
    __tablename__ = "audio_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    # From Excel: Col A
    text: Mapped[str] = mapped_column(Text, nullable=False)

    # From Excel: Col B (original filename, no extension)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)

    # Absolute path to the generated .mp3 on disk
    audio_path: Mapped[str | None] = mapped_column(String(512), nullable=True)

    # Job lifecycle status
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus), default=JobStatus.PENDING, nullable=False
    )

    # Optional error message if status = FAILED
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, default=datetime.datetime.utcnow
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime,
        default=datetime.datetime.utcnow,
        onupdate=datetime.datetime.utcnow,
    )