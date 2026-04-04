import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import APIRouter, Request  # type: ignore
from pydantic import BaseModel  # type: ignore
import base64
import numpy as np  # type: ignore
import cv2  # type: ignore
import shutil
from pathlib import Path

# ── DeepFace Bootloader Injection ─────────────────────────────────────────────
# The official DeepFace v1.0 Github URL is permanently 404. It causes cloud
# deploys to repeatedly download a 9-byte error file and crash.  We bundle a
# valid .h5 weight file and copy it aggressively.
home = str(Path.home())
df_weights_dir = os.path.join(home, ".deepface", "weights")
target_weights = os.path.join(df_weights_dir, "facial_expression_model_weights.h5")
bundled_weights = os.path.join(
    os.path.dirname(__file__), "..", "models", "facial_expression_model_weights.h5"
)

os.makedirs(df_weights_dir, exist_ok=True)
if os.path.exists(bundled_weights) and not os.path.exists(target_weights):
    print(f"[Bootloader] Injecting bundled DeepFace weights into {target_weights}...")
    shutil.copy(bundled_weights, target_weights)

import importlib.util
HAS_DEEPFACE = importlib.util.find_spec("deepface") is not None
if HAS_DEEPFACE:
    print("[FaceAnalysis] ✅ DeepFace detected. Will load lazily on first request.")
    # Eagerly check that TensorFlow can actually import (NumPy 2.x breaks it)
    try:
        import tensorflow as tf  # type: ignore  # noqa: F401
        print(f"[FaceAnalysis] ✅ TensorFlow {tf.__version__} loaded OK")
    except Exception as tf_err:
        print(f"[FaceAnalysis] ❌ TensorFlow import FAILED — likely NumPy>=2: {tf_err}")
        print("[FaceAnalysis]    Fix: pip install 'numpy<2' then restart the server.")
        HAS_DEEPFACE = False
else:
    print("[FaceAnalysis] ⚠️ DeepFace not available.")

router = APIRouter()

# Frame-skip counter — analyze every Nth frame to skip blurry transitions
_frame_counter = 0
FRAME_SKIP = 3  # process 1 in every 3 frames

# ── Distress weights (used in score, NOT in classification) ───────────────────
DISTRESS_WEIGHTS = {"sad": 1.0, "fear": 0.9, "angry": 0.7, "disgust": 0.5}

# ── Default emotion thresholds ────────────────────────────────────────────────
THRESHOLDS = {
    "happy":    25.0,
    "sad":      10.0,
    "angry":    12.0,
    "fear":     10.0,
    "disgust":   8.0,
    "surprise":  8.0,
    "neutral":  60.0,
}

# ── User Calibration (loaded from calibration/user_calibration.json) ──────────
_calibration_offsets: dict = {}  # per-emotion score adjustments

_calibration_path = os.path.join(
    os.path.dirname(__file__), "..", "calibration", "user_calibration.json"
)
if os.path.exists(_calibration_path):
    try:
        import json
        with open(_calibration_path, "r") as f:
            _cal_data = json.load(f)
        _calibration_offsets = _cal_data.get("emotion_offsets", {})
        _cal_thresholds = _cal_data.get("adjusted_thresholds", {})
        if _cal_thresholds:
            THRESHOLDS.update({k: float(v) for k, v in _cal_thresholds.items()})
        print(f"[FaceAnalysis] ✅ User calibration loaded ({_cal_data.get('num_images', 0)} images)")
        print(f"[FaceAnalysis]    Offsets: {_calibration_offsets}")
        print(f"[FaceAnalysis]    Thresholds: {THRESHOLDS}")
    except Exception as cal_err:
        print(f"[FaceAnalysis] ⚠️ Calibration load failed: {cal_err}")
else:
    print("[FaceAnalysis] ℹ️ No user calibration found. Run: python calibration/calibrate.py")

