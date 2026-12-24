
"""Application factory."""
import hmac
import logging
import os
import time

from flask import Flask, Response, g, jsonify, request
from werkzeug.exceptions import HTTPException

from config import BASE_DIR, Config

from .database import init_database
from .detector import FaceDetector
from .routes import api, pages
from .storage import InMemoryRequest
from .validators import ValidationError

log = logging.getLogger("facedetector")


def create_app(overrides: dict | None = None) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static")
    )

    app.config.from_object(Config)
    app.config.update(overrides or {})
    app.request_class = InMemoryRequest

    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )

    init_database(app)

    detector = FaceDetector(
        app.config["MODEL_PATH"],
        device=app.config["DEVICE"],
        image_size=app.config["IMAGE_SIZE"],
        max_detections=app.config["MAX_DETECTIONS"],
        torch_threads=app.config["TORCH_THREADS"]
    )

    detector.load()
    app.extensions["detector"] = detector

    app.register_blueprint(pages)
    app.register_blueprint(api)

    _register_hooks(app)
    _register_errors(app)

    return app


def _register_hooks(app: Flask) -> None:
    # Exact frontend origins allowed to access the API.
    allowed_origins = {
        origin.strip()
        for origin in os.getenv("CORS_ALLOWED_ORIGINS", "").split(",")
        if origin.strip()
    }

    @app.before_request
    def start_and_authorize():
        g.started = time.perf_counter()

        # Handle browser CORS preflight requests.
        if request.method == "OPTIONS":
            origin = request.headers.get("Origin", "")

            if (
                origin in allowed_origins
                and request.path.startswith("/api/")
            ):
                return Response(status=204)

            return Response("CORS origin not allowed", status=403)

        # Existing optional Basic Authentication.
        password = app.config["APP_PASSWORD"]

        if password and request.path != "/api/health":
            auth = request.authorization
            supplied = (auth.password or "") if auth else ""

            if not hmac.compare_digest(
                supplied.encode(),
                password.encode()
            ):
                return Response(
                    "Authentication required",
                    401,
                    {
                        "WWW-Authenticate":
                        'Basic realm="AI Face Detector"'
                    }
                )

        return None

    @app.after_request
    def finish(response):
        # Security headers.
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"

        connect_sources = ["'self'"]
        if app.config["API_BASE_URL"]:
            connect_sources.append(app.config["API_BASE_URL"])

        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "img-src 'self' blob: data:; "
            "style-src 'self'; "
            "script-src 'self'; "
            f"connect-src {' '.join(connect_sources)}; "
            "frame-ancestors 'none'"
        )

        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"

            origin = request.headers.get("Origin", "")

            # Add CORS headers only for approved frontend origins.
            if origin in allowed_origins:
                response.headers["Access-Control-Allow-Origin"] = origin
                response.headers["Vary"] = "Origin"

                response.headers["Access-Control-Allow-Methods"] = (
                    "GET, POST, DELETE, OPTIONS"
                )

                response.headers["Access-Control-Allow-Headers"] = (
                    "Content-Type"
                )
                response.headers["Access-Control-Allow-Credentials"] = "true"

                response.headers["Access-Control-Max-Age"] = "600"

        log.info(
            "%s %s -> %s (%.0f ms)",
            request.method,
            request.path,
            response.status_code,
            (
                time.perf_counter()
                - g.get("started", time.perf_counter())
            ) * 1000
        )

        return response


def _register_errors(app: Flask) -> None:

    def fail(status: int, code: str, message: str):
        return (
            jsonify(
                success=False,
                error={
                    "code": code,
                    "message": message
                }
            ),
            status
        )

    @app.errorhandler(ValidationError)
    def invalid(error):
        return fail(
            error.status,
            error.code,
            error.message
        )

    @app.errorhandler(HTTPException)
    def http_error(error):
        if error.code == 413:
            return fail(
                413,
                "file_too_large",
                (
                    f"Upload exceeds the "
                    f"{app.config['MAX_UPLOAD_MB']} MB limit."
                )
            )

        return fail(
            error.code,
            error.name.lower().replace(" ", "_"),
            error.description
        )

    @app.errorhandler(Exception)
    def unexpected(error):
        log.exception("Unhandled error")

        return fail(
            500,
            "internal_error",
            "Something went wrong on the server."
        )

