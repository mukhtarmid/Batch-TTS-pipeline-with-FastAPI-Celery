import os
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.database import engine, Base
from app.routers import audio

# Create all DB tables on startup
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="TTS Pipeline",
    description="Batch TTS generation with Soprano + Celery + FastAPI",
    version="0.1.0",
)

# Mount static folder so /static/audio/*.mp3 is directly accessible
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(BASE_DIR, "static")
os.makedirs(os.path.join(STATIC_DIR, "audio"), exist_ok=True)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# Register API routes
app.include_router(audio.router)


@app.get("/", include_in_schema=False)
def serve_dashboard():
    """Serves the hover-to-play HTML dashboard."""
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/health")
def health_check():
    return {"status": "ok"}