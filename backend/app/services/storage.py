"""Uploaded files. Stored names are generated here and never contain user input."""
import logging
import uuid
from pathlib import Path, PureWindowsPath
from typing import BinaryIO

from app.core.config import get_settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)

# Container types produced by MediaRecorder in Chrome, Firefox and Safari.
AUDIO_TYPES = {"audio/webm": ".webm", "audio/ogg": ".ogg", "audio/mp4": ".m4a"}


def is_audio(data: bytes, mime: str) -> bool:
    """Check the file's own signature: the type a browser sends is only a claim."""
    if mime == "audio/mp4":
        return data[4:8] == b"ftyp"
    return data.startswith({"audio/webm": b"\x1a\x45\xdf\xa3", "audio/ogg": b"OggS"}[mime])


def resume_dir() -> Path:
    path = get_settings().upload_dir
    path.mkdir(parents=True, exist_ok=True)
    return path


def audio_dir() -> Path:
    path = get_settings().upload_dir / "audio"
    path.mkdir(parents=True, exist_ok=True)
    return path


def read_limited(file: BinaryIO, max_mb: int) -> bytes:
    data = file.read(max_mb * 1024 * 1024 + 1)
    if len(data) > max_mb * 1024 * 1024:
        raise AppError(413, f"File is too large. The limit is {max_mb} MB.")
    if not data:
        raise AppError(400, "The file is empty")
    return data


def save(directory: Path, data: bytes, suffix: str) -> Path:
    path = directory / f"{uuid.uuid4().hex}{suffix}"
    path.write_bytes(data)
    return path


def stored_path(directory: Path, stored: str | None) -> Path | None:
    """Where a stored file is, or None if it is gone. Only the file name is used, as in `remove`."""
    path = directory / PureWindowsPath(stored).name if stored else None
    return path if path and path.is_file() else None


def remove(directory: Path, stored: str | None) -> None:
    """Delete a stored file. Only the file name is used, never the stored folder.

    Older rows hold absolute paths, some of them from a Windows machine.
    """
    if stored:
        try:
            (directory / PureWindowsPath(stored).name).unlink(missing_ok=True)
        except OSError:
            logger.warning("file_delete_failed", exc_info=True)
