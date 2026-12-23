"""SQLAlchemy models. Only numbers and metadata - never image data."""
from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class DetectionHistory(db.Model):
    __tablename__ = "detection_history"

    id = db.Column(db.Integer, primary_key=True)
    image_filename = db.Column(db.String(255))
    total_faces = db.Column(db.Integer, nullable=False)
    average_confidence = db.Column(db.Float)  # NULL when no face was found
    highest_confidence = db.Column(db.Float)
    lowest_confidence = db.Column(db.Float)
    confidence_threshold = db.Column(db.Float, nullable=False)
    processing_time = db.Column(db.Float, nullable=False)
    image_width = db.Column(db.Integer, nullable=False)
    image_height = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    results = db.relationship("DetectionResult", back_populates="detection",
                              cascade="all, delete-orphan", passive_deletes=True,
                              order_by="DetectionResult.face_number")

    def to_dict(self, include_results: bool = False) -> dict:
        fields = ("id", "image_filename", "total_faces", "average_confidence", "highest_confidence",
                  "lowest_confidence", "confidence_threshold", "processing_time",
                  "image_width", "image_height")
        data = {name: getattr(self, name) for name in fields}
        data["created_at"] = self.created_at.isoformat(timespec="seconds") + "Z"
        if include_results:
            data["faces"] = [r.to_dict() for r in self.results]
        return data


class DetectionResult(db.Model):
    __tablename__ = "detection_results"
    __table_args__ = (db.UniqueConstraint("detection_id", "face_number", name="uq_result_face"),)

    id = db.Column(db.Integer, primary_key=True)
    detection_id = db.Column(
        db.Integer, db.ForeignKey("detection_history.id", ondelete="CASCADE"),
        nullable=False, index=True)
    face_number = db.Column(db.Integer, nullable=False)
    confidence_score = db.Column(db.Float, nullable=False)
    bounding_box = db.Column(db.JSON, nullable=False)

    detection = db.relationship("DetectionHistory", back_populates="results")

    def to_dict(self) -> dict:
        return {"face_number": self.face_number, "confidence": self.confidence_score,
                "bounding_box": self.bounding_box}
