"""
emotion_fusion.py  — Multi-modal emotion fusion router

POST /api/fuse-emotion
  Body: {
    text_sentiment?: "positive" | "negative" | "neutral" | "crisis"
    text_distress_score?: float
    voice_prosody?:  { tempo_slow: bool, hesitation: bool, energy_low: bool, tremor: bool }
  }

Returns: {
    fused_score:   float (0-100 distress)
    signals:       dict
    reason:        str
}
"""

from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, Dict

router = APIRouter()

class VoiceProsody(BaseModel):
    tempo_slow: bool = False
    hesitation: bool = False
    energy_low: bool = False
    tremor: bool = False

class FuseEmotionRequest(BaseModel):
    text_sentiment: Optional[str] = None
    text_distress_score: Optional[float] = 0.0
    voice_prosody: Optional[VoiceProsody] = None

def calculate_prosody_score(prosody: VoiceProsody, text_score: float) -> float:
    # ProsodyScore = (Pace * 20) + (Hesitation * 20) + (Energy * 15) + (EmotionModel/Text * 25)
    # Plus tremor for additional weight
    score = 0.0
    if prosody.tempo_slow: score += 20.0
    if prosody.hesitation: score += 20.0
    if prosody.energy_low: score += 15.0
    if prosody.tremor:     score += 20.0
    
    # EmotionModel mapped from text_score
    score += (text_score / 100.0) * 25.0
    
    return min(score, 100.0)

@router.post("/fuse-emotion")
async def fuse_emotion(body: FuseEmotionRequest):
    signals: Dict[str, object] = {}
    
    # Text Analysis (TranscriptScore)
    text_distress = body.text_distress_score or 0.0
    if body.text_sentiment:
        signals["text"] = {"sentiment": body.text_sentiment, "distress": text_distress}

    # Voice Analysis (ProsodyScore)
    prosody_distress = 0.0
    if body.voice_prosody:
        prosody_distress = calculate_prosody_score(body.voice_prosody, text_distress)
        signals["voice"] = {"prosody": body.voice_prosody.model_dump(), "distress": prosody_distress}
    
    # Fusion (Mode B Logic)
    fused_score = text_distress
    reason = "text_only"
    
    if body.voice_prosody:
        # RiskScore = (TranscriptScore * 0.6) + (ProsodyScore * 0.4) + MismatchBonus
        base_score = (text_distress * 0.6) + (prosody_distress * 0.4)
        
        mismatch_bonus = 0.0
        if prosody_distress > 60 and text_distress < 40:
            mismatch_bonus = 15.0
            
        fused_score = base_score + mismatch_bonus
        reason = f"Mode B: (Text {text_distress:.1f} * 0.6) + (Prosody {prosody_distress:.1f} * 0.4) + MismatchBonus {mismatch_bonus}"
        
        # Critical override
        if body.text_sentiment == "crisis":
            fused_score = max(fused_score, 75.0)

    fused_score = round(max(0.0, min(100.0, fused_score)), 2)

    return {
        "fused_score": fused_score,
        "signals": signals,
        "reason": reason,
    }
