import unittest

from backend.app.media_validation import valid_media_header


class MediaHeaderTests(unittest.TestCase):
    def test_accepts_supported_media_signatures(self):
        fixtures = {
            ".jpg": bytes.fromhex("ff d8 ff e0"),
            ".jpeg": bytes.fromhex("ff d8 ff"),
            ".png": bytes([0x89]) + b"PNG" + bytes([13, 10, 26, 10]),
            ".webp": b"RIFF" + bytes(4) + b"WEBP",
            ".mp4": bytes.fromhex("00 00 00 18") + b"ftypisom",
            ".mov": bytes.fromhex("00 00 00 18") + b"ftypqt  ",
            ".m4a": bytes.fromhex("00 00 00 18") + b"ftypM4A ",
            ".wav": b"RIFF" + bytes(4) + b"WAVE",
            ".mp3": b"ID3" + bytes([4, 0, 0]),
            ".aac": bytes.fromhex("ff f1 50 80"),
        }
        for extension, header in fixtures.items():
            with self.subTest(extension=extension):
                self.assertTrue(valid_media_header(extension, header))

    def test_rejects_mismatched_or_unknown_signatures(self):
        self.assertFalse(valid_media_header(".jpg", b"not an image"))
        self.assertFalse(valid_media_header(".mp4", b"ID3fake audio"))
        self.assertFalse(valid_media_header(".exe", b"MZ" + bytes(2)))


if __name__ == "__main__":
    unittest.main()
