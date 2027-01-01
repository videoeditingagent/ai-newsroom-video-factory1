import unittest

from backend.app.media_validation import valid_media_header


class MediaHeaderTests(unittest.TestCase):
    def test_accepts_supported_media_signatures(self):
        fixtures = {
            ".jpg": b"\\xff\\xd8\\xff\\xe0",
            ".jpeg": b"\\xff\\xd8\\xff",
            ".png": b"\\x89PNG\\r\\n\\x1a\\n",
            ".webp": b"RIFF\\x00\\x00\\x00\\x00WEBP",
            ".mp4": b"\\x00\\x00\\x00\\x18ftypisom",
            ".mov": b"\\x00\\x00\\x00\\x18ftypqt  ",
            ".m4a": b"\\x00\\x00\\x00\\x18ftypM4A ",
            ".wav": b"RIFF\\x24\\x00\\x00\\x00WAVE",
            ".mp3": b"ID3\\x04\\x00\\x00",
            ".aac": b"\\xff\\xf1\\x50\\x80",
        }
        for extension, header in fixtures.items():
            with self.subTest(extension=extension):
                self.assertTrue(valid_media_header(extension, header))

    def test_rejects_mismatched_or_unknown_signatures(self):
        self.assertFalse(_valid_media_header(".jpg", b"not an image"))
        self.assertFalse(_valid_media_header(".mp4", b"ID3fake audio"))
        self.assertFalse(_valid_media_header(".exe", b"MZ\\x00\\x00"))


if __name__ == "__main__":
    unittest.main()
