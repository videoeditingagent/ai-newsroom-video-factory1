from __future__ import annotations

import json
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask
from starlette.responses import Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .rendering import render_timeline

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
PROJECTS = DATA / "projects"
MEDIA = DATA / "media"
OUTPUTS = DATA / "renders"
MAX_UPLOAD_BYTES = 100 * 1024 * 1024
for folder in (PROJECTS, MEDIA, OUTPUTS):
    folder.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="AI Newsroom Video Factory API", version="0.4.0")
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


class SubtitleCue(BaseModel):
    start: float = Field(ge=0, le=1800)
    end: float = Field(gt=0, le=1800)
    text: str = Field(min_length=1, max_length=240)


class TimelineUpdate(BaseModel):
    clips: list[TimelineClip] = Field(min_length=1, max_length=100)
    audio_asset: str | None = Field(default=None, max_length=180)
    audio_volume: float = Field(default=1.0, ge=0.0, le=2.0)
    graphics: TimelineGraphics = Field(default_factory=TimelineGraphics)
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
    return {"status": "ok", "service": "newsroom-api", "version": "0.4.0"}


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
    if not _valid_media_header(suffix, header):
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


def _valid_media_header(suffix: str, header: bytes) -> bool:
    if suffix in {".jpg", ".jpeg"}:
        return header.startswith(b"\\xff\\xd8\\xff")
    if suffix == ".png":
        return header.startswith(b"\\x89PNG\\r\\n\\x1a\\n")
    if suffix == ".webp":
        return header.startswith(b"RIFF") and header[8:12] == b"WEBP"
    if suffix in {".mp4", ".mov", ".m4a"}:
        return len(header) >= 8 and header[4:8] == b"ftyp"
    if suffix == ".wav":
        return header.startswith(b"RIFF") and header[8:12] == b"WAVE"
    if suffix == ".mp3":
        return header.startswith(b"ID3") or (len(header) >= 2 and header[0] == 0xFF and header[1] & 0xE0 == 0xE0)
    if suffix == ".aac":
        return len(header) >= 2 and header[0] == 0xFF and header[1] & 0xF6 == 0xF0
    return False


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
        "graphics": payload.graphics.model_dump(),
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


@app.post("/api/projects/{project_id}/render")
def render_project(project_id: str) -> dict[str, Any]:
    path, project = read_project(project_id)
    if not project.get("approval", {}).get("approved"):
        raise HTTPException(status_code=409, detail="Human approval is required before rendering")
    if not shutil.which("ffmpeg"):
        raise HTTPException(status_code=503, detail="FFmpeg is not installed on this server")
    try:
        output = render_timeline(project, MEDIA, OUTPUTS)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    render_record = {"file": output.name, "format": "mp4", "resolution": "1920x1080"}
    project.setdefault("renders", []).append(render_record)
    project["status"] = "rendered"
    save_project(path, project)
    return {"status": "rendered", **render_record}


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
