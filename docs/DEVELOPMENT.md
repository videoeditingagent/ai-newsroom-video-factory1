# Development setup

## Run the API locally

Requires Python 3.11 or newer.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\\Scripts\\Activate.ps1
# Linux/macOS:
source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload
```

API health: http://127.0.0.1:8000/api/health  
Interactive API docs: http://127.0.0.1:8000/docs

## Open the dashboard

Serve the frontend directory on port 8080, for example:

```bash
python -m http.server 8080 --directory frontend
```

Then open http://127.0.0.1:8080.

## Docker

```bash
docker compose up --build
```

The API listens on port 8000. Project metadata and uploaded media are stored in the persistent Docker volume.

## Current limitations

This is an early scaffold, not a production-ready newsroom system. Authentication, authorization, upload size limits, malware scanning, persistent database migrations, and the actual FFmpeg render pipeline are not implemented. Do not expose it publicly with sensitive newsroom material until these controls are added.
