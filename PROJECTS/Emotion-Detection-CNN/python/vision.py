"""Shared checkpoint, label order and OpenCV image preparation."""

from pathlib import Path

import cv2
import numpy as np
from tensorflow import keras

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "models" / "expression.h5"
TRAINED = ROOT / "training" / "best.keras"
LABELS = ("Angry", "Disgust", "Fear", "Happy", "Sad", "Surprise", "Neutral")


def load_classifier(path=BASELINE):
    return keras.models.load_model(path, compile=False)


class FaceCropper:
    def __init__(self):
        cascades = Path(cv2.data.haarcascades)
        self.faces = cv2.CascadeClassifier(
            str(cascades / "haarcascade_frontalface_default.xml")
        )
        self.eyes = cv2.CascadeClassifier(str(cascades / "haarcascade_eye.xml"))

    def locate(self, image, scale=1.12):
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        boxes = self.faces.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30)
        )
        if not len(boxes):
            return None
        x, y, w, h = max(boxes, key=lambda b: b[2] * b[3])
        eyes = self.eyes.detectMultiScale(
            gray[y : y + int(h * 0.65), x : x + w], minNeighbors=5
        )
        centers = sorted([(ex + ew / 2, ey + eh / 2) for ex, ey, ew, eh in eyes])
        angle = 0.0
        if len(centers) >= 2:
            dx, dy = np.subtract(centers[-1], centers[0])
            if dx > w * 0.2 and abs(dy) < h * 0.25:
                angle = np.degrees(np.arctan2(dy, dx))
        center = (float(x + w / 2), float(y + h / 2))
        matrix = cv2.getRotationMatrix2D(center, angle, 64 / (max(w, h) * scale))
        matrix[:, 2] += np.subtract((32, 32), center)
        crop = cv2.warpAffine(gray, matrix, (64, 64), borderValue=119)
        tensor = crop.astype("float32")[None, ..., None] / 127.5 - 1
        return (x, y, w, h), tensor
