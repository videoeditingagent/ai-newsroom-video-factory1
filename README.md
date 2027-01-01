# AI Newsroom Video Factory

A local-first newsroom video-production workspace for assembling verified news scripts and media into 16:9 Full HD video packages.

## Current status

**MVP 0.5.0 — development and testing required before production use.** The repository includes a responsive dashboard, FastAPI project API, project-owned media uploads, a basic clip timeline, a human approval endpoint, and an FFmpeg rendering pipeline.

## Implemented

- Create newsroom projects with headline, reporter and script through a dashboard video-production request form.
- Dashboard overview shows project, draft, approval, rendered-video and uploaded-media counts; filter/search the project list by title, reporter and status.
- Upload image, video and audio assets to a project (100 MB limit with basic file-signature checks).
- Preview uploaded images, videos and audio directly in the project media library.
- Preview timeline clips in sequence with a lower-third, optional breaking-news banner, ticker and playback-synced subtitles before rendering.
- Add scrolling ticker text and timed subtitle cues to rendered videos.
- Arrange image/video clips in order and set each clip duration.
- Select one narration or background-audio file and adjust its volume.
- Add a basic lower-third headline, detail/location, reporter name and reporter designation.
- Choose standard, compact or headline lower-third layouts, with a configurable channel accent colour.
- Add an uploaded channel logo to the timeline preview and rendered video (transparent PNG recommended).
- Optionally add a reporter portrait beside the reporter name and designation.
- Enable an optional red breaking-news banner with an editable headline.
- Render an approved timeline to 1920×1080, 30 FPS, H.264 MP4.
- Choose YouTube 1080p, Facebook 1080p or Broadcast Master export quality profiles (all remain 16:9 landscape).
- Run rendering as a background job and poll live FFmpeg progress from the dashboard.
- Review the final rendered MP4 in an inline video player and download it through project-scoped endpoints.
- Require an explicit human approval action before rendering.
- Keep original uploaded media unchanged.

## Windows sample demo (one-command launcher)

A sample Tangail newsroom project is included at `data/projects/demo-tangail-001.json`. On Windows, run `start-demo.ps1` from the repository folder to install the Python requirements, start the local API and dashboard, and open the dashboard. Run `stop-demo.ps1` to stop both services. See [Sample project guide](docs/SAMPLE_PROJECT.md). Python 3.11+ is required; FFmpeg is required for MP4 rendering.

## Quick start — local development

Requires Python 3.11+ and FFmpeg installed and available on PATH.

```powershell
# From the repository root, Windows PowerShell:
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload
```

In a second terminal, serve the dashboard:

```powershell
python -m http.server 8080 --directory frontend
```

Open http://127.0.0.1:8080. API documentation: http://127.0.0.1:8000/docs.

The dashboard expects the API at http://127.0.0.1:8000/api by default.

## Cloudflare dashboard deployment

The static dashboard is connected to Cloudflare Workers Builds from the canonical GitHub repository. Pushes to `main` that change `cloudflare.config.ts`, `package.json`, or `frontend/` are configured to trigger a deployment. This pipeline publishes the dashboard only; the FastAPI/FFmpeg backend and persistent project/media storage are not deployed to Cloudflare yet. See [Cloudflare deployment status](docs/CLOUDFLARE_DEPLOYMENT.md).

## Docker

```bash
docker compose up --build
```

The API container installs FFmpeg and Noto fonts for Bengali-capable graphics. Serve the frontend separately as described above. Project data is stored under the container's `data/` directory; configure a persistent volume before relying on it.

## Run unit tests

```bash
python -m unittest discover -s backend/tests -v
```

The tests mock the FFmpeg process. They verify command construction and path checks; they do **not** prove that a real MP4 has been rendered successfully on your machine.

## Not implemented yet

- Full multi-track audio editing, fades and ducking.
- Advanced animated graphics and full broadcast template editor.
- Pixel-accurate graphics/audio preview.
- Authentication, user roles, audit history and production-grade approval identity.
- Malware scanning and deeper media decoding validation.
- Production deployment configuration and automated publishing.

## Security and editorial requirements

- Do not expose this development build publicly until authentication, authorization, upload limits and private media delivery are implemented.
- Never invent facts, quotes, dates or footage attribution.
- Preserve original source files.
- Publishing integrations must remain disabled unless separately authorized and approved by a human.
- Treat uploaded scripts and media as untrusted; review them before broadcast.

See [Development setup](docs/DEVELOPMENT.md) and [Roadmap](docs/ROADMAP.md).
