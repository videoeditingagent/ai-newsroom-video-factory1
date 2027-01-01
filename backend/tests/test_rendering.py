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

    def test_rejects_media_path_outside_media_folder(self):
        with TemporaryDirectory() as directory:
            project, media, output = self.make_project(Path(directory))
            project["assets"][0]["stored_as"] = "../outside.jpg"
            with patch("backend.app.rendering.shutil.which", return_value="/usr/bin/ffmpeg"):
                with self.assertRaises(ValueError):
                    render_timeline(project, media, output)


if __name__ == "__main__":
    unittest.main()
