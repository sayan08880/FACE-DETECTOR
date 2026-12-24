"""Environment-driven configuration shared by local and Render runs."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _path(value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else BASE_DIR / path


def _flag(name: str, default: str = "true") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


class Config:
    MODEL_PATH = _path(os.getenv("MODEL_PATH", "models/best.pt"))
    DATABASE_PATH = _path(os.getenv("DATABASE_PATH", "instance/face_detection.db"))
    DEVICE = os.getenv("DEVICE", "cpu")  # cpu | auto | cuda
    IMAGE_SIZE = 640
    MAX_DETECTIONS = 1000
    TORCH_THREADS = int(os.getenv("TORCH_THREADS", "0"))  # 0 = PyTorch default

    DEFAULT_CONFIDENCE = 0.45
    MIN_CONFIDENCE = 0.05
    MAX_CONFIDENCE = 0.95
    CONFIDENCE_PRESETS = (0.25, 0.35, 0.45, 0.55, 0.65, 0.75)

    MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "10"))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024
    MAX_IMAGE_PIXELS = int(os.getenv("MAX_IMAGE_PIXELS", "25000000"))
    STORE_FILENAMES = _flag("STORE_FILENAMES")

    APP_PASSWORD = os.getenv("APP_PASSWORD", "")  # empty = no login prompt
    # Empty keeps the bundled Flask UI on same-origin; set this to the Render API URL
    # when the UI is hosted separately on Cloudflare Pages.
    API_BASE_URL = os.getenv("API_BASE_URL", "").strip().rstrip("/")
    AUTO_MIGRATE = _flag("AUTO_MIGRATE")

    SQLALCHEMY_TRACK_MODIFICATIONS = False
