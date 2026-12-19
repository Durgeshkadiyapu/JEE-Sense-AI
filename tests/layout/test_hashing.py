from pathlib import Path

from sense_ai.hashing import sha256_file


def test_sha256_is_stable(tmp_path: Path) -> None:
    path = tmp_path / "a.bin"
    path.write_bytes(b"sense-ai")
    assert sha256_file(path) == sha256_file(path)
