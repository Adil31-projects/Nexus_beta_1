"""On-demand desktop and camera vision. Camera is never left running."""
from __future__ import annotations
import base64
import io
from dataclasses import dataclass

@dataclass(frozen=True)
class VisionFrame:
    jpeg: bytes
    width: int
    height: int
    source: str

def _jpeg(image, source: str, max_width: int, quality: int) -> VisionFrame:
    image = image.convert("RGB")
    image.thumbnail((max_width, max_width))
    stream = io.BytesIO()
    image.save(stream, "JPEG", quality=quality)
    return VisionFrame(stream.getvalue(), image.width, image.height, source)

def capture_screen(max_width: int = 1440, quality: int = 78) -> VisionFrame:
    try:
        import pyautogui
        return _jpeg(pyautogui.screenshot(), "screen", max_width, quality)
    except Exception as exc:
        raise RuntimeError(f"Не удалось получить снимок экрана: {exc}") from exc

def capture_camera(camera_index: int = 0, max_width: int = 1280, quality: int = 78) -> VisionFrame:
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("Для камеры установите opencv-python.") from exc
    import os
    cap = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY)
    try:
        if not cap.isOpened():
            raise RuntimeError("Камера недоступна. Проверьте разрешение в настройках ОС.")
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        ok, frame = cap.read()
        if not ok:
            raise RuntimeError("Камера не вернула изображение.")
        h, w = frame.shape[:2]
        if w > max_width:
            scale = max_width / w
            frame = cv2.resize(frame, (int(w*scale), int(h*scale)), interpolation=cv2.INTER_AREA)
        ok, data = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
        if not ok:
            raise RuntimeError("Не удалось обработать кадр камеры.")
        h, w = frame.shape[:2]
        return VisionFrame(data.tobytes(), w, h, "camera")
    finally:
        cap.release()

def as_data_url(frame: VisionFrame) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(frame.jpeg).decode("ascii")
