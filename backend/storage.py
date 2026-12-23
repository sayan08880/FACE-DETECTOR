"""Image bytes live only in memory: nothing here writes to disk."""
import base64
from io import BytesIO

from flask import Request


class InMemoryRequest(Request):
    """Werkzeug normally spools uploads over 500 KB to a temp file.

    Returning a BytesIO keeps every upload in RAM. MAX_CONTENT_LENGTH bounds
    how much memory one request can use.
    """

    def _get_file_stream(self, total_content_length, content_type, filename=None, content_length=None):
        return BytesIO()


def read_upload(file_storage) -> bytes:
    """Return the uploaded bytes and release the upload buffer immediately."""
    try:
        return file_storage.stream.read()
    finally:
        file_storage.close()


def to_data_url(payload: bytes, mime: str = "image/jpeg") -> str:
    return f"data:{mime};base64,{base64.b64encode(payload).decode('ascii')}"
