import os
import urllib.request

MODEL_URL = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
OUT_PATH = os.path.join(os.path.dirname(__file__), "face_detection_yunet_2023mar.onnx")


def main():
    if os.path.isfile(OUT_PATH) and os.path.getsize(OUT_PATH) > 100_000:
        print(f"Model sudah tersedia: {OUT_PATH} ({os.path.getsize(OUT_PATH):,} bytes)")
        return
    print(f"Mengunduh YuNet ONNX dari {MODEL_URL} ...")
    urllib.request.urlretrieve(MODEL_URL, OUT_PATH)
    print(f"Selesai: {OUT_PATH} ({os.path.getsize(OUT_PATH):,} bytes)")


if __name__ == "__main__":
    main()
