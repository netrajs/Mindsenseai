#!/usr/bin/env python3
"""
DeepFace Calibration Script for MindSense
==========================================

This script profiles the user's face against DeepFace to understand the model's
biases for this specific face (skin tone, facial structure, lighting).

It produces a calibration JSON file that face_analysis.py loads at startup to
apply user-specific corrections, dramatically improving accuracy for Indian faces.

Usage:
    cd backend/
    python calibration/calibrate.py

Expects labeled images in calibration/user_faces/:
    happy_1.jpg, happy_2.jpg    → ground truth: happy
    sad_1.jpg                   → ground truth: sad
    neutral_1.jpg               → ground truth: neutral
    angry_1.jpg                 → ground truth: angry
    fear_1.jpg                  → ground truth: fear
    (any emotion prefix works, e.g. surprise_1.jpg)
"""

import os
import sys
import json
import glob
import numpy as np
import cv2

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

CALIBRATION_DIR = os.path.dirname(os.path.abspath(__file__))
USER_FACES_DIR = os.path.join(CALIBRATION_DIR, "user_faces")
OUTPUT_FILE = os.path.join(CALIBRATION_DIR, "user_calibration.json")

EMOTIONS = ["angry", "disgust", "fear", "happy", "sad", "surprise", "neutral"]


def get_ground_truth(filename: str) -> str:
    """Extract ground truth emotion from filename prefix."""
    base = os.path.basename(filename).lower()
    for emotion in EMOTIONS:
        if base.startswith(emotion):
            return emotion
    return "unknown"


def analyze_image(img_path: str) -> dict:
    """Run DeepFace on a single image and return raw emotion scores."""
    from deepface import DeepFace

    img = cv2.imread(img_path)
    if img is None:
        print(f"  ⚠️ Could not read: {img_path}")
        return {}

    # Apply same preprocessing as the live system
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    l_eq = clahe.apply(l_ch)
    lab_eq = cv2.merge([l_eq, a_ch, b_ch])
    enhanced = cv2.cvtColor(lab_eq, cv2.COLOR_LAB2BGR)
    blur = cv2.GaussianBlur(enhanced, (0, 0), 3)
    img = cv2.addWeighted(enhanced, 1.4, blur, -0.4, 0)

    try:
        results = DeepFace.analyze(
            img,
            actions=["emotion"],
            enforce_detection=False,
            detector_backend="mtcnn",
            silent=True,
        )
        result = results[0] if isinstance(results, list) else results
        return result.get("emotion", {})
    except Exception as e:
        print(f"  ⚠️ DeepFace failed on {img_path}: {e}")
        return {}


