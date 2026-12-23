"""Draw numbered boxes and encode the annotated image, fully in memory."""
import cv2
import numpy as np

BOX_COLOR = (255, 190, 80)  # BGR
TEXT_COLOR = (20, 20, 20)


def annotate(image_bgr: np.ndarray, faces) -> np.ndarray:
    canvas = image_bgr.copy()
    longest = max(canvas.shape[:2])
    thickness = max(1, round(longest / 450))
    base_scale = max(0.4, longest / 1600)
    font = cv2.FONT_HERSHEY_SIMPLEX
    for face in faces:
        x1, y1, x2, y2 = face.box
        cv2.rectangle(canvas, (x1, y1), (x2, y2), BOX_COLOR, thickness, cv2.LINE_AA)
    # Labels go on top of all boxes so they stay readable in crowds.
    for face in faces:
        x1, y1, x2, _ = face.box
        label = f"#{face.number} {face.confidence:.0%}"
        text_w = cv2.getTextSize(label, font, base_scale, 1)[0][0]
        scale = base_scale
        if text_w > (x2 - x1) * 1.6:  # small face: show the number only
            label, scale = str(face.number), base_scale * 0.8
        line = max(1, round(scale * 1.6))
        (w, h), baseline = cv2.getTextSize(label, font, scale, line)
        pad = max(2, thickness)
        left = max(0, min(x1, canvas.shape[1] - w - 2 * pad))
        top = y1 - h - baseline - pad
        if top < 0:
            top = y1
        cv2.rectangle(canvas, (left, top), (left + w + 2 * pad, top + h + baseline + pad), BOX_COLOR, -1)
        cv2.putText(canvas, label, (left + pad, top + h + pad // 2), font, scale, TEXT_COLOR, line, cv2.LINE_AA)
    return canvas


def encode_jpeg(image_bgr: np.ndarray, quality: int = 92) -> bytes:
    ok, buffer = cv2.imencode(".jpg", image_bgr, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise RuntimeError("Could not encode the annotated image")
    return buffer.tobytes()
