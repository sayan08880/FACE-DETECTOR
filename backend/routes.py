"""Page and REST API routing. Orchestrates the other modules."""
import logging
import time

from flask import Blueprint, current_app, jsonify, request, send_from_directory
from sqlalchemy.exc import SQLAlchemyError

from config import FRONTEND_DIR

from . import analytics, database
from .detector import ModelUnavailableError
from .image_processor import annotate, encode_jpeg
from .storage import read_upload, to_data_url
from .validators import (ValidationError, clean_filename, decode_image, parse_int,
                         parse_threshold, parse_threshold_list, validate_extension)

log = logging.getLogger("facedetector.api")
pages = Blueprint("pages", __name__)
api = Blueprint("api", __name__, url_prefix="/api")


def ok(status: int = 200, **data):
    return jsonify(success=True, **data), status


@pages.get("/")
def index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@pages.get("/config.js")
def frontend_config():
    return send_from_directory(FRONTEND_DIR, "config.js")


@api.errorhandler(SQLAlchemyError)
def database_error(_error):
    log.exception("Database error")
    return jsonify(success=False, error={"code": "database_error",
                                         "message": "The database is unavailable."}), 503


@api.errorhandler(ModelUnavailableError)
def model_error(_error):
    return jsonify(success=False, error={"code": "model_unavailable",
                                         "message": "The detection model is not available."}), 503


def _uploaded_image():
    upload = request.files.get("image")
    if upload is None or not upload.filename:
        raise ValidationError("Attach an image in the 'image' field.", "missing_image")
    validate_extension(upload.filename)
    name = upload.filename
    image = decode_image(read_upload(upload), current_app.config["MAX_IMAGE_PIXELS"])
    return name, image


def _bounds():
    return current_app.config["MIN_CONFIDENCE"], current_app.config["MAX_CONFIDENCE"]


@api.post("/detect")
def detect():
    threshold = parse_threshold(request.form.get("confidence"),
                                current_app.config["DEFAULT_CONFIDENCE"], *_bounds())
    name, image = _uploaded_image()
    started = time.perf_counter()
    faces = current_app.extensions["detector"].detect(image, threshold)
    annotated = encode_jpeg(annotate(image, faces))
    elapsed = round(time.perf_counter() - started, 4)

    scores = [f.confidence for f in faces]
    summary = analytics.summarize(scores)
    height, width = image.shape[:2]
    record_id = None
    try:
        record_id = database.save_detection(
            summary, faces,
            image_filename=clean_filename(name) if current_app.config["STORE_FILENAMES"] else None,
            confidence_threshold=threshold, processing_time=elapsed,
            image_width=width, image_height=height)
    except SQLAlchemyError:
        log.exception("Could not save detection history")  # still return the result

    return ok(detection_id=record_id, saved_to_history=record_id is not None,
              statistics={**summary, "processing_time": elapsed, "image_width": width,
                          "image_height": height, "confidence_threshold": threshold},
              faces=[f.to_dict() for f in faces],
              confidence_distribution=analytics.distribution(scores),
              annotated_image=to_data_url(annotated))


@api.post("/compare")
def compare():
    thresholds = parse_threshold_list(request.form.get("thresholds"),
                                      current_app.config["CONFIDENCE_PRESETS"], *_bounds())
    _, image = _uploaded_image()
    started = time.perf_counter()
    faces = current_app.extensions["detector"].detect(image, thresholds[0])
    elapsed = round(time.perf_counter() - started, 4)
    return ok(results=analytics.compare_thresholds([f.confidence for f in faces], thresholds),
              inference_runs=1, inference_threshold=thresholds[0], processing_time=elapsed)


@api.get("/history")
def history():
    page = parse_int(request.args.get("page"), "page", 1, 1, 1_000_000)
    per_page = parse_int(request.args.get("per_page"), "per_page", 10, 1, 100)
    result = database.list_history(page, per_page)
    return ok(items=[r.to_dict() for r in result.items], page=page, per_page=per_page,
              total=result.total, pages=result.pages)


@api.get("/history/statistics")
def history_statistics():
    return ok(statistics=database.statistics())


@api.get("/history/<int:detection_id>")
def history_item(detection_id):
    record = database.get_detection(detection_id)
    if record is None:
        raise ValidationError("Detection not found.", "not_found", 404)
    return ok(detection=record.to_dict(include_results=True))


@api.delete("/history/<int:detection_id>")
def history_delete(detection_id):
    if not database.delete_detection(detection_id):
        raise ValidationError("Detection not found.", "not_found", 404)
    return ok(deleted=1)


@api.delete("/history")
def history_clear():
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or body.get("confirm") is not True:
        raise ValidationError('Send JSON {"confirm": true} to delete all history.', "confirmation_required")
    return ok(deleted=database.delete_all())


@api.get("/health")
def health():
    checks = {"application": True,
              "model": current_app.extensions["detector"].is_loaded,
              "database": database.is_healthy()}
    healthy = all(checks.values())
    return jsonify(success=healthy, status="healthy" if healthy else "unhealthy",
                   checks=checks), 200 if healthy else 503


@api.get("/model-info")
def model_info():
    config = current_app.config
    return ok(model=current_app.extensions["detector"].info(),
              confidence={"default": config["DEFAULT_CONFIDENCE"], "min": config["MIN_CONFIDENCE"],
                          "max": config["MAX_CONFIDENCE"], "presets": list(config["CONFIDENCE_PRESETS"])},
              upload={"max_mb": config["MAX_UPLOAD_MB"], "formats": ["jpg", "jpeg", "png"],
                      "max_pixels": config["MAX_IMAGE_PIXELS"]})
