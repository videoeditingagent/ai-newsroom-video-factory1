from __future__ import annotations

import json
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any


def render_timeline(project: dict[str, Any], media_dir: Path, output_dir: Path) -> Path:
    """Render an approved, project-owned timeline to a 1080p H.264 MP4."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is not installed")
    assets = {item["stored_as"]: item for item in project.get("assets", [])}
    timeline = project.get("timeline") or {}
    clips = timeline.get("clips") or []
    if not clips:
        raise ValueError("Timeline has no clips")

    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / f"{project['id']}_{uuid.uuid4().hex[:8]}.mp4"
    command: list[str] = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error"]
    filters: list[str] = []
    labels: list[str] = []

    for index, clip in enumerate(clips):
        stored = clip.get("asset")
        asset = assets.get(stored)
        if not asset:
            raise ValueError(f"Clip {index + 1} references an unknown project asset")
        source = (media_dir / stored).resolve()
        if source.parent != media_dir.resolve() or not source.is_file():
            raise ValueError(f"Clip {index + 1} media file is missing")
        duration = float(clip.get("duration", 0))
        if not 0.5 <= duration <= 300:
            raise ValueError(f"Clip {index + 1} duration must be between 0.5 and 300 seconds")
        is_image = asset.get("type") in {"jpg", "jpeg", "png", "webp"}
        if is_image:
            command += ["-loop", "1", "-t", str(duration), "-i", str(source)]
        else:
            command += ["-stream_loop", "-1", "-i", str(source)]
        label = f"v{index}"
        filters.append(
            f"[{index}:v:0]scale=1920:1080:force_original_aspect_ratio=decrease,"
            f"pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,"
            f"trim=duration={duration},setpts=PTS-STARTPTS,format=yuv420p[{label}]"
        )
        labels.append(f"[{label}]")

    filters.append("".join(labels) + f"concat=n={len(labels)}:v=1:a=0[vout]")
    command += [
        "-filter_complex", ";".join(filters), "-map", "[vout]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-movflags", "+faststart", "-pix_fmt", "yuv420p", str(output),
    ]

    result = subprocess.run(command, capture_output=True, text=True, timeout=3600)
    if result.returncode:
        output.unlink(missing_ok=True)
        raise RuntimeError(result.stderr[-2000:] or "FFmpeg render failed")
    return output