# Priority order when multiple emotions exceed their threshold
PRIORITY_ORDER = ["fear", "angry", "sad", "disgust", "surprise", "happy", "neutral"]


def apply_calibration_offsets(raw: dict) -> dict:
    """
    Apply user-specific calibration offsets to raw emotion scores.
    This corrects the model's bias for the user's specific face.
    """
    if not _calibration_offsets:
        return raw
    corrected = {}
    for emotion, score in raw.items():
        offset = _calibration_offsets.get(emotion, 0.0)
        corrected[emotion] = max(0.0, min(100.0, score + offset))
    return corrected


def classify_emotion(raw: dict) -> tuple[str, float]:
    """
    Custom classifier that replaces DeepFace's naive argmax dominant_emotion.

    Strategy:
      1. Find all emotions that exceed their individual threshold.
      2. Among those, pick the one with highest priority (PRIORITY_ORDER).
      3. If none exceed threshold, fall back to argmax (still better than always neutral).

    Returns (dominant_emotion, confidence_0_to_1)
    """
    eligible = {
        emotion: score
        for emotion, score in raw.items()
        if score >= THRESHOLDS.get(emotion, 50.0)
    }

    if eligible:
        # Pick by priority order (fear > angry > sad > ... > neutral)
        for candidate in PRIORITY_ORDER:
            if candidate in eligible:
                confidence = eligible[candidate] / 100.0
                return candidate, round(confidence, 4)

    # Fallback: plain argmax (neutral likely, but at least it's honest)
    dominant = max(raw, key=lambda k: raw[k])
    return dominant, round(raw[dominant] / 100.0, 4)


def preprocess_frame(img: np.ndarray) -> np.ndarray:
    """
    Lightweight preprocessing to improve DeepFace emotion accuracy:
      - Histogram equalisation per channel (CLAHE) fixes uneven lighting
      - Slight sharpening recovers detail lost in low-res webcam frames
    """
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    l_eq = clahe.apply(l_ch)
    lab_eq = cv2.merge([l_eq, a_ch, b_ch])
    enhanced = cv2.cvtColor(lab_eq, cv2.COLOR_LAB2BGR)

    # Mild unsharp mask
    blur = cv2.GaussianBlur(enhanced, (0, 0), 3)
    sharpened = cv2.addWeighted(enhanced, 1.4, blur, -0.4, 0)
    return sharpened


class ImageRequest(BaseModel):
    image_base64: str


@router.post("/analyze-face")
async def analyze_face(request: Request, body: ImageRequest):
    # ── Decode image ──────────────────────────────────────────────────────────
    try:
        header, encoded = body.image_base64.split(",", 1)
        img_bytes = base64.b64decode(encoded)
        nparr = np.frombuffer(img_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    except Exception as e:
        print(f"[FaceAnalysis] Decode error: {e}")
        return {"dominant_emotion": "error", "distress_score": 0, "error": str(e)}

    if img is None:
        return {"dominant_emotion": "error", "distress_score": 0, "error": "Invalid image"}

    # ── Ultra-Fast Face Detection ───────────────────────────────────────────
    # Since we only need binary detection (face or no face), we use OpenCV Haar Cascades.
    # This runs in ~5ms vs DeepFace's ~500ms and doesn't require massive CNN weights.
    try:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        faces = face_cascade.detectMultiScale(
            gray, 
            scaleFactor=1.1, 
            minNeighbors=5, 
            minSize=(30, 30)
        )

        if len(faces) > 0:
            return {
                "dominant_emotion": "face detected",
                "distress_score": 0.0,
                "engine": "opencv_fast",
            }
        else:
            return {
                "dominant_emotion": "no face detected",
                "distress_score": 0.0,
                "engine": "opencv_fast",
            }
    except Exception as e:
        print(f"[FaceAnalysis] Detection error: {e}")
        return {"dominant_emotion": "error", "distress_score": 0, "error": str(e)}
