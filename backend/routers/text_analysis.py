from fastapi import APIRouter, HTTPException, Request  # type: ignore
from pydantic import BaseModel  # type: ignore
import re

import importlib.util
HAS_TRANSFORMERS = importlib.util.find_spec("transformers") is not None
emotion_analyzer = None
_transformer_failed = False

if HAS_TRANSFORMERS:
    try:
        print("[TextAnalysis] Eagerly loading HuggingFace emotion model to prevent cold starts...")
        from transformers import pipeline  # type: ignore
        emotion_analyzer = pipeline(
            "text-classification",
            model="j-hartmann/emotion-english-distilroberta-base",
            top_k=None,
        )
        print("[TextAnalysis] Model loaded successfully, will stay active in memory.")
    except Exception as e:
        print(f"[TextAnalysis] Eager load failed: {e}")
        _transformer_failed = True

router = APIRouter()

class TextRequest(BaseModel):
    text: str
    recent_keywords: list[str] = []

# ══════════════════════════════════════════════════════════════════════════════
#  KEYWORD DICTIONARIES (Tiered by severity)
# ══════════════════════════════════════════════════════════════════════════════

# 🔴 Severe (+25 base weight) — immediate crisis signals
SEVERE_KEYWORDS = [
    "suicidal", "kill myself", "end my life", "want to die",
    "self harm", "self-harm", "cut myself", "suicide",
]

# 🟠 High Risk (+15 base weight)
HIGH_KEYWORDS = [
    "depressed", "hopeless", "worthless", "empty", "numb",
    "no reason to live", "nobody cares", "abuse", "dying",
    "terrified", "hate myself", "devastated", "broken",
    "giving up", "pain", "torment"
]

# 🟡 Medium Risk (+8 base weight)
MEDIUM_KEYWORDS = [
    "sad", "tired of life", "exhausted", "lonely", "anxious",
    "stressed", "overwhelmed", "scared", "crying", "suffering",
    "miserable", "unhappy", "bad thoughts", "grief",
    "heartbroken", "panic", "dread", "worry", "worried"
]

# 🟢 Mild Negative (+4 base weight)
MILD_KEYWORDS = [
    "upset", "low", "not okay", "feeling off", "down",
    "frustrated", "angry", "lost", "tired", "bad",
    "terrible", "awful", "annoyed", "mad", "sadness",
    "bored", "struggling", "hard time", "rough"
]

# 😊 Positive Keywords (reduce risk)
STRONG_POSITIVE = [
    "happy", "hopeful", "grateful", "excited", "joyful",
    "amazing", "fantastic", "wonderful", "great", "excellent",
    "awesome", "thrilled", "blessed", "loved", "proud", "delighted"
]  # -10

MEDIUM_POSITIVE = [
    "better", "improving", "healing", "calmer", "recovering",
    "progress", "relieved", "hope", "safe", "secure"
]          # -6

MILD_POSITIVE = [
    "okay", "fine", "alright", "good", "decent",
    "productive", "nice", "pleasant", "cool", "content", "calm"
]                         # -3

# 🔁 Negation Words (flip meaning within 3-word window)
NEGATIONS = ["not", "never", "no", "don't", "doesn't", "can't", "won't", "isn't", "aren't"]

# 👤 Self-Reference Pronouns
SELF_REFS = ["i", "me", "my", "myself", "i'm", "i've", "i'll", "im"]

# ❌ Third-Person Pronouns (reduce weight dramatically)
THIRD_PERSON = ["he", "she", "they", "friend", "someone", "people", "person", "his", "her", "their"]

# 🚨 Immediate Override Phrases (exact-match → score floors to 85)
CRISIS_PHRASES = [
    "i am suicidal",
    "i want to kill myself",
    "i will end my life",
    "i want to die",
    "i'm going to kill myself",
    "i'm suicidal",
]

