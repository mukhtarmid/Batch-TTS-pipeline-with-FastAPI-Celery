# TTS Pipeline Dashboard

A batch Text-to-Speech pipeline built with **Soprano TTS**, **Celery**, **FastAPI**, and a hover-to-play web dashboard.

Upload an Excel file, and the system queues each row as a background TTS job, generates MP3 audio files, and serves them through a live dashboard.

---

## Architecture

```
Excel Upload → FastAPI → Celery + Redis → Soprano TTS → MP3 → Dashboard
```

| Component     | Choice               |
|---------------|----------------------|
| TTS Model     | Soprano (local)      |
| Task Queue    | Celery + Redis       |
| API Framework | FastAPI              |
| Database      | SQLite + SQLAlchemy  |
| Frontend      | Plain HTML/JS        |
| Audio Format  | MP3 (via pydub + ffmpeg) |

---

## Project Structure

```
tts-dashboard-system/
├── app/
│   ├── main.py          # FastAPI entry point
│   ├── database.py      # SQLAlchemy DB setup
│   ├── models.py        # AudioJob ORM model
│   ├── schemas.py       # Pydantic schemas
│   ├── tasks.py         # Celery worker + TTS + MP3 conversion
│   ├── ingestion.py     # Excel parsing + job queuing
│   ├── uploads/         # Uploaded Excel files (gitignored)
│   └── routers/
│       └── audio.py     # API routes
├── static/
│   ├── audio/           # Generated MP3s (gitignored)
│   └── index.html       # Hover-to-play dashboard
├── soprano_model_weights/  # Local Soprano model (gitignored)
├── pyproject.toml
└── README.md
```

---

## Prerequisites

- Python 3.10+
- [uv](https://github.com/astral-sh/uv)
- [Redis for Windows](https://github.com/redis-windows/redis-windows/releases)
- [ffmpeg](https://www.gyan.dev/ffmpeg/builds/) — add `bin/` folder to system PATH
- Soprano model weights (see instructions below)

---

## Downloading the Soprano Model Weights

The model weights are hosted on Hugging Face and must be downloaded manually before running the pipeline.

**1. Go to the Soprano TTS space:**
[https://huggingface.co/spaces/ekwek/Soprano-TTS](https://huggingface.co/spaces/ekwek/Soprano-TTS)

**2. Download the weights** from the Files tab on that page.

**3. Place the downloaded folder** at the root of this project and rename it to exactly `soprano_model_weights`:

```
tts-dashboard-system/
├── soprano_model_weights/   ← place it here
│   ├── config.json
│   ├── model.safetensors
│   └── ...
├── app/
├── static/
└── pyproject.toml
```

> ⚠️ The folder name must be exactly `soprano_model_weights` — the worker looks for it at this path. Do not rename it.

---

## Setup

**1. Install dependencies**
```bash
uv sync
```

**2. Start Redis** (runs as a Windows Service after install)
```bash
net start Redis
```

**3. Start Celery worker**
```bash
uv run celery -A app.tasks.celery_app worker --loglevel=info
```

**4. Start FastAPI**
```bash
uv run uvicorn app.main:app --reload
```

**5. Open the dashboard**

Navigate to `http://localhost:8000` in your browser.

---

## Usage

1. Prepare an Excel file with:
   - **Column A** — Text to convert to speech
   - **Column B** — Output filename (no extension)
2. Upload the file via the dashboard
3. Jobs are queued and processed in the background
4. The dashboard auto-refreshes every 5 seconds
5. Once a job shows **DONE**, hover or click **Play** to preview the audio

---

## Excel Format Example

| Text                        | File Name |
|-----------------------------|-----------|
| Hello, welcome to the app.  | intro     |
| Click here to get started.  | cta_01    |

---

## API Endpoints

| Method | Endpoint              | Description                  |
|--------|-----------------------|------------------------------|
| POST   | `/api/upload`         | Upload Excel and queue jobs  |
| GET    | `/api/jobs`           | List all jobs and statuses   |
| GET    | `/api/jobs/{id}`      | Get a single job             |
| GET    | `/api/audio/{name}`   | Stream the generated MP3     |
| GET    | `/health`             | Health check                 |

---

## Notes

- Jobs are **idempotent** — re-uploading the same file skips duplicate filenames
- The Celery worker uses `solo` pool mode for Windows compatibility
- Soprano model is loaded once and cached in memory for the worker's lifetime