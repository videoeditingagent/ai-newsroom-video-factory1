from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from backend.app.rendering import render_timeline


class RenderingTests(unittest.TestCase):
    def make_project(self, root: Path) -> tuple[dict, Path, Path]:
        media = root / "media"
        output = root / "renders"
        media.mkdir()
        (media / "test_photo.jpg").write_bytes(b"fake image fixture")
        project = {
            "id": "test-project",
            "assets": [{"stored_as": "test_photo.jpg", "type": "jpg"}],
            "timeline": {
                "clips": [{"asset": "test_photo.jpg", "duration": 2.0}],
                "audio_asset": None,
                "audio_volume": 1.0,
                "graphics": {},
            },
        }
        return project, media, output

    def fake_ffmpeg(self, command, **kwargs):
        Path(command[-1]).write_bytes(b"mock mp4")
        self.last_command = command
        return SimpleNamespace(returncode=0, stderr="")

    def test_renders_full_hd_video_clip(self):
        with TemporaryDirectory() as directory:
            project, media, output = self.make_project(Path(directory))
            with patch("backend.app.rendering.shutil.which", return_value="/usr/bin/ffmpeg"), \
                 patch("backend.app.rendering.subprocess.run", side_effect=self.fake_ffmpeg):
                result = render_timeline(project, media, output)
            self.assertTrue(result.is_file())
            command_text = " ".join(self.last_command)
            self.assertIn("scale=1920:1080", command_text)
            self.assertIn("libx264", command_text)
            self.assertIn("-an", self.last_command)

    def test_adds_lower_third_and_audio_track(self):
        with TemporaryDirectory() as directory:
            project, media, output = self.make_project(Path(directory))
            (media / "voice.mp3").write_bytes(b"fake audio fixture")
            project["assets"].append({"stored_as": "voice.mp3", "type": "mp3"})
            project["timeline"].update({
                "audio_asset": "voice.mp3",
                "audio_volume": 0.65,
                "graphics": {
                    "title": "আজকের সংবাদ",
                    "detail": "টাঙ্গাইল",
                    "reporter": "নিউজ ডেস্ক",
                    "reporter_role": "স্টাফ রিপোর্টার",
                    "accent_color": "#0066cc",
                },
            })
            with patch("backend.app.rendering.shutil.which", return_value="/usr/bin/ffmpeg"), \
                 patch("backend.app.rendering.subprocess.run", side_effect=self.fake_ffmpeg):
                result = render_timeline(project, media, output)
            self.assertTrue(result.is_file())
            command_text = " ".join(self.last_command)
            self.assertIn("drawtext=textfile=", command_text)
            self.assertIn("volume=0.65", command_text)
            self.assertIn("[aout]", command_text)
            self.assertIn("drawbox=x=0:y=830", command_text)
            self.assertIn("color=0x0066cc", command_text)
            self.assertIn("reporter_role.txt", command_text)
            self.assertIn("fontsize=18:fontcolor=white@0.9", command_text)

    def test_adds_ticker_and_timed_subtitle_filters(self):
        with TemporaryDirectory() as directory:
            project, media, output = self.make_project(Path(directory))
            project["timeline"].update({
                "ticker": "সর্বশেষ সংবাদ",
                "ticker_speed": 100,
                "subtitles": [{"start": 0.5, "end": 1.5, "text": "আজকের খবর"}],
            })
            with patch("backend.app.rendering.shutil.which", return_value="/usr/bin/ffmpeg"), \
                 patch("backend.app.rendering.subprocess.run", side_effect=self.fake_ffmpeg):
                result = render_timeline(project, media, output)
            self.assertTrue(result.is_file())
            command_text = " ".join(self.last_command)
            self.assertIn("ticker.txt", command_text)
            self.assertIn("mod(t*100", command_text)
            self.assertIn("subtitle_0.txt", command_text)
            self.assertIn("between(t,0.5,1.5)", command_text)



    def test_adds_reporter_portrait_overlay(self):
        with TemporaryDirectory() as directory:
            project, media, output = self.make_project(Path(directory))
            (media / "reporter.png").write_bytes(b"fake portrait fixture")
            project["assets"].append({"stored_as": "reporter.png", "type": "png"})
            project["timeline"]["graphics"] = {"reporter": "নিউজ ডেস্ক", "reporter_role": "স্টাফ রিপোর্টার", "reporter_photo_asset": "reporter.png"}
            with patch("backend.app.rendering.shutil.which", return_value="/usr/bin/ffmpeg"), \
                 patch("backend.app.rendering.subprocess.run", side_effect=self.fake_ffmpeg):
                render_timeline(project, media, output)
            command_text = " ".join(self.last_command)
            self.assertIn("reporter.png", command_text)
            self.assertIn("scale=104:104:force_original_aspect_ratio=increase", command_text)
            self.assertIn("overlay=48:978", command_text)
            self.assertIn("x=170", command_text)

    def test_adds_uploaded_channel_logo_overlay(self):
        with TemporaryDirectory() as directory:
            project, media, output = self.make_project(Path(directory))
            (media / "channel_logo.png").write_bytes(b"fake logo fixture")
            project["assets"].append({"stored_as": "channel_logo.png", "type": "png"})
            project["timeline"]["graphics"] = {"logo_asset": "channel_logo.png"}
            with patch("backend.app.rendering.shutil.which", return_value="/usr/bin/ffmpeg"), \
                 patch("backend.app.rendering.subprocess.run", side_effect=self.fake_ffmpeg):
                render_timeline(project, media, output)
            command_text = " ".join(self.last_command)
            self.assertIn("channel_logo.png", command_text)
            self.assertIn("overlay=W-w-48:48", command_text)
            self.assertIn("scale=180:-1", command_text)

    def test_compact_lower_third_uses_compact_layout_geometry(self):
        with TemporaryDirectory() as directory:
            project, media, output = self.make_project(Path(directory))
            project["timeline"]["graphics"] = {"title": "শিরোনাম", "layout": "compact"}
            with patch("backend.app.rendering.shutil.which", return_value="/usr/bin/ffmpeg"), \
                 patch("backend.app.rendering.subprocess.run", side_effect=self.fake_ffmpeg):
                render_timeline(project, media, output)
            self.assertIn("drawbox=x=0:y=900:w=iw:h=180", " ".join(self.last_command))

    def test_broadcast_master_uses_high_quality_crf(self):
        with TemporaryDirectory() as directory:
            project, media, output = self.make_project(Path(directory))
            project["timeline"]["export_preset"] = "broadcast_1080p"
            with patch("backend.app.rendering.shutil.which", return_value="/usr/bin/ffmpeg"), \
                 patch("backend.app.rendering.subprocess.run", side_effect=self.fake_ffmpeg):
                render_timeline(project, media, output)
            self.assertIn("-crf", self.last_command)
            self.assertEqual(self.last_command[self.last_command.index("-crf") + 1], "16")

    def test_rejects_unknown_export_preset(self):
        with TemporaryDirectory() as directory:
            project, media, output = self.make_project(Path(directory))
            project["timeline"]["export_preset"] = "unknown"
            with patch("backend.app.rendering.shutil.which", return_value="/usr/bin/ffmpeg"):
                with self.assertRaisesRegex(ValueError, "Unsupported export preset"):
                    render_timeline(project, media, output)

    def test_adds_breaking_news_banner_when_enabled(self):
        with TemporaryDirectory() as directory:
            project, media, output = self.make_project(Path(directory))
            project["timeline"].update({
                "breaking_enabled": True,
                "breaking_text": "জরুরি সংবাদ",
            })
            with patch("backend.app.rendering.shutil.which", return_value="/usr/bin/ffmpeg"):
                with patch("backend.app.rendering.subprocess.run", side_effect=self.fake_ffmpeg):
                    result = render_timeline(project, media, output)
            self.assertTrue(result.is_file())
            command_text = " ".join(self.last_command)
            self.assertIn("breaking.txt", command_text)
            self.assertIn("BREAKING NEWS", command_text)
            self.assertIn("breakingout", command_text)

    def test_reports_progress_from_ffmpeg(self):
        with TemporaryDirectory() as directory:
            project, media, output = self.make_project(Path(directory))
            fake_process = SimpleNamespace(
                stdout=iter(["out_time_us=1000000\n", "out_time_ms=1500000\n", "progress=end\n"]),
                stderr=SimpleNamespace(read=lambda: ""),
                returncode=0,
                poll=lambda: 0,
                wait=lambda timeout=None: 0,
            )
            progress = []
            def fake_popen(command, **kwargs):
                Path(command[-1]).write_bytes(b"mock mp4")
                return fake_process
            with patch("backend.app.rendering.shutil.which", return_value="/usr/bin/ffmpeg"), patch("backend.app.rendering.subprocess.Popen", side_effect=fake_popen) as popen:
                result = render_timeline(project, media, output, progress_callback=progress.append)
            self.assertTrue(result.is_file())
            self.assertEqual(progress[-1], 100)
            command = popen.call_args.args[0]
            self.assertIn("-progress", command)
            self.assertLess(command.index("-progress"), len(command) - 1)

    def test_rejects_media_path_outside_media_folder(self):
        with TemporaryDirectory() as directory:
            project, media, output = self.make_project(Path(directory))
            project["assets"][0]["stored_as"] = "../outside.jpg"
            with patch("backend.app.rendering.shutil.which", return_value="/usr/bin/ffmpeg"):
                with self.assertRaises(ValueError):
                    render_timeline(project, media, output)


if __name__ == "__main__":
    unittest.main()