# ══════════════════════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def has_self_reference(text: str, keyword_pos: int) -> float:
    """
    Check if self-reference pronouns appear near the keyword.
    Returns a ContextMultiplier:
      - 1.5 if self-reference is found nearby
      - 0.2 if third-person is found nearby
      - 1.0 otherwise (neutral)
    """
    preceding = text[max(0, keyword_pos - 40):keyword_pos].lower()
    words = re.findall(r'\w+[\']?\w*', preceding)
    window = words[-5:] if len(words) >= 5 else words

    has_self = any(w in SELF_REFS for w in window)
    has_third = any(w in THIRD_PERSON for w in window)

    if has_self:
        return 1.5
    elif has_third:
        return 0.2
    return 1.0

def is_negated(text: str, keyword_pos: int) -> bool:
    """
    Check if a negation word appears within 3 words before the keyword.
    """
    preceding = text[max(0, keyword_pos - 30):keyword_pos].lower()
    words = re.findall(r'\w+[\']?\w*', preceding)
    window = words[-3:] if len(words) >= 3 else words
    return any(n in window for n in NEGATIONS)

def check_crisis_override(text: str) -> bool:
    """
    Check for exact crisis phrases that trigger an immediate override.
    """
    text_lower = text.lower().strip()
    for phrase in CRISIS_PHRASES:
        if phrase in text_lower:
            return True
    return False
