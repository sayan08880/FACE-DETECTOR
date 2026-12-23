"""YOLOv8 model loading, health and inference. No database or HTTP code here."""
import logging
import os
import threading
from dataclasses import dataclass
from pathlib import Path

# Never let Ultralytics download, pip-install or phone home at runtime.
os.environ.setdefault("YOLO_OFFLINE", "true")
os.environ.setdefault("YOLO_AUTOINSTALL", "false")

import numpy as np
import torch
from ultralytics import YOLO

log = logging.getLogger("facedetector.detector")


class ModelUnavailableError(RuntimeError):
    pass


@dataclass(frozen=True)
class Face:
    number: int
    confidence: float
    box: tuple[int, int, int, int]  # x1, y1, x2, y2 in original image pixels

    def to_dict(self) -> dict:
        x1, y1, x2, y2 = self.box
        return {"face_number": self.number, "confidence": round(self.confidence, 4),
                "bounding_box": {"x1": x1, "y1": y1, "x2": x2, "y2": y2,
                                 "width": x2 - x1, "height": y2 - y1}}


class FaceDetector:
    def __init__(self, model_path, device="cpu", image_size=640, max_detections=1000, torch_threads=0):
        self.model_path = Path(model_path)
        self.requested_device = device
        self.image_size = image_size
        self.max_detections = max_detections
        self.torch_threads = torch_threads
        self.device = "cpu"
        self._model = None
        self._lock = threading.Lock()  # Ultralytics predictors are not thread-safe

    def load(self) -> bool:
        with self._lock:
            if self._model is not None:
                return True
            if not self.model_path.is_file():
                log.error("Model file %s is missing", self.model_path.name)
                return False
            try:
                if self.torch_threads > 0:
                    torch.set_num_threads(self.torch_threads)
                if self.requested_device in ("auto", "cuda") and torch.cuda.is_available():
                    self.device = "cuda:0"
                model = YOLO(str(self.model_path), task="detect")
                # Warm-up so the first user request is not the slow one.
                model.predict(np.zeros((64, 64, 3), dtype=np.uint8), device=self.device,
                              imgsz=self.image_size, verbose=False)
                self._model = model
                log.info("Loaded %s on %s", self.model_path.name, self.device)
                return True
            except Exception:
                log.exception("Could not load the model")
                return False

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def detect(self, image_bgr: np.ndarray, confidence: float) -> list[Face]:
        """Run one genuine inference. Faces are ordered by descending confidence."""
        if self._model is None:
            raise ModelUnavailableError("The detection model is not loaded.")
        with self._lock:
            result = self._model.predict(
                image_bgr, conf=confidence, imgsz=self.image_size, device=self.device,
                max_det=self.max_detections, save=False, verbose=False)[0]
        boxes = result.boxes
        rows = sorted(zip(boxes.conf.cpu().tolist(), boxes.xyxy.cpu().tolist()),
                      key=lambda row: row[0], reverse=True)
        height, width = image_bgr.shape[:2]
        faces = []
        for number, (score, (x1, y1, x2, y2)) in enumerate(rows, start=1):
            box = (max(0, round(x1)), max(0, round(y1)), min(width, round(x2)), min(height, round(y2)))
            faces.append(Face(number, float(score), box))
        return faces

    def info(self) -> dict:
        info = {"loaded": self.is_loaded, "model_file": self.model_path.name, "device": self.device,
                "input_size": self.image_size, "max_detections": self.max_detections}
        if not self.is_loaded:
            return info
        checkpoint = self._model.ckpt or {}
        train_args = checkpoint.get("train_args") or {}
        metrics = checkpoint.get("train_metrics") or {}
        keys = {"precision": "metrics/precision(B)", "recall": "metrics/recall(B)",
                "map50": "metrics/mAP50(B)", "map50_95": "metrics/mAP50-95(B)"}
        info.update(
            classes=list(self._model.names.values()),
            task=self._model.task,
            parameters=sum(p.numel() for p in self._model.model.parameters()),
            file_size_bytes=self.model_path.stat().st_size,
            training_epochs=train_args.get("epochs"),
            training_image_size=train_args.get("imgsz"),
            checkpoint_metrics={name: round(float(metrics[key]), 4)
                                for name, key in keys.items() if key in metrics})
        return info
