import sys
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend import create_app  # noqa: E402
from config import Config  # noqa: E402

needs_model = pytest.mark.skipif(not Config.MODEL_PATH.is_file(), reason="models/best.pt not available")


@pytest.fixture(scope="session")
def app(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "test.db"
    return create_app({"TESTING": True, "DATABASE_PATH": path, "APP_PASSWORD": "",
                       "AUTO_MIGRATE": True, "STORE_FILENAMES": True})


@pytest.fixture()
def client(app):
    client = app.test_client()
    client.delete("/api/history", json={"confirm": True})
    return client


def sample_bytes(name: str) -> bytes:
    """Real photos that ship inside the Ultralytics package."""
    import ultralytics
    return (Path(ultralytics.__file__).parent / "assets" / name).read_bytes()


def blank_bytes(fmt="JPEG", size=(320, 240)) -> bytes:
    out = BytesIO()
    Image.new("RGB", size, (90, 120, 150)).save(out, fmt)
    return out.getvalue()


def post_image(client, data: bytes, name="photo.jpg", url="/api/detect", **fields):
    return client.post(url, data={"image": (BytesIO(data), name), **fields},
                       content_type="multipart/form-data")