@router.post("/analyze-text")
async def analyze_text(request: Request, body: TextRequest):
    global emotion_analyzer, _transformer_failed, HAS_TRANSFORMERS

    try:
        text_content = str(body.text)
        text_lower = text_content.lower()

        # ── Step 1: Check for Immediate Crisis Override ───────────────────
        crisis_override = check_crisis_override(text_content)

        # ── Step 2: Tiered Keyword Scoring ────────────────────────────────
        keyword_delta = 0.0
        matched_keywords = []

        keyword_tiers = [
            (SEVERE_KEYWORDS, 25.0),
            (HIGH_KEYWORDS, 15.0),
            (MEDIUM_KEYWORDS, 8.0),
            (MILD_KEYWORDS, 4.0),
        ]

        recent_kws = set(body.recent_keywords)

        for keywords, base_weight in keyword_tiers:
            for k in keywords:
                for match in re.finditer(r'\b' + re.escape(k) + r'\b', text_lower):
                    negated = is_negated(text_lower, match.start())
                    context_mult = has_self_reference(text_lower, match.start())
                    
                    if negated:
                        # Negated negative → treat as positive (multiplier is 0.4 per symmetric rule)
                        neg_val = base_weight * 0.4
                        keyword_delta -= neg_val
                        matched_keywords.append(f"~{k} (negated, -{neg_val:.1f})")
                    else:
                        impact = base_weight * context_mult
                        is_repeated = k in recent_kws
                        if is_repeated:
                            impact *= 0.6  # 0.6x dampening for repetition
                            
                        keyword_delta += impact
                        
                        append_str = f"{k} (×{context_mult}"
                        if is_repeated: append_str += ", damped 0.6x"
                        append_str += f", +{impact:.1f})"
                        matched_keywords.append(append_str)

                        if base_weight == 25.0 and context_mult >= 1.0:
                            crisis_override = True

        # ── Step 3: Positive Keyword Scoring (reduces risk) ───────────────
        positive_delta = 0.0
        positive_tiers = [
            (STRONG_POSITIVE, -10.0),
            (MEDIUM_POSITIVE, -6.0),
            (MILD_POSITIVE, -3.0),
        ]

        for keywords, weight in positive_tiers:
            for k in keywords:
                for match in re.finditer(r'\b' + re.escape(k) + r'\b', text_lower):
                    negated = is_negated(text_lower, match.start())
                    if negated:
                        # Negated positive → treat as negative (+0.4x scaled)
                        pos_impact = abs(weight) * 0.4
                        is_repeated = k in recent_kws
                        if is_repeated:
                            pos_impact *= 0.6
                        positive_delta += pos_impact
                        append_str = f"~{k} (negated pos"
                        if is_repeated: append_str += ", damped"
                        append_str += f", +{pos_impact:.1f})"
                        matched_keywords.append(append_str)
                    else:
                        # Normal positive (reduces risk)
                        pos_impact = weight
                        is_repeated = k in recent_kws
                        if is_repeated:
                            pos_impact *= 0.6
                        positive_delta += pos_impact
                        append_str = f"{k} "
                        if is_repeated: append_str += "(damped) "
                        append_str += f"({pos_impact:.1f})"
                        matched_keywords.append(append_str)
                        
        # Only return the raw keyword strings so the client can feed them back
        pure_keywords = []
        for keywords, _ in keyword_tiers + positive_tiers:
            for k in keywords:
                if re.search(r'\b' + re.escape(k) + r'\b', text_lower):
                    pure_keywords.append(k)

        # ── Step 4: Compute raw delta ─────────────────────────────────────
        raw_delta = keyword_delta + positive_delta

        # ── Step 5: ML Confidence Factor (optional, 0.7 → 1.2) ───────────
        confidence_factor = 1.0
        dominant = "neutral"
        emotions = {"neutral": 1.0}

        if HAS_TRANSFORMERS and not _transformer_failed and emotion_analyzer is not None:
            try:
                results = emotion_analyzer(text_lower[:512])[0]
                emotions = {r["label"]: r["score"] for r in results}
                dominant = max(results, key=lambda x: x["score"])["label"]

                # Distress labels boost confidence
                distress_sum = sum(emotions.get(l, 0) for l in ["sadness", "fear", "anger", "disgust"])
                confidence_factor = 0.7 + (distress_sum * 0.5)
                confidence_factor = max(0.7, min(1.2, confidence_factor))

            except Exception as e:
                print(f"[TextAnalysis] ⚠️ Transformer inference failed: {e}")
                _transformer_failed = True

        # ── Step 5b: ML Baseline Injection (if no keywords match) ─────────
        if raw_delta == 0.0 and HAS_TRANSFORMERS and not _transformer_failed:
            if dominant == "joy":
                raw_delta = -8.0  # Mild positive reduction
                matched_keywords.append(f"[ML Override: joy (-8.0)]")
            elif dominant in ["sadness", "anger", "fear", "disgust"]:
                raw_delta = 8.0   # Mild risk increase 
                matched_keywords.append(f"[ML Override: {dominant} (+8.0)]")

        # ── Step 6: Apply confidence factor to delta ──────────────────────
        adjusted_delta = raw_delta * confidence_factor

        # ── Step 7: Determine dominant emotion from keywords if no ML ─────
        if _transformer_failed or not HAS_TRANSFORMERS:
            if keyword_delta >= 25:
                dominant = "crisis"
            elif keyword_delta >= 15:
                dominant = "distressed"
            elif keyword_delta >= 8:
                dominant = "sad"
            elif keyword_delta > 0:
                dominant = "mild_concern"
            elif positive_delta < 0:
                dominant = "positive"
            else:
                dominant = "neutral"

        print(
            f"[TextAnalysis] delta={adjusted_delta:.1f} "
            f"(kw={keyword_delta:.1f} pos={positive_delta:.1f} conf={confidence_factor:.2f}) "
            f"crisis={crisis_override} | {matched_keywords}"
        )

        return {
            "dominant_emotion": dominant,
            "delta": round(adjusted_delta, 2),
            "keyword_delta": round(keyword_delta, 2),
            "positive_delta": round(positive_delta, 2),
            "confidence_factor": round(confidence_factor, 2),
            "crisis_detected": crisis_override,
            "emotions": emotions,
            "matched_keywords": matched_keywords,
            "pure_keywords": pure_keywords,
            "distress_score": round(adjusted_delta, 2),
            "repetition_boost": 0,
        }

    except Exception as e:
        print(f"Internal Text Error: {e}")
        import traceback
        traceback.print_exc()
        return {
            "dominant_emotion": "neutral",
            "delta": 0,
            "distress_score": 0,
            "repetition_boost": 0,
            "crisis_detected": False,
            "error": str(e),
        }
