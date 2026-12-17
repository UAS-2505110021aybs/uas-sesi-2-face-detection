import os
import time
import cv2
import numpy as np


class YuNetFaceDetector:
    """Detektor wajah berbasis OpenCV FaceDetectorYN (YuNet ONNX)."""

    def __init__(self, model_path: str, score_thresh: float = 0.6, nms_thresh: float = 0.3, top_k: int = 500):
        if not os.path.isfile(model_path):
            raise FileNotFoundError(
                f"Model YuNet ONNX tidak ditemukan di '{model_path}'. "
                "Jalankan 'python models/download_model.py' terlebih dahulu."
            )
        self.model_path = model_path
        self.score_thresh = score_thresh
        self.nms_thresh = nms_thresh
        self.top_k = top_k

    def detect(self, image_bgr: np.ndarray, score_thresh: float = None):
        thresh = float(score_thresh) if score_thresh is not None else self.score_thresh
        h, w = image_bgr.shape[:2]
        # Skala input jika terlalu besar agar inferensi cepat & hemat RAM
        max_side = 1280
        proc = image_bgr
        if max(h, w) > max_side:
            scale = max_side / float(max(h, w))
            proc = cv2.resize(image_bgr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

        ph, pw = proc.shape[:2]
        detector = cv2.FaceDetectorYN.create(
            self.model_path,
            "",
            (pw, ph),
            thresh,
            self.nms_thresh,
            self.top_k,
        )

        t0 = time.perf_counter()
        _, raw_faces = detector.detect(proc)
        inference_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        faces = []
        annotated = proc.copy()
        if raw_faces is not None and len(raw_faces) > 0:
            for row in raw_faces:
                x, y, bw, bh = [int(round(v)) for v in row[:4]]
                conf = round(float(row[-1]), 4)
                faces.append({
                    "bbox": [x, y, x + bw, y + bh],
                    "confidence": conf,
                })
                cv2.rectangle(annotated, (x, y), (x + bw, y + bh), (34, 197, 94), 2)
                label = f"Face {conf * 100:.1f}%"
                cv2.putText(
                    annotated,
                    label,
                    (x, max(18, y - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (34, 197, 94),
                    2,
                    cv2.LINE_AA,
                )
                # 5 landmark wajah (mata kanan, mata kiri, hidung, sudut mulut)
                for li in range(5):
                    lx = int(round(row[4 + li * 2]))
                    ly = int(round(row[5 + li * 2]))
                    cv2.circle(annotated, (lx, ly), 2, (56, 189, 248), -1)

        return faces, inference_ms, annotated
