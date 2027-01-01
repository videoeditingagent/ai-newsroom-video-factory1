def valid_media_header(suffix: str, header: bytes) -> bool:
    if suffix in {".jpg", ".jpeg"}:
        return header.startswith(bytes([0xFF, 0xD8, 0xFF]))
    if suffix == ".png":
        return header.startswith(bytes([0x89]) + b"PNG" + bytes([13, 10, 26, 10]))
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