def compute_calibration():
    """
    For each labeled image, compare DeepFace's prediction vs ground truth.
    Compute correction offsets per emotion.
    """
    images = glob.glob(os.path.join(USER_FACES_DIR, "*.jpg")) + \
             glob.glob(os.path.join(USER_FACES_DIR, "*.jpeg")) + \
             glob.glob(os.path.join(USER_FACES_DIR, "*.png"))

    if not images:
        print("❌ No images found in calibration/user_faces/")
        print("   Add labeled images like happy_1.jpg, sad_1.jpg, neutral_1.jpg")
        return

    print(f"📸 Found {len(images)} calibration images\n")

    # Collect per-emotion error data
    # For each ground truth, what does DeepFace predict?
    predictions = {}  # { ground_truth: [ {emotion_scores}, ... ] }

    for img_path in sorted(images):
        ground_truth = get_ground_truth(img_path)
        if ground_truth == "unknown":
            print(f"  ⚠️ Skipping {os.path.basename(img_path)} — no emotion prefix")
            continue

        print(f"  📷 {os.path.basename(img_path)} → ground truth: {ground_truth}")
        scores = analyze_image(img_path)
        if not scores:
            continue

        # Print what DeepFace thinks
        dominant = max(scores, key=lambda k: scores[k])
        correct = "✅" if dominant == ground_truth else "❌"
        print(f"     DeepFace says: {dominant} ({scores[dominant]:.1f}%) {correct}")
        print(f"     Full scores: {json.dumps({k: round(v, 1) for k, v in scores.items()})}")

        if ground_truth not in predictions:
            predictions[ground_truth] = []
        predictions[ground_truth].append(scores)

    if not predictions:
        print("\n❌ No valid predictions collected")
        return

    # Compute correction offsets
    # Strategy: For each ground truth emotion, find the average error
    # and create an offset that boosts the correct emotion
    print("\n" + "=" * 60)
    print("📊 CALIBRATION RESULTS")
    print("=" * 60)

    offsets = {}
    for emotion in EMOTIONS:
        offsets[emotion] = 0.0

    for ground_truth, prediction_list in predictions.items():
        avg_scores = {}
        for emotion in EMOTIONS:
            avg_scores[emotion] = np.mean([p.get(emotion, 0) for p in prediction_list])

        expected_score = avg_scores.get(ground_truth, 0)
        dominant_pred = max(avg_scores, key=lambda k: avg_scores[k])

        print(f"\n  Ground Truth: {ground_truth}")
        print(f"  DeepFace avg: {dominant_pred} ({avg_scores[dominant_pred]:.1f}%)")
        print(f"  {ground_truth} avg score: {expected_score:.1f}%")

        if dominant_pred != ground_truth:
            # Model is wrong — boost the correct emotion, reduce the wrong one
            boost = (avg_scores[dominant_pred] - expected_score) * 0.5
            offsets[ground_truth] += boost
            offsets[dominant_pred] -= boost * 0.3
            print(f"  ⚡ Correction: {ground_truth} +{boost:.1f}, {dominant_pred} -{boost * 0.3:.1f}")
        else:
            print(f"  ✅ Model is correct for {ground_truth}")

    # Also compute the "neutral bias" — how much does the model default to neutral?
    neutral_bias = 0.0
    for prediction_list in predictions.values():
        for p in prediction_list:
            neutral_bias += p.get("neutral", 0)
    neutral_bias /= max(1, sum(len(pl) for pl in predictions.values()))

    print(f"\n  📊 Average neutral bias: {neutral_bias:.1f}%")

    if neutral_bias > 50:
        # Model is over-predicting neutral — reduce neutral, boost others
        reduction = (neutral_bias - 40) * 0.3
        offsets["neutral"] -= reduction
        # Distribute boost to expressive emotions
        for e in ["happy", "sad", "angry", "fear", "surprise"]:
            offsets[e] += reduction / 5
        print(f"  ⚡ Neutral bias correction: neutral -{reduction:.1f}")

    # Save calibration file
    calibration = {
        "version": 1,
        "user_id": "default",
        "num_images": sum(len(pl) for pl in predictions.values()),
        "neutral_bias": round(neutral_bias, 2),
        "emotion_offsets": {k: round(v, 2) for k, v in offsets.items()},
        "adjusted_thresholds": {},
    }

    # Adjust thresholds based on calibration
    base_thresholds = {
        "happy": 25.0, "sad": 10.0, "angry": 12.0,
        "fear": 10.0, "disgust": 8.0, "surprise": 8.0, "neutral": 60.0,
    }
    for emotion, base in base_thresholds.items():
        offset = offsets.get(emotion, 0)
        # Lower threshold if we're boosting this emotion (make it easier to detect)
        adjusted = max(3.0, base - offset * 0.5)
        calibration["adjusted_thresholds"][emotion] = round(adjusted, 1)

    with open(OUTPUT_FILE, "w") as f:
        json.dump(calibration, f, indent=2)

    print(f"\n✅ Calibration saved to: {OUTPUT_FILE}")
    print(f"   Offsets: {calibration['emotion_offsets']}")
    print(f"   Adjusted Thresholds: {calibration['adjusted_thresholds']}")
    print(f"\n🔄 Restart your backend to apply the calibration!")


if __name__ == "__main__":
    compute_calibration()
