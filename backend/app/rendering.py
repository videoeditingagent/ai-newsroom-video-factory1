from __future__ import annotations

import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path
from typing import Any


def render_timeline(project: dict[str, Any], media_dir: Path, output_dir: Path) -> Path:
    """Render an approved project timeline to a 1080p H.264 MP4."""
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
    total_duration = 0.0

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
        total_duration += duration
        if total_duration > 1800:
            raise ValueError("A single render cannot exceed 30 minutes")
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

    filters.append("".join(labels) + f"concat=n={len(labels)}:v=1:a=0[base]")
    output_label = "base"
    graphics = timeline.get("graphics") or {}
    lower_title = str(graphics.get("title") or "").strip()[:120]
    lower_detail = str(graphics.get("detail") or "").strip()[:120]
    reporter = str(graphics.get("reporter") or "").strip()[:80]
    if lower_title or lower_detail or reporter:
        # Use text files instead of embedding user text in FFmpeg filter syntax.
        font_candidates = [
            Path("/usr/share/fonts/truetype/noto/NotoSansBengali-Regular.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ]
        font = next((item for item in font_candidates if item.is_file()), None)
        with tempfile.TemporaryDirectory(dir=output_dir) as temp_dir:
            temp = Path(temp_dir)
            overlays = []
            for name, value, y, size, color in (
                ("title", lower_title, 865, 48, "white"),
                ("detail", lower_detail, 930, 30, "white"),
                ("reporter", reporter, 1000, 25, "0xF4C66A"),
            ):
                if not value:
                    continue
                text_file = temp / f"{name}.txt"
                text_file.write_text(value, encoding="utf-8")
                font_part = f":fontfile='{font.as_posix()}'" if font else ""
                overlays.append(
                    f"drawtext=textfile='{text_file.as_posix()}'{font_part}:"
                    f"fontsize={size}:fontcolor={color}:x=90:y={y}:"
                    "text_shaping=1:shadowcolor=black@0.7:shadowx=2:shadowy=2"
                )
            if overlays:
                filters.append("[base]drawbox=x=0:y=830:w=iw:h=250:color=0x101A2B@0.82:t=fill[band]")
                filters.append("[band]" + ",".join(overlays) + "[vout]")
                output_label = "vout"
            audio_asset = timeline.get("audio_asset")
            audio_index = None
            if audio_asset:
                asset = assets.get(audio_asset)
                if not asset or asset.get("type") not in {"mp3", "wav", "m4a", "aac"}:
                    raise ValueError("Selected narration/music must be an uploaded audio asset")
                audio_path = (media_dir / audio_asset).resolve()
                if audio_path.parent != media_dir.resolve() or not audio_path.is_file():
                    raise ValueError("Selected audio file is missing")
                audio_index = len(clips)
                command += ["-stream_loop", "-1", "-i", str(audio_path)]
            filters.extend(_audio_filters(timeline, audio_index, total_duration))
            command += _output_args(filters, output_label, audio_index, total_duration, output)
            result = subprocess.run(command, capture_output=True, text=True, timeout=3600)
            if result.returncode:
                output.unlink(missing_ok=True)
                raise RuntimeError(result.stderr[-2000:] or "FFmpeg render failed")
            return output

    audio_asset = timeline.get("audio_asset")
    audio_index = None
    if audio_asset:
        asset = assets.get(audio_asset)
        if not asset or asset.get("type") not in {"mp3", "wav", "m4a", "aac"}:
            raise ValueError("Selected narration/music must be an uploaded audio asset")
        audio_path = (media_dir / audio_asset).resolve()
        if audio_path.parent != media_dir.resolve() or not audio_path.is_file():
            raise ValueError("Selected audio file is missing")
        audio_index = len(clips)
        command += ["-stream_loop", "-1", "-i", str(audio_path)]
    filters.extend(_audio_filters(timeline, audio_index, total_duration))
    command += _output_args(filters, output_label, audio_index, total_duration, output)
    result = subprocess.run(command, capture_output=True, text=True, timeout=3600)
    if result.returncode:
        output.unlink(missing_ok=True)
        raise RuntimeError(result.stderr[-2000:] or "FFmpeg render failed")
    return output


def _audio_filters(timeline: dict[str, Any], audio_index: int | None, duration: float) -> list[str]:
    if audio_index is None:
        return []
    volume = float(timeline.get("audio_volume", 1.0))
    if not 0.0 <= volume <= 2.0:
        raise ValueError("Audio volume must be between 0 and 2")
    return [f"[{audio_index}:a:0]volume={volume},atrim=duration={duration},asetpts=PTS-STARTPTS[aout]"]


def _output_args(filters: list[str], video_label: str, audio_index: int | None,
                 duration: float, output: Path) -> list[str]:
    args = ["-filter_complex", ";".join(filters), "-map", f"[{video_label}]"]
    if audio_index is not None:
        args += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
    else:
        args += ["-an"]
    args += [
        "-t", str(duration), "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-movflags", "+faststart", "-pix_fmt", "yuv420p", str(output),
    ]
    return args
