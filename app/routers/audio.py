import os
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db, SessionLocal
from app.models import AudioJob, JobStatus
from app.schemas import AudioJobResponse, BatchSubmitResponse
from app.ingestion import ingest_excel

router = APIRouter(prefix="/api", tags=["audio"])

# Where uploaded Excel files are saved temporarily
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UPLOAD_DIR = os.path.join(BASE_DIR, "app", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


@router.post("/upload", response_model=BatchSubmitResponse)
async def upload_excel(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """
    Upload an Excel file. Parses rows and queues TTS jobs.
    """
    if not file.filename.endswith((".xlsx", ".xls")):
        raise HTTPException(status_code=400, detail="Only .xlsx or .xls files are accepted.")

    save_path = os.path.join(UPLOAD_DIR, file.filename)
    contents = await file.read()
    with open(save_path, "wb") as f:
        f.write(contents)

    try:
        result = ingest_excel(save_path, db)
    except FileNotFoundError as e:
        raise HTTPException(status_code=500, detail=str(e))

    return BatchSubmitResponse(
        message="Excel processed and jobs queued.",
        total_rows=result["total_rows"],
        queued=result["queued"],
        skipped=result["skipped"],
    )


@router.get("/jobs", response_model=List[AudioJobResponse])
def list_jobs(db: Session = Depends(get_db)):
    """Returns all jobs and their current status."""
    return db.query(AudioJob).order_by(AudioJob.id).all()


@router.get("/jobs/{job_id}", response_model=AudioJobResponse)
def get_job(job_id: int, db: Session = Depends(get_db)):
    """Returns a single job by ID."""
    job = db.query(AudioJob).filter(AudioJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@router.get("/audio/{file_name}")
def serve_audio(file_name: str):
    """
    Serves the generated MP3 file directly.
    Used by the dashboard hover-to-play logic.
    """
    audio_dir = os.path.join(BASE_DIR, "static", "audio")
    file_path = os.path.join(audio_dir, f"{file_name}.mp3")

    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Audio file not found or not yet generated.")

    return FileResponse(
        path=file_path,
        media_type="audio/mpeg",
        filename=f"{file_name}.mp3",
    )