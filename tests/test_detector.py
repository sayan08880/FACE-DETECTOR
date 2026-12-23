import base64
from io import BytesIO

from PIL import Image

from backend.validators import decode_image
from conftest import needs_model, post_image, sample_bytes

pytestmark = needs_model


def _image(name):
    return decode_image(sample_bytes(name), 25_000_000)


def test_model_loads_once(app):
    detector = app.extensions["detector"]
    first = detector._model
    assert detector.is_loaded and detector.load()
    assert detector._model is first
    assert detector.info()["classes"] == ["face"]


def test_multiple_faces_and_boxes(app):
    image = _image("zidane.jpg")
    faces = app.extensions["detector"].detect(image, 0.45)
    assert len(faces) >= 2
    height, width = image.shape[:2]
    for number, face in enumerate(faces, start=1):
        x1, y1, x2, y2 = face.box
        assert face.number == number
        assert 0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height
        assert 0.45 <= face.confidence <= 1


def test_filtering_matches_real_inference_at_each_threshold(app):
    """Justifies /api/compare running the model only once."""
    detector = app.extensions["detector"]
    for name in ("bus.jpg", "zidane.jpg"):
        image = _image(name)
        base = [f.confidence for f in detector.detect(image, 0.05)]
        for threshold in (0.25, 0.35, 0.45, 0.55, 0.65, 0.75):
            direct = [f.confidence for f in detector.detect(image, threshold)]
            assert direct == [c for c in base if c > threshold]


def test_annotated_image_downloads_as_valid_jpeg(client):
    body = post_image(client, sample_bytes("zidane.jpg")).get_json()
    header, payload = body["annotated_image"].split(",", 1)
    assert header == "data:image/jpeg;base64"
    image = Image.open(BytesIO(base64.b64decode(payload)))
    image.load()
    stats = body["statistics"]
    assert image.size == (stats["image_width"], stats["image_height"])
