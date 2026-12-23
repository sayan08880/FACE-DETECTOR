import os
import tempfile

import pytest

from backend import create_app
from conftest import blank_bytes, needs_model, post_image, sample_bytes


def test_application_initialises(client):
    page = client.get("/")
    assert page.status_code == 200 and b"INTELLIGENT FACE DETECTION" in page.data
    assert "script-src 'self'" in page.headers["Content-Security-Policy"]


@needs_model
def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["checks"] == {"application": True, "model": True, "database": True}


def test_missing_model_is_reported(tmp_path):
    client = create_app({"MODEL_PATH": tmp_path / "none.pt", "DATABASE_PATH": tmp_path / "x.db",
                         "APP_PASSWORD": ""}).test_client()
    assert client.get("/api/health").status_code == 503
    response = post_image(client, blank_bytes())
    assert response.status_code == 503
    assert str(tmp_path) not in response.get_data(as_text=True)


@needs_model
@pytest.mark.parametrize("fmt,name", [("JPEG", "a.jpg"), ("JPEG", "a.JPEG"), ("PNG", "a.png")])
def test_valid_uploads_with_zero_faces(client, fmt, name):
    body = post_image(client, blank_bytes(fmt), name).get_json()
    assert body["success"] and body["faces"] == []
    assert body["statistics"]["total_faces"] == 0
    assert body["statistics"]["average_confidence"] is None
    assert body["annotated_image"].startswith("data:image/jpeg;base64,")


@pytest.mark.parametrize("data,name,status", [
    (b"not an image", "a.jpg", 400),
    (b"", "a.jpg", 400),
    (blank_bytes("GIF"), "a.png", 415),
    (blank_bytes(), "a.txt", 415),
    (blank_bytes()[:200], "a.jpg", 400),
])
def test_invalid_uploads(client, data, name, status):
    response = post_image(client, data, name)
    assert response.status_code == status and response.get_json()["success"] is False


def test_limits(client, app):
    assert client.post("/api/detect").status_code == 400
    too_big = b"0" * (app.config["MAX_CONTENT_LENGTH"] + 1)
    assert post_image(client, too_big).status_code == 413
    assert post_image(client, blank_bytes("PNG", (6000, 5000)), "a.png").status_code == 413


@pytest.mark.parametrize("value", ["0.01", "0.99", "abc", "nan", "inf"])
def test_bad_threshold(client, value):
    assert post_image(client, blank_bytes(), confidence=value).status_code == 400


@needs_model
def test_thresholds_and_compare(client):
    low = post_image(client, sample_bytes("bus.jpg"), confidence="0.05").get_json()
    high = post_image(client, sample_bytes("bus.jpg"), confidence="0.75").get_json()
    assert low["statistics"]["total_faces"] > high["statistics"]["total_faces"] > 0
    body = post_image(client, sample_bytes("bus.jpg"), url="/api/compare").get_json()
    counts = [r["total_faces"] for r in body["results"]]
    assert len(counts) == 6 and counts == sorted(counts, reverse=True)


@needs_model
def test_pagination_and_statistics(client):
    for _ in range(3):
        post_image(client, sample_bytes("zidane.jpg"))
    page = client.get("/api/history?per_page=2&page=2").get_json()
    assert page["total"] == 3 and len(page["items"]) == 1
    stats = client.get("/api/history/statistics").get_json()["statistics"]
    assert stats["total_detections"] == 3
    assert sum(b["count"] for b in stats["confidence_distribution"]) == stats["total_faces"]
    assert client.get("/api/history?page=x").status_code == 400
    assert client.get("/api/model-info").get_json()["model"]["classes"] == ["face"]


@needs_model
def test_uploads_never_touch_disk(client, monkeypatch):
    def forbidden(*_args, **_kwargs):
        raise AssertionError("a temporary file was created")
    for name in ("TemporaryFile", "NamedTemporaryFile", "SpooledTemporaryFile", "mkstemp"):
        monkeypatch.setattr(tempfile, name, forbidden)
    before = set(os.listdir(tempfile.gettempdir()))
    data = sample_bytes("zidane.jpg") + b"\0" * 700_000  # above Werkzeug's 500 KB spool limit
    assert post_image(client, data).status_code == 200
    assert set(os.listdir(tempfile.gettempdir())) <= before


def test_optional_password(tmp_path):
    client = create_app({"APP_PASSWORD": "s3cret", "DATABASE_PATH": tmp_path / "p.db",
                         "MODEL_PATH": tmp_path / "none.pt"}).test_client()
    assert client.get("/").status_code == 401
    assert client.get("/", auth=("any", "s3cret")).status_code == 200
    assert client.get("/api/health").status_code != 401
