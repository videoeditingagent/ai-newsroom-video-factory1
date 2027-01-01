from __future__ import annotations

import json
import re
import shutil
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi import status
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .rendering import render_timeline
from .media_validation import valid_media_header

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
PROJECTS = DATA / "projects"
MEDIA = DATA / "media"
OUTPUTS = DATA / "renders"
RENDER_JOBS: dict[str, dict[str, Any]] = {}
RENDER_LOCK = threading.Lock()
MAX_UPLOAD_BYTES = 100 * 1024 * 1024
for folder in (PROJECTS, MEDIA, OUTPUTS):
    folder.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="AI Newsroom Video Factory API", version="0.5.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8080", "http://127.0.0.1:8080"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["*"],
)


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    script: str = Field(default="", max_length=30000)
    reporter: str = Field(default="", max_length=100)


class TimelineClip(BaseModel):
    asset: str = Field(min_length=1, max_length=180)
    duration: float = Field(ge=0.5, le=300)


class TimelineGraphics(BaseModel):
    title: str = Field(default="", max_length=120)
    detail: str = Field(default="", max_length=120)
    reporter: str = Field(default="", max_length=80)
    reporter_role: str = Field(default="", max_length=80)
    logo_asset: str | None = Field(default=None, max_length=180)
    reporter_photo_asset: str | None = Field(default=None, max_length=180)
    accent_color: str = Field(default="#b91c1c", pattern=r"^#[0-9A-Fa-f]{6}$")
    layout: Literal["standard", "compact", "headline"] = "standard"


class SubtitleCue(BaseModel):
    start: float = Field(ge=0, le=1800)
    end: float = Field(gt=0, le=1800)
    text: str = Field(min_length=1, max_length=240)


class TimelineUpdate(BaseModel):
    clips: list[TimelineClip] = Field(min_length=1, max_length=100)
    audio_asset: str | None = Field(default=None, max_length=180)
    audio_volume: float = Field(default=1.0, ge=0.0, le=2.0)
    export_preset: Literal["youtube_1080p", "facebook_1080p", "broadcast_1080p"] = "youtube_1080p"
    graphics: TimelineGraphics = Field(default_factory=TimelineGraphics)
    breaking_enabled: bool = False
    breaking_text: str = Field(default="", max_length=120)
    ticker: str = Field(default="", max_length=240)
    ticker_speed: int = Field(default=90, ge=30, le=200)
    subtitles: list[SubtitleCue] = Field(default_factory=list, max_length=200)


def safe_id(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "", value)


def project_file(project_id: str) -> Path:
    clean = safe_id(project_id)
    if not clean:
        raise HTTPException(status_code=400, detail="Invalid project ID")
    return PROJECTS / f"{clean}.json"


def read_project(project_id: str) -> tuple[Path, dict[str, Any]]:
    path = project_file(project_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Project not found")
    return path, json.loads(path.read_text(encoding="utf-8"))


def save_project(path: Path, project: dict[str, Any]) -> None:
    project["updated_at"] = datetime.now(timezone.utc).isoformat()
    path.write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "newsroom-api", "version": "0.5.0"}


