import base64
import json
import os
import platform
import socket
import sqlite3
from datetime import datetime, timezone

import cv2
import numpy as np
from flask import Flask, Response, jsonify, request

from face_detector import YuNetFaceDetector

app = Flask(__name__)

MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "10"))
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024

EDGE_TOKEN = os.environ.get("EDGE_TOKEN", "").strip()
WORKER_ID = os.environ.get("WORKER_ID", "").strip() or socket.gethostname()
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
        "worker_id": WORKER_ID,
        "hostname": socket.gethostname(),
        "architecture": platform.machine(),
        "kernel": platform.release(),
        "soc_temp_c": read_soc_temp_c(),
    }


def verify_edge_token():
    if not EDGE_TOKEN:
        return jsonify({
            "error": "EDGE_TOKEN belum dikonfigurasi pada environment server Edge AI."
        }), 500
    incoming = request.headers.get("X-Edge-Token", "").strip()
    if incoming != EDGE_TOKEN:
        return jsonify({
            "error": "Unauthorized: header X-Edge-Token tidak valid atau tidak ditemukan."
        }), 401
    return None


def get_db():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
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
            worker_id TEXT,
            architecture TEXT,
            kernel TEXT
        )
        """
    )
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(detection_logs)").fetchall()}
    if "worker_id" not in cols:
        conn.execute("ALTER TABLE detection_logs ADD COLUMN worker_id TEXT")
    conn.commit()
    return conn


def _fetch_logs_payload(conn):
    rows = conn.execute(
        "SELECT * FROM detection_logs ORDER BY id DESC LIMIT 200"
    ).fetchall()
    total = conn.execute(
        "SELECT COUNT(*) AS cnt, COALESCE(SUM(face_count), 0) AS faces FROM detection_logs"
    ).fetchone()
    worker_rows = conn.execute(
        "SELECT worker_id, COUNT(*) AS cnt FROM detection_logs GROUP BY worker_id"
    ).fetchall()
    worker_counts = {
        (r["worker_id"] or "unknown"): r["cnt"] for r in worker_rows
    }
    return {
        "total_records": total["cnt"],
        "total_faces": total["faces"],
        "worker_counts": worker_counts,
        "logs": [dict(r) for r in rows],
    }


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
    auth_err = verify_edge_token()
    if auth_err is not None:
        return auth_err

    if "image" not in request.files:
        return jsonify({"error": "Field file 'image' wajib dikirim (multipart/form-data)."}), 400

    file_storage = request.files["image"]
    raw_bytes = file_storage.read()
    if not raw_bytes:
        return jsonify({"error": "File gambar kosong."}), 400

    score_thresh = None
    raw_score = request.form.get("score", "").strip()
    if raw_score:
        try:
            score_thresh = max(0.20, min(0.95, float(raw_score)))
        except ValueError:
            return jsonify({"error": "Parameter 'score' harus berupa angka desimal (0.20 - 0.95)."}), 400

    arr = np.frombuffer(raw_bytes, np.uint8)
    image_bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image_bgr is None:
        return jsonify({"error": "Format gambar tidak valid."}), 400

    try:
        detector = get_detector()
        faces, inference_ms, annotated = detector.detect(image_bgr, score_thresh=score_thresh)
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
                (timestamp, filename, file_size_kb, face_count, inference_ms, soc_temp_c, worker_id, architecture, kernel)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ts,
                file_storage.filename or "upload.jpg",
                size_kb,
                len(faces),
                inference_ms,
                sys_info["soc_temp_c"],
                WORKER_ID,
                sys_info["architecture"],
                sys_info["kernel"],
            ),
        )
        row_id = cur.lastrowid

    return jsonify({
        "status": "ok",
        "log_id": row_id,
        "score_thresh": score_thresh if score_thresh is not None else detector.score_thresh,
        "face_count": len(faces),
        "faces": faces,
        "inference_ms": inference_ms,
        "annotated_image_base64": f"data:image/jpeg;base64,{img_b64}",
        "server": sys_info,
    }), 200


@app.get("/api/logs")
def list_logs():
    auth_err = verify_edge_token()
    if auth_err is not None:
        return auth_err
    with get_db() as conn:
        payload = _fetch_logs_payload(conn)

    return jsonify({
        "status": "ok",
        "server": get_system_info(),
        **payload,
    }), 200


@app.get("/api/logs/export")
def export_logs():
    auth_err = verify_edge_token()
    if auth_err is not None:
        return auth_err
    with get_db() as conn:
        payload = _fetch_logs_payload(conn)

    export_doc = {
        "status": "ok",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "server": get_system_info(),
        **payload,
    }
    return Response(
        json.dumps(export_doc, indent=2, ensure_ascii=False),
        status=200,
        mimetype="application/json",
        headers={"Content-Disposition": 'attachment; filename="face_detection_logs.json"'},
    )


@app.route("/api/logs/clear", methods=["POST", "DELETE"])
def clear_logs():
    auth_err = verify_edge_token()
    if auth_err is not None:
        return auth_err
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
