import os
import sys
import types
import logging
import tempfile

# ── Typeguard patch (carried from your working main.py) ──────────────────────
fake_typeguard = types.ModuleType("typeguard")
fake_typeguard.typechecked = lambda x: x
fake_typeguard.check_argument_types = lambda *a, **k: True
fake_typeguard.check_return_type = lambda *a, **k: True
sys.modules["typeguard"] = fake_typeguard

os.environ["TYPEGUARD_DISABLE"] = "true"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_OFFLINE"] = "1"
# ─────────────────────────────────────────────────────────────────────────────

import soundfile as sf
from pydub import AudioSegment
import shutil
from celery import Celery
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import AudioJob, JobStatus

AudioSegment.converter = shutil.which("ffmpeg") or r"C:\ffmpeg\ffmpeg-8.1-essentials_build\bin\ffmpeg.exe"

logger = logging.getLogger(__name__)

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_PATH = os.path.join(BASE_DIR, "soprano_model_weights")
AUDIO_OUTPUT_DIR = os.path.join(BASE_DIR, "static", "audio")
os.makedirs(AUDIO_OUTPUT_DIR, exist_ok=True)

# ── Celery app ────────────────────────────────────────────────────────────────
celery_app = Celery(
    "tts_pipeline",
    broker="redis://localhost:6379/0",
    backend="redis://localhost:6379/0",
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    # Prevent multiple workers from loading the model simultaneously
    worker_concurrency=1,
    worker_pool="solo",
)

# ── Model singleton (same pattern as your working code) ──────────────────────
class PipelineCache:
    _model = None

    @classmethod
    def get_model(cls):
        if cls._model is None:
            logger.info("Loading Soprano model — this may take a moment...")
            from soprano import SopranoTTS
            cls._model = SopranoTTS(
                model_path=MODEL_PATH,
                backend="transformers",
                device="auto",
            )
            logger.info("Soprano model loaded.")
        return cls._model


# ── Core conversion logic ─────────────────────────────────────────────────────
def _generate_mp3(text: str, output_mp3_path: str) -> None:
    """
    1. Run Soprano inference → numpy array at 32kHz
    2. Write to a temp WAV file
    3. Convert WAV → MP3 via pydub + ffmpeg
    4. Delete the temp WAV
    """
    model = PipelineCache.get_model()
    audio_data = model.infer(text)

    # Write temp WAV
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_wav_path = tmp.name

    try:
        sf.write(tmp_wav_path, audio_data, 32000)
        audio_segment = AudioSegment.from_wav(tmp_wav_path)
        audio_segment.export(output_mp3_path, format="mp3", bitrate="128k")
        logger.info(f"MP3 saved: {output_mp3_path}")
    finally:
        if os.path.exists(tmp_wav_path):
            os.remove(tmp_wav_path)


# ── Celery task ───────────────────────────────────────────────────────────────
@celery_app.task(bind=True, max_retries=2, default_retry_delay=10)
def generate_audio_task(self, job_id: int):
    """
    Picks up a job by ID, generates MP3, updates DB status.
    Retries up to 2 times on transient errors.
    """
    db: Session = SessionLocal()
    try:
        job = db.query(AudioJob).filter(AudioJob.id == job_id).first()
        if not job:
            logger.error(f"Job {job_id} not found in DB.")
            return

        # Mark as processing
        job.status = JobStatus.PROCESSING
        db.commit()

        output_path = os.path.join(AUDIO_OUTPUT_DIR, f"{job.file_name}.mp3")
        _generate_mp3(job.text, output_path)

        # Mark as done
        job.audio_path = output_path
        job.status = JobStatus.DONE
        db.commit()

    except Exception as exc:
        logger.error(f"Job {job_id} failed: {exc}")
        try:
            job = db.query(AudioJob).filter(AudioJob.id == job_id).first()
            if job:
                job.status = JobStatus.FAILED
                job.error = str(exc)
                db.commit()
        except Exception:
            pass
        # Retry on transient errors
        raise self.retry(exc=exc)
    finally:
        db.close()