# Sesi 2 — Starter Code: Edge AI Deteksi Wajah & Pencatatan Riwayat

Folder ini hanya berisi **kode aplikasi mentah** dan **script/folder model AI** (tanpa `Dockerfile`, `docker-compose.yml`, konfigurasi Nginx, maupun `.env`).

## Struktur Folder

```text
sesi-2-face-detection/
├── edge-ai/                  # Aplikasi Edge AI (dijalankan di NVIDIA Jetson)
│   ├── app.py                # Flask API Deteksi Wajah + SQLite persisten
│   ├── face_detector.py      # Engine OpenCV FaceDetectorYN (YuNet ONNX)
│   ├── requirements.txt      # Dependensi Python (termasuk gunicorn)
│   └── models/
│       └── download_model.py # Unduh YuNet ONNX (~230 KB) bila belum ada
└── dashboard/                # Aplikasi Dashboard Web (dijalankan di Azure VPS)
    ├── app.py                # Flask Web UI (Publik & halaman /admin)
    ├── templates/
    │   ├── index.html        # Halaman publik upload foto & tabel riwayat
    │   └── admin.html        # Halaman admin pengelolaan/reset riwayat
    └── requirements.txt      # Dependensi Python (termasuk gunicorn)
```

## Ringkasan Teknis (Baca Kode untuk Detail Lengkap)

1. **Edge AI (`edge-ai/app.py`)**
   - WSGI Entrypoint: `app:app`
   - Port default: `5000` (variabel lingkungan: `PORT`)
   - Variabel lingkungan penting:
     - `DATA_DIR` — direktori penyimpanan database SQLite persisten (`face_history.db`), default `./data`
     - `MODEL_PATH` — path model YuNet ONNX, default `./models/face_detection_yunet_2023mar.onnx`
     - `MAX_UPLOAD_MB` — batas ukuran upload aplikasi dalam MB, default `10`
   - Endpoint:
     - `GET /health` — *healthcheck*
     - `POST /api/detect-faces` — menerima *multipart form-data* field `image`, mendeteksi wajah & mencatat riwayat ke SQLite
     - `GET /api/logs` — mengambil tabel riwayat pengunjung dari SQLite
     - `POST /api/logs/clear` (atau `DELETE /api/logs/clear`) — menghapus seluruh riwayat (wajib dikunci dengan *HTTP Basic Auth* pada Nginx Azure)

2. **Dashboard (`dashboard/app.py`)**
   - WSGI Entrypoint: `app:app`
   - Port default: `8000` (variabel lingkungan: `PORT`)
   - Endpoint:
     - `GET /` — halaman utama publik (upload foto & tabel riwayat)
     - `GET /admin` — halaman administrasi/reset riwayat (wajib dikunci dengan *HTTP Basic Auth* pada Nginx Azure)
     - `GET /health` — *healthcheck*