@app.get("/api/projects")
def list_projects() -> list[dict[str, Any]]:
    items = []
    for path in PROJECTS.glob("*.json"):
        try:
            items.append(json.loads(path.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            continue
    return sorted(items, key=lambda item: item.get("updated_at", ""), reverse=True)


@app.post("/api/projects", status_code=201)
def create_project(payload: ProjectCreate) -> dict[str, Any]:
    project_id = uuid.uuid4().hex[:12]
    now = datetime.now(timezone.utc).isoformat()
    project = {
        "id": project_id, "title": payload.title.strip(), "script": payload.script,
        "reporter": payload.reporter.strip(), "status": "draft", "assets": [],
        "timeline": {"width": 1920, "height": 1080, "fps": 30, "clips": []},
        "created_at": now, "updated_at": now,
        "approval": {"required": True, "approved": False, "approved_at": None},
        "renders": [],
    }
    project_file(project_id).write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
    return project


@app.get("/api/projects/{project_id}")
def get_project(project_id: str) -> dict[str, Any]:
    return read_project(project_id)[1]


@app.post("/api/projects/{project_id}/assets", status_code=201)
async def upload_asset(project_id: str, file: UploadFile = File(...)) -> dict[str, str]:
    path, project = read_project(project_id)
    original = Path(file.filename or "upload.bin").name
    suffix = Path(original).suffix.lower()
    allowed = {".jpg", ".jpeg", ".png", ".webp", ".mp4", ".mov", ".mp3", ".wav", ".m4a", ".aac"}
    if suffix not in allowed:
        raise HTTPException(status_code=400, detail="Unsupported media type")
    header = await file.read(16)
    if not valid_media_header(suffix, header):
        raise HTTPException(status_code=400, detail="File content does not match its media extension")
    await file.seek(0)
    asset_name = f"{project_id}_{uuid.uuid4().hex[:8]}{suffix}"
    destination = MEDIA / asset_name
    size = 0
    try:
        with destination.open("wb") as output:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="Maximum upload size is 100 MB")
                output.write(chunk)
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        await file.close()
    project["assets"].append({"name": original, "stored_as": asset_name, "type": suffix[1:], "size": size})
    save_project(path, project)
    return {"name": original, "stored_as": asset_name, "size": str(size)}


@app.get("/api/projects/{project_id}/assets/{filename}")
def preview_asset(project_id: str, filename: str) -> FileResponse:
    _, project = read_project(project_id)
    asset = next((item for item in project.get("assets", []) if item.get("stored_as") == filename), None)
    if not asset or Path(filename).name != filename:
        raise HTTPException(status_code=404, detail="Media asset not found")
    source = (MEDIA / filename).resolve()
    if source.parent != MEDIA.resolve() or not source.is_file():
        raise HTTPException(status_code=404, detail="Media file is missing")
    content_types = {
        "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp",
        "mp4": "video/mp4", "mov": "video/quicktime",
        "mp3": "audio/mpeg", "wav": "audio/wav", "m4a": "audio/mp4", "aac": "audio/aac",
    }
    return FileResponse(source, media_type=content_types.get(asset.get("type"), "application/octet-stream"))


@app.put("/api/projects/{project_id}/timeline")
def update_timeline(project_id: str, payload: TimelineUpdate) -> dict[str, Any]:
    path, project = read_project(project_id)
    owned_assets = {item["stored_as"] for item in project.get("assets", [])}
    for clip in payload.clips:
        if clip.asset not in owned_assets:
            raise HTTPException(status_code=400, detail=f"Asset does not belong to this project: {clip.asset}")
        asset = next(item for item in project["assets"] if item["stored_as"] == clip.asset)
        if asset["type"] not in {"jpg", "jpeg", "png", "webp", "mp4", "mov"}:
            raise HTTPException(status_code=400, detail="Timeline clips must be images or videos")
    for image_asset, label in ((payload.graphics.logo_asset, "Channel logo"), (payload.graphics.reporter_photo_asset, "Reporter photo")):
        if image_asset is not None:
            image = next((item for item in project["assets"] if item["stored_as"] == image_asset), None)
            if not image or image["type"] not in {"jpg", "jpeg", "png", "webp"}:
                raise HTTPException(status_code=400, detail=f"{label} must be an uploaded image asset")
    if payload.audio_asset is not None:
        audio = next((item for item in project["assets"] if item["stored_as"] == payload.audio_asset), None)
        if not audio or audio["type"] not in {"mp3", "wav", "m4a", "aac"}:
            raise HTTPException(status_code=400, detail="Audio must be an uploaded audio asset")
    total_duration = sum(clip.duration for clip in payload.clips)
    if total_duration > 1800:
        raise HTTPException(status_code=400, detail="A timeline cannot exceed 30 minutes")
    for cue in payload.subtitles:
        if cue.end <= cue.start:
            raise HTTPException(status_code=400, detail="Subtitle end must be later than its start")
        if cue.end > total_duration:
            raise HTTPException(status_code=400, detail="Subtitle timing cannot exceed the timeline duration")
    project["timeline"] = {
        "width": 1920, "height": 1080, "fps": 30,
        "clips": [clip.model_dump() for clip in payload.clips],
        "audio_asset": payload.audio_asset,
        "audio_volume": payload.audio_volume,
        "export_preset": payload.export_preset,
        "graphics": payload.graphics.model_dump(),
        "breaking_enabled": payload.breaking_enabled,
        "breaking_text": payload.breaking_text.strip(),
        "ticker": payload.ticker.strip(),
        "ticker_speed": payload.ticker_speed,
        "subtitles": [cue.model_dump() for cue in payload.subtitles],
    }
    project["approval"] = {"required": True, "approved": False, "approved_at": None}
    project["status"] = "draft"
    save_project(path, project)
    return project["timeline"]


@app.post("/api/projects/{project_id}/approve")
def approve_project(project_id: str) -> dict[str, Any]:
    path, project = read_project(project_id)
    if not project.get("timeline", {}).get("clips"):
        raise HTTPException(status_code=409, detail="Add at least one timeline clip before approval")
    project["approval"] = {
        "required": True, "approved": True,
        "approved_at": datetime.now(timezone.utc).isoformat(),
    }
    project["status"] = "approved"
    save_project(path, project)
    return {"status": "approved", "project_id": project_id, "approved_at": project["approval"]["approved_at"]}


def _run_render_job(project_id: str, job_id: str, project_snapshot: dict[str, Any]) -> None:
    try:
        def update_progress(percent: int) -> None:
            RENDER_JOBS[job_id]["progress"] = max(0, min(99, int(percent)))

        output = render_timeline(project_snapshot, MEDIA, OUTPUTS, progress_callback=update_progress)
        path, current = read_project(project_id)
        # Do not attach a completed render to a project whose timeline changed meanwhile.
        if (not current.get("approval", {}).get("approved")
                or current.get("timeline") != project_snapshot.get("timeline")):
            output.unlink(missing_ok=True)
            raise RuntimeError("Project timeline or approval changed while rendering; review and approve again")
        render_record = {"file": output.name, "format": "mp4", "resolution": "1920x1080",
                         "fps": 30, "preset": project_snapshot.get("timeline", {}).get("export_preset", "youtube_1080p")}
        current.setdefault("renders", []).append(render_record)
        current["status"] = "rendered"
        save_project(path, current)
        RENDER_JOBS[job_id].update({"status": "completed", "progress": 100, "file": output.name})
    except Exception as exc:
        RENDER_JOBS[job_id].update({"status": "failed", "error": str(exc)[:2000]})
    finally:
        RENDER_JOBS[job_id]["finished_at"] = datetime.now(timezone.utc).isoformat()


@app.post("/api/projects/{project_id}/render", status_code=status.HTTP_202_ACCEPTED)
def render_project(project_id: str) -> dict[str, Any]:
    _, project = read_project(project_id)
    if not project.get("approval", {}).get("approved"):
        raise HTTPException(status_code=409, detail="Human approval is required before rendering")
    if not shutil.which("ffmpeg"):
        raise HTTPException(status_code=503, detail="FFmpeg is not installed on this server")
    with RENDER_LOCK:
        if any(job.get("project_id") == project_id and job.get("status") == "running"
               for job in RENDER_JOBS.values()):
            raise HTTPException(status_code=409, detail="A render is already running for this project")
        job_id = uuid.uuid4().hex[:12]
        RENDER_JOBS[job_id] = {
            "job_id": job_id, "project_id": project_id, "status": "running",
            "progress": 0, "started_at": datetime.now(timezone.utc).isoformat(),
        }
    worker = threading.Thread(
        target=_run_render_job, args=(project_id, job_id, json.loads(json.dumps(project))),
        daemon=True, name=f"render-{job_id}",
    )
    worker.start()
    return {"status": "running", "job_id": job_id, "progress": 0}


@app.get("/api/projects/{project_id}/render-jobs/{job_id}")
def render_job_status(project_id: str, job_id: str) -> dict[str, Any]:
    job = RENDER_JOBS.get(job_id)
    if not job or job.get("project_id") != project_id:
        raise HTTPException(status_code=404, detail="Render job not found")
    return dict(job)


@app.get("/api/projects/{project_id}/renders/{filename}/preview")
def preview_render(project_id: str, filename: str) -> FileResponse:
    _, project = read_project(project_id)
    if Path(filename).name != filename or filename not in {
        item.get("file") for item in project.get("renders", [])
    }:
        raise HTTPException(status_code=404, detail="Render not found")
    output = OUTPUTS / filename
    if not output.is_file():
        raise HTTPException(status_code=404, detail="Render file is missing")
    # No download filename: the browser can play the MP4 inline.
    return FileResponse(output, media_type="video/mp4")


@app.get("/api/projects/{project_id}/renders/{filename}")
def download_render(project_id: str, filename: str) -> FileResponse:
    _, project = read_project(project_id)
    if Path(filename).name != filename or filename not in {
        item.get("file") for item in project.get("renders", [])
    }:
        raise HTTPException(status_code=404, detail="Render not found")
    output = OUTPUTS / filename
    if not output.is_file():
        raise HTTPException(status_code=404, detail="Render file is missing")
    return FileResponse(output, media_type="video/mp4", filename=filename)


@app.get("/api/system")
def system_info() -> dict[str, Any]:
    return {
        "ffmpeg_available": shutil.which("ffmpeg") is not None,
        "approval_required": True, "render_resolution": "1920x1080", "render_fps": 30,
    }
