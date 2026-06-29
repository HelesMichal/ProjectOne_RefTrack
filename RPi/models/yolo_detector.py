from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

from .base import InferenceResult


class YoloDroneModel:
    def __init__(self, model_path: Path) -> None:
        self._model = YOLO(str(model_path))

    def run(self, frame_rgb: np.ndarray, conf: float, iou: float) -> InferenceResult:
        frame_bgr = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)

        results = self._model.predict(frame_bgr, conf=conf, iou=iou, imgsz=640)
        boxes = results[0].boxes

        if len(boxes) == 0:
            annotated_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            return InferenceResult(
                annotated_rgb=annotated_rgb,
                payload={"model": "best.pt", "detection_count": 0, "counts": {},
                         "conf": float(conf), "iou": float(iou)},
                status_text="YOLO done. detections=0",
            )

        # Keep only the single box with the highest confidence score
        confidences = boxes.conf.cpu().numpy()
        best_idx    = int(np.argmax(confidences))
        best_conf   = float(confidences[best_idx])
        best_cls_id = int(boxes.cls[best_idx].cpu().item())
        best_name   = self._model.names[best_cls_id]
        x1, y1, x2, y2 = boxes.xyxy[best_idx].cpu().numpy().astype(int)

        # Draw just that one box
        color = (0, 220, 100)
        cv2.rectangle(frame_bgr, (x1, y1), (x2, y2), color, 2)
        label = f"{best_name}  {best_conf:.0%}"
        (lw, lh), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        cv2.rectangle(frame_bgr, (x1, y1 - lh - baseline - 4), (x1 + lw + 4, y1), color, -1)
        cv2.putText(frame_bgr, label, (x1 + 2, y1 - baseline - 2),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)

        annotated_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

        payload = {
            "model":           "best.pt",
            "detection_count": 1,
            "counts":          {best_name: 1},
            "conf":            float(conf),
            "iou":             float(iou),
            "best_conf":       best_conf,
        }
        return InferenceResult(
            annotated_rgb=annotated_rgb,
            payload=payload,
            status_text=f"YOLO done. best={best_name} ({best_conf:.0%})",
        )
