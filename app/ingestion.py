import os
import logging
import openpyxl
from sqlalchemy.orm import Session

from app.models import AudioJob, JobStatus
from app.tasks import generate_audio_task

logger = logging.getLogger(__name__)


def ingest_excel(file_path: str, db: Session) -> dict:
    """
    Reads the Excel file, inserts AudioJob rows, and queues Celery tasks.

    Returns a summary dict: {total_rows, queued, skipped}
    Skips rows where file_name already exists in DB (idempotent).
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Excel file not found: {file_path}")

    workbook = openpyxl.load_workbook(file_path)
    worksheet = workbook.active

    total = 0
    queued = 0
    skipped = 0

    for row in worksheet.iter_rows(min_row=2, values_only=True):
        # Defensive: skip completely empty rows
        if not row or len(row) < 2:
            continue

        text, file_name = row[0], row[1]

        if not text or not file_name:
            logger.warning(f"Skipping incomplete row: text={text!r}, file_name={file_name!r}")
            continue

        text = str(text).strip()
        file_name = str(file_name).strip()
        total += 1

        # Idempotency check — don't re-queue existing jobs
        existing = db.query(AudioJob).filter(AudioJob.file_name == file_name).first()
        if existing:
            logger.info(f"Skipping duplicate: {file_name}")
            skipped += 1
            continue

        # Insert job row with PENDING status
        job = AudioJob(text=text, file_name=file_name, status=JobStatus.PENDING)
        db.add(job)
        db.flush()  # Get job.id without full commit

        # Queue the Celery task
        generate_audio_task.delay(job.id)
        queued += 1

    db.commit()
    logger.info(f"Ingestion done — total: {total}, queued: {queued}, skipped: {skipped}")
    return {"total_rows": total, "queued": queued, "skipped": skipped}