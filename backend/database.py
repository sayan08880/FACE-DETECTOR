"""Database setup and every query the application runs."""
import logging
import sqlite3

from flask_migrate import Migrate, upgrade
from sqlalchemy import delete, event, func, select, text
from sqlalchemy.engine import Engine

from config import BASE_DIR

from .analytics import distribution
from .models import DetectionHistory, DetectionResult, db

log = logging.getLogger("facedetector.database")
migrate = Migrate()
MIGRATIONS_DIR = str(BASE_DIR / "migrations")


@event.listens_for(Engine, "connect")
def _sqlite_pragmas(connection, _record):
    if isinstance(connection, sqlite3.Connection):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=10000")
        cursor.close()


def init_database(app) -> None:
    path = app.config["DATABASE_PATH"]
    path.parent.mkdir(parents=True, exist_ok=True)
    app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{path}"
    db.init_app(app)
    migrate.init_app(app, db, directory=MIGRATIONS_DIR, render_as_batch=True)
    if app.config["AUTO_MIGRATE"]:
        with app.app_context():
            upgrade(directory=MIGRATIONS_DIR)


def is_healthy() -> bool:
    try:
        db.session.execute(text("SELECT 1 FROM detection_history LIMIT 1"))
        return True
    except Exception:
        log.exception("Database health check failed")
        db.session.rollback()
        return False


def save_detection(summary: dict, faces, **metadata) -> int:
    record = DetectionHistory(**summary, **metadata)
    record.results = [
        DetectionResult(face_number=f.number, confidence_score=round(f.confidence, 4),
                        bounding_box=f.to_dict()["bounding_box"]) for f in faces]
    try:
        db.session.add(record)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return record.id


def list_history(page: int, per_page: int):
    query = select(DetectionHistory).order_by(DetectionHistory.created_at.desc(), DetectionHistory.id.desc())
    return db.paginate(query, page=page, per_page=per_page, error_out=False)


def get_detection(detection_id: int):
    return db.session.get(DetectionHistory, detection_id)


def delete_detection(detection_id: int) -> bool:
    record = get_detection(detection_id)
    if record is None:
        return False
    try:
        db.session.delete(record)
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return True


def delete_all() -> int:
    try:
        db.session.execute(delete(DetectionResult))
        count = db.session.execute(delete(DetectionHistory)).rowcount
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return count


def statistics(recent: int = 20) -> dict:
    h = DetectionHistory
    totals = db.session.execute(select(
        func.count(h.id), func.coalesce(func.sum(h.total_faces), 0), func.avg(h.processing_time))).one()
    scores = db.session.scalars(select(DetectionResult.confidence_score)).all()
    latest = db.session.scalars(select(h).order_by(h.created_at.desc(), h.id.desc()).limit(recent)).all()
    detections, faces, avg_time = totals
    return {
        "total_detections": detections,
        "total_faces": faces,
        "average_faces_per_image": round(faces / detections, 2) if detections else None,
        "average_confidence": round(sum(scores) / len(scores), 4) if scores else None,
        "average_processing_time": round(avg_time, 4) if avg_time is not None else None,
        "confidence_distribution": distribution(scores),
        "recent": [{"id": r.id, "total_faces": r.total_faces, "processing_time": r.processing_time,
                    "created_at": r.to_dict()["created_at"]} for r in reversed(latest)],
    }
