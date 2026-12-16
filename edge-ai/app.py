import base64
import os
import platform
import socket
import sqlite3
from datetime import datetime, timezone

import cv2
import numpy as np
from flask import Flask, jsonify, request

from face_detector import YuNetFaceDetector

app = Flask(__name__)

MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "10"))
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024

DATA_DIR = os.environ.get("DATA_DIR", os.path.join(os.path.dirname(__file__), "data"))
DB_PATH = os.path.join(DATA_DIR, "face_history.db")
MODEL_PATH = os.environ.get(
    "MODEL_PATH",
    os.path.join(os.path.dirname(__file__), "models", "face_detection_yunet_2023mar.onnx"),
)

_detector = None


def get_detector() -> YuNetFaceDetector:
    global _detector
    if _detector is None:
        _detector = YuNetFaceDetector(MODEL_PATH)
    return _detector


def read_soc_temp_c():
    for path in (
        "/sys/devices/virtual/thermal/thermal_zone0/temp",
        "/sys/class/thermal/thermal_zone0/temp",
    ):
        if os.path.isfile(path):
            try:
                raw = float(open(path, "r", encoding="utf-8").read().strip())
                return round(raw / 1000.0 if raw > 200 else raw, 1)
            except Exception:
                pass
    return None


def get_system_info():
    return {
        "hostname": socket.gethostname(),
        "architecture": platform.machine(),
        "kernel": platform.release(),
        "soc_temp_c": read_soc_temp_c(),
    }


def get_db():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS detection_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            filename TEXT NOT NULL,
            file_size_kb REAL NOT NULL,
            face_count INTEGER NOT NULL,
            inference_ms REAL NOT NULL,
            soc_temp_c REAL,
            architecture TEXT,
            kernel TEXT
        )
        """
    )
    conn.commit()
    return conn


@app.get("/health")
def health():
    return jsonify({
        "status": "healthy",
        "service": "sesi-2-edge-face-detection",
        "model_ready": os.path.isfile(MODEL_PATH),
        "db_path": DB_PATH,
        **get_system_info(),
    }), 200


@app.post("/api/detect-faces")
def detect_faces():
    if "image" not in request.files:
        return jsonify({"error": "Field file 'image' wajib dikirim (multipart/form-data)."}), 400

    file_storage = request.files["image"]
    raw_bytes = file_storage.read()
    if not raw_bytes:
        return jsonify({"error": "File gambar kosong."}), 400

    arr = np.frombuffer(raw_bytes, np.uint8)
    image_bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image_bgr is None:
        return jsonify({"error": "Format gambar tidak valid."}), 400

    try:
        detector = get_detector()
        faces, inference_ms, annotated = detector.detect(image_bgr)
    except Exception as exc:
        return jsonify({"error": f"Gagal menjalankan deteksi wajah: {exc}"}), 500

    ok, enc = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
    if not ok:
        return jsonify({"error": "Gagal mengenkode gambar hasil deteksi."}), 500
    img_b64 = base64.b64encode(enc.tobytes()).decode("ascii")

    sys_info = get_system_info()
    ts = datetime.now(timezone.utc).isoformat()
    size_kb = round(len(raw_bytes) / 1024.0, 1)

    with get_db() as conn:
        cur = conn.execute(
            """
            INSERT INTO detection_logs
                (timestamp, filename, file_size_kb, face_count, inference_ms, soc_temp_c, architecture, kernel)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ts,
                file_storage.filename or "upload.jpg",
                size_kb,
                len(faces),
                inference_ms,
                sys_info["soc_temp_c"],
                sys_info["architecture"],
                sys_info["kernel"],
            ),
        )
        row_id = cur.lastrowid

    return jsonify({
        "status": "ok",
        "log_id": row_id,
        "face_count": len(faces),
        "faces": faces,
        "inference_ms": inference_ms,
        "annotated_image_base64": f"data:image/jpeg;base64,{img_b64}",
        "server": sys_info,
    }), 200


@app.get("/api/logs")
def list_logs():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM detection_logs ORDER BY id DESC LIMIT 100"
        ).fetchall()
        total = conn.execute("SELECT COUNT(*) AS cnt, COALESCE(SUM(face_count), 0) AS faces FROM detection_logs").fetchone()

    return jsonify({
        "status": "ok",
        "total_records": total["cnt"],
        "total_faces": total["faces"],
        "server": get_system_info(),
        "logs": [dict(r) for r in rows],
    }), 200


@app.route("/api/logs/clear", methods=["POST", "DELETE"])
def clear_logs():
    with get_db() as conn:
        cur = conn.execute("DELETE FROM detection_logs")
        deleted = cur.rowcount
    return jsonify({
        "status": "ok",
        "message": f"Riwayat deteksi berhasil dibersihkan ({deleted} baris dihapus).",
        "deleted_count": deleted,
        "server": get_system_info(),
    }), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)
