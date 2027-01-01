# AI Newsroom Video Factory

A newsroom video-production workspace for turning approved news scripts and media assets into broadcast-style videos.

## Current status

**Early MVP scaffold — not production-ready.** The repository currently contains a responsive dashboard, a FastAPI backend, local JSON project storage, a media upload endpoint, Docker configuration, and a development roadmap.

## Included

- Create and list draft newsroom projects.
- Store story title, reporter, script, status and media metadata.
- Upload supported image, video and audio file types.
- API health and system capability endpoints.
- Human approval is required by the render endpoint (the approval workflow is not yet implemented).
- Responsive dashboard for desktop and mobile.

## Quick start

### 1. Start the API

Requires Python 3.11 or newer.

```bash
python -m venv .venv
# Windows PowerShell
.venv\\Scripts\\Activate.ps1
# Linux/macOS
source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload
```

### 2. Start the dashboard

In a second terminal:

```bash
python -m http.server 8080 --directory frontend
```

Open http://127.0.0.1:8080. API documentation is at http://127.0.0.1:8000/docs.

### Docker

```bash
docker compose up --build
```

This starts the API on port 8000. To use the dashboard with Docker, serve the `frontend/` directory separately as described above.

## Editorial principles

- Preserve source material and factual accuracy.
- Do not invent facts, quotes, dates or footage attribution.
- Require explicit human approval before publishing.
- Keep uploaded source assets unchanged.

## Important limitations

Authentication, user roles, upload size limits, malware scanning, database migrations, a working approval UI, and the FFmpeg rendering pipeline are not implemented yet. The current render endpoint is a guarded placeholder. Do not expose this early scaffold publicly or upload sensitive newsroom material until security controls are implemented.

See [Development setup](docs/DEVELOPMENT.md) and [Roadmap](docs/ROADMAP.md).
