from __future__ import annotations

import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path
import re
from typing import Any, Callable


def render_timeline(project: dict[str, Any], media_dir: Path, output_dir: Path,
                    progress_callback: Callable[[int], None] | None = None) -> Path:
    """Render an approved project timeline to a 1080p H.264 MP4."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is not installed")

    assets = {item["stored_as"]: item for item in project.get("assets", [])}
    timeline = project.get("timeline") or {}
    clips = timeline.get("clips") or []
    if not clips:
        raise ValueError("Timeline has no clips")

    export_preset = timeline.get("export_preset", "youtube_1080p")
    quality_by_preset = {"youtube_1080p": 20, "facebook_1080p": 21, "broadcast_1080p": 16}
    if export_preset not in quality_by_preset:
        raise ValueError("Unsupported export preset")
    crf = quality_by_preset[export_preset]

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

    graphics = timeline.get("graphics") or {}
    logo_asset = graphics.get("logo_asset")
    logo_index = None
    if logo_asset:
        logo = assets.get(logo_asset)
        if not logo or logo.get("type") not in {"jpg", "jpeg", "png", "webp"}:
            raise ValueError("Channel logo must be an uploaded image asset")
        logo_path = (media_dir / logo_asset).resolve()
        if logo_path.parent != media_dir.resolve() or not logo_path.is_file():
            raise ValueError("Channel logo file is missing")
        logo_index = len(clips) + (1 if audio_index is not None else 0)
        command += ["-loop", "1", "-i", str(logo_path)]
    reporter_photo_asset = graphics.get("reporter_photo_asset")
    reporter_photo_index = None
    if reporter_photo_asset:
        photo = assets.get(reporter_photo_asset)
        if not photo or photo.get("type") not in {"jpg", "jpeg", "png", "webp"}:
            raise ValueError("Reporter photo must be an uploaded image asset")
        photo_path = (media_dir / reporter_photo_asset).resolve()
        if photo_path.parent != media_dir.resolve() or not photo_path.is_file():
            raise ValueError("Reporter photo file is missing")
        reporter_photo_index = len(clips) + (1 if audio_index is not None else 0) + (1 if logo_index is not None else 0)
        command += ["-loop", "1", "-i", str(photo_path)]
    overlay_texts = {
        "title": str(graphics.get("title") or "").strip()[:120],
        "detail": str(graphics.get("detail") or "").strip()[:120],
        "reporter": str(graphics.get("reporter") or "").strip()[:80],
        "reporter_role": str(graphics.get("reporter_role") or "").strip()[:80],
    }
    ticker = str(timeline.get("ticker") or "").strip()[:240]
    subtitles = timeline.get("subtitles") or []

    with tempfile.TemporaryDirectory(dir=output_dir) as temp_dir:
        temp = Path(temp_dir)
        font_candidates = [
            Path("/usr/share/fonts/truetype/noto/NotoSansBengali-Regular.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSansBengaliUI-Regular.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ]
        font = next((item for item in font_candidates if item.is_file()), None)
        font_part = f":fontfile='{font.as_posix()}'" if font else ""

        breaking_text = str(timeline.get("breaking_text") or "").strip()[:120]
        if timeline.get("breaking_enabled") and breaking_text:
            breaking_file = temp / "breaking.txt"
            breaking_file.write_text(breaking_text, encoding="utf-8")
            filters.append(
                f"[{output_label}]drawbox=x=0:y=0:w=iw:h=82:color=0xB91C1C@0.96:t=fill[breakingband]"
            )
            filters.append(
                f"[breakingband]drawtext=text='BREAKING NEWS':x=54:y=12:fontsize=28:"
                f"fontcolor=white:box=0[t1]"
            )
            filters.append(
                f"[t1]drawtext=textfile='{breaking_file.as_posix()}'{font_part}:"
                f"fontsize=30:fontcolor=white:x=350:y=17:text_shaping=1[breakingout]"
            )
            output_label = "breakingout"

        if any(overlay_texts.values()) or overlay_texts["reporter_role"]:
            layout = graphics.get("layout", "standard")
            layout_positions = {
                "standard": (830, 250, 865, 930, 1000),
                "compact": (900, 180, 920, 970, 1020),
                "headline": (870, 210, 905, 975, 1030),
            }
            if layout not in layout_positions:
                layout = "standard"
            band_y, band_h, title_y, detail_y, reporter_y = layout_positions[layout]
            accent = str(graphics.get("accent_color") or "#b91c1c")
            if not re.fullmatch(r"#[0-9A-Fa-f]{6}", accent):
                accent = "#b91c1c"
            accent_ffmpeg = "0x" + accent[1:]
            filters.append(f"[{output_label}]drawbox=x=0:y={band_y}:w=iw:h={band_h}:color=0x101A2B@0.88:t=fill[band]")
            filters.append(f"[band]drawbox=x=0:y={band_y}:w=18:h={band_h}:color={accent_ffmpeg}:t=fill[accentband]")
            overlays = []
            title_size = 54 if layout == "headline" else (38 if layout == "compact" else 48)
            for name, value, y, size, color in (
                ("title", overlay_texts["title"], title_y, title_size, "white"),
                ("detail", overlay_texts["detail"], detail_y, 26 if layout == "compact" else 30, "white"),
                ("reporter", overlay_texts["reporter"], reporter_y, 22 if layout == "compact" else 25, "0xF4C66A"),
            ):
                if not value:
                    continue
                text_file = temp / f"{name}.txt"
                text_file.write_text(value, encoding="utf-8")
                text_x = 170 if reporter_photo_index is not None and name == "reporter" else 90
                overlays.append(
                    f"drawtext=textfile='{text_file.as_posix()}'{font_part}:"
                    f"fontsize={size}:fontcolor={color}:x={text_x}:y={y}:"
                    "text_shaping=1:shadowcolor=black@0.7:shadowx=2:shadowy=2"
                )
            if overlay_texts["reporter_role"]:
                role_file = temp / "reporter_role.txt"
                role_file.write_text(overlay_texts["reporter_role"], encoding="utf-8")
                overlays.append(
                    f"drawtext=textfile='{role_file.as_posix()}'{font_part}:"
                    f"fontsize=18:fontcolor=white@0.9:x={170 if reporter_photo_index is not None else 90}:y={reporter_y + 32}:"
                    "text_shaping=1:shadowcolor=black@0.7:shadowx=2:shadowy=2"
                )
            filters.append("[accentband]" + ",".join(overlays) + "[graphics]")
            output_label = "graphics"

        if reporter_photo_index is not None:
            filters.append(
                f"[{reporter_photo_index}:v:0]scale=104:104:force_original_aspect_ratio=increase,"
                "crop=104:104,setsar=1[reporterportrait];"
                f"[{output_label}][reporterportrait]overlay=48:{reporter_y - 22}:shortest=1[reporterphotoout]"
            )
            output_label = "reporterphotoout"

        if logo_index is not None:
            filters.append(
                f"[{logo_index}:v:0]scale=180:-1[logoimage];"
                f"[{output_label}][logoimage]overlay=W-w-48:48:shortest=1[logoout]"
            )
            output_label = "logoout"

        for index, cue in enumerate(subtitles[:200]):
            start = float(cue.get("start", 0))
            end = float(cue.get("end", 0))
            text = str(cue.get("text") or "").strip()[:240]
            if not text:
                continue
            if start < 0 or end <= start or end > total_duration:
                raise ValueError(f"Subtitle {index + 1} has invalid timing")
            subtitle_file = temp / f"subtitle_{index}.txt"
            subtitle_file.write_text(text, encoding="utf-8")
            next_label = f"sub{index}"
            filters.append(
                f"[{output_label}]drawtext=textfile='{subtitle_file.as_posix()}'{font_part}:"
                f"fontsize=34:fontcolor=white:borderw=2:bordercolor=black:"
                f"x=(w-text_w)/2:y=760:text_shaping=1:"
                f"enable='between(t,{start},{end})'[{next_label}]"
            )
            output_label = next_label

        if ticker:
            speed = int(timeline.get("ticker_speed", 90))
            if not 30 <= speed <= 200:
                raise ValueError("Ticker speed must be between 30 and 200")
            ticker_file = temp / "ticker.txt"
            ticker_file.write_text(ticker, encoding="utf-8")
            filters.append(
                f"[{output_label}]drawbox=x=0:y=1030:w=iw:h=50:color=0x9C1D25@0.96:t=fill[tickerband]"
            )
            filters.append(
                f"[tickerband]drawtext=textfile='{ticker_file.as_posix()}'{font_part}:"
                f"fontsize=26:fontcolor=white:x=w-mod(t*{speed}\\,w+text_w):y=1041:"
                f"text_shaping=1[tickerout]"
            )
            output_label = "tickerout"

        filters.extend(_audio_filters(timeline, audio_index, total_duration))
        command += _output_args(filters, output_label, audio_index, total_duration, output, crf)
        if progress_callback is None:
            result = subprocess.run(command, capture_output=True, text=True, timeout=3600)
            if result.returncode:
                output.unlink(missing_ok=True)
                raise RuntimeError(result.stderr[-2000:] or "FFmpeg render failed")
        else:
            command[-1:-1] = ["-progress", "pipe:1", "-nostats"]
            try:
                process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                           text=True, bufsize=1)
                assert process.stdout is not None
                for line in process.stdout:
                    key, separator, value = line.strip().partition("=")
                    if not separator:
                        continue
                    if key in {"out_time_us", "out_time_ms"}:
                        try:
                            elapsed = int(value) / 1_000_000
                            progress_callback(int(elapsed / total_duration * 100))
                        except (ValueError, ZeroDivisionError):
                            pass
                    elif key == "progress" and value == "end":
                        progress_callback(100)
                stderr = process.stderr.read() if process.stderr else ""
                return_code = process.wait(timeout=3600)
            except Exception:
                if "process" in locals() and process.poll() is None:
                    process.kill()
                    process.wait()
                output.unlink(missing_ok=True)
                raise
            if return_code:
                output.unlink(missing_ok=True)
                raise RuntimeError(stderr[-2000:] or "FFmpeg render failed")
    return output


def _audio_filters(timeline: dict[str, Any], audio_index: int | None, duration: float) -> list[str]:
    if audio_index is None:
        return []
    volume = float(timeline.get("audio_volume", 1.0))
    if not 0.0 <= volume <= 2.0:
        raise ValueError("Audio volume must be between 0 and 2")
    return [f"[{audio_index}:a:0]volume={volume},atrim=duration={duration},asetpts=PTS-STARTPTS[aout]"]


def _output_args(filters: list[str], video_label: str, audio_index: int | None,
                 duration: float, output: Path, crf: int = 23) -> list[str]:
    args = ["-filter_complex", ";".join(filters), "-map", f"[{video_label}]"]
    if audio_index is not None:
        args += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
    else:
        args += ["-an"]
    args += [
        "-t", str(duration), "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
        "-movflags", "+faststart", "-pix_fmt", "yuv420p", str(output),
    ]
    return args
