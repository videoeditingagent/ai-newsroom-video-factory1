from __future__ import annotations

import json
import re
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
PROJECTS = DATA / "projects"
MEDIA = DATA / "media"
for folder in (PROJECTS, MEDIA):
    folder.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="AI Newsroom Video Factory API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8080", "http://127.0.0.1:8080"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    script: str = Field(default="", max_length=30000)
    reporter: str = Field(default="", max_length=100)


def safe_id(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "", value)


def project_file(project_id: str) -> Path:
    clean = safe_id(project_id)
    if not clean:
        raise HTTPException(status_code=400, detail="Invalid project ID")
    return PROJECTS / f"{clean}.json"


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "newsroom-api", "version": "0.1.0"}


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
        "id": project_id,
        "title": payload.title.strip(),
        "script": payload.script,
        "reporter": payload.reporter.strip(),
        "status": "draft",
        "assets": [],
        "created_at": now,
        "updated_at": now,
        "approval": {"required": True, "approved": False},
    }
    project_file(project_id).write_text(
        json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return project


@app.post("/api/projects/{project_id}/assets", status_code=201)
async def upload_asset(project_id: str, file: UploadFile = File(...)) -> dict[str, str]:
    path = project_file(project_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Project not found")
    project = json.loads(path.read_text(encoding="utf-8"))
    original = Path(file.filename or "upload.bin").name
    suffix = Path(original).suffix.lower()
    if suffix not in {".jpg", ".jpeg", ".png", ".webp", ".mp4", ".mov", ".mp3", ".wav"}:
        raise HTTPException(status_code=400, detail="Unsupported media type")
    asset_name = f"{project_id}_{uuid.uuid4().hex[:8]}{suffix}"
    destination = MEDIA / asset_name
    with destination.open("wb") as output:
        shutil.copyfileobj(file.file, output)
    project["assets"].append({"name": original, "stored_as": asset_name, "type": suffix[1:]})
    project["updated_at"] = datetime.now(timezone.utc).isoformat()
    path.write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"name": original, "stored_as": asset_name}


@app.get("/api/projects/{project_id}")
def get_project(project_id: str) -> dict[str, Any]:
    path = project_file(project_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Project not found")
    return json.loads(path.read_text(encoding="utf-8"))


@app.post("/api/projects/{project_id}/render")
def render_project(project_id: str) -> dict[str, str]:
    path = project_file(project_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Project not found")
    project = json.loads(path.read_text(encoding="utf-8"))
    if not project.get("approval", {}).get("approved"):
        raise HTTPException(status_code=409, detail="Human approval is required before publishing or final rendering")
    if not shutil.which("ffmpeg"):
        raise HTTPException(status_code=503, detail="FFmpeg is not installed on this server")
    raise HTTPException(status_code=501, detail="Render pipeline is not configured yet")


@app.get("/api/system")
def system_info() -> dict[str, Any]:
    return {"ffmpeg_available": shutil.which("ffmpeg") is not None, "approval_required": True}
