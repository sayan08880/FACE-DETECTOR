"""Validation of everything the client sends."""
import math
import warnings
from io import BytesIO
from pathlib import PurePosixPath

import numpy as np
from PIL import Image, ImageOps
from werkzeug.utils import secure_filename

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
ALLOWED_FORMATS = {"JPEG", "PNG", "MPO"}  # MPO: multi-picture JPEG from some phones


class ValidationError(Exception):
    def __init__(self, message: str, code: str = "invalid_request", status: int = 400):
        super().__init__(message)
        self.message, self.code, self.status = message, code, status


def validate_extension(filename: str) -> None:
    if PurePosixPath((filename or "").replace("\\", "/")).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValidationError("Only JPG, JPEG and PNG files are supported.", "unsupported_format", 415)


def clean_filename(filename: str) -> str | None:
    """Metadata only. The result is never used as a filesystem path."""
    return secure_filename(filename or "")[:255] or None


def decode_image(data: bytes, max_pixels: int) -> np.ndarray:
    """Fully decode the upload and return an upright BGR array."""
    if not data:
        raise ValidationError("The uploaded file is empty.", "empty_file")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as image:
                if image.format not in ALLOWED_FORMATS:
                    raise ValidationError("The file content is not a JPEG or PNG image.",
                                          "unsupported_format", 415)
                if image.width * image.height > max_pixels:
                    raise ValidationError(
                        f"Image is too large (limit {max_pixels / 1e6:.0f} megapixels).",
                        "image_too_large", 413)
                upright = ImageOps.exif_transpose(image)
                if upright.has_transparency_data:
                    rgba = upright.convert("RGBA")
                    upright = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba)
                rgb = np.asarray(upright.convert("RGB"))
    except ValidationError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ValidationError("Image dimensions are too large.", "image_too_large", 413) from None
    except Exception:
        raise ValidationError("The file is corrupt or is not a valid image.", "invalid_image") from None
    return rgb[:, :, ::-1].copy()


def parse_threshold(raw, default: float, low: float, high: float) -> float:
    if raw is None or str(raw).strip() == "":
        return default
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise ValidationError("Confidence threshold must be a number.", "invalid_threshold") from None
    if not math.isfinite(value) or not low <= value <= high:
        raise ValidationError(f"Confidence threshold must be between {low} and {high}.", "invalid_threshold")
    return round(value, 4)


def parse_threshold_list(raw, defaults, low: float, high: float) -> list[float]:
    if raw is None or not str(raw).strip():
        return list(defaults)
    parts = str(raw).split(",")
    if len(parts) > 20:
        raise ValidationError("Compare at most 20 thresholds.", "invalid_threshold")
    return sorted({parse_threshold(p, low, low, high) for p in parts if p.strip()}) or list(defaults)


def parse_int(raw, name: str, default: int, low: int, high: int) -> int:
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ValidationError(f"'{name}' must be a whole number.") from None
    if not low <= value <= high:
        raise ValidationError(f"'{name}' must be between {low} and {high}.")
    return value
