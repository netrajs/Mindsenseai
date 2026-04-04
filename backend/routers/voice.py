from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel
import os
import tempfile
import io

router = APIRouter()

# Globals for lazy loading
whisper_model = None
tts_engine = None
torch_device = "cpu"

class TTSRequest(BaseModel):
    text: str
    speed: float = 1.0
    emotion: str = "neutral"  # sad, happy, angry, fear, neutral

@router.post("/stt")
async def speech_to_text(audio: UploadFile = File(...)):
    global whisper_model, torch_device
    
    if audio.content_type not in {
        "audio/webm", "audio/wav", "audio/mpeg",
        "audio/ogg", "audio/mp4", "audio/x-m4a", "application/octet-stream"
    }:
        raise HTTPException(400, "Unsupported audio format")

    if whisper_model is None:
        import whisper
        import torch
        print("[VoiceRouter] Lazy loading Whisper model...")
        torch_device = "cuda" if torch.cuda.is_available() else "cpu"
        WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")
        whisper_model = whisper.load_model(WHISPER_MODEL, device=torch_device)
        print("[VoiceRouter] Whisper ready ✓")

    try:
        contents = await audio.read()

        # Write to a temp file — Whisper needs a file path
        with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp:
            tmp.write(contents)
            tmp_path = tmp.name

            # Load audio using pydub for Energy analysis
            from pydub import AudioSegment
            audio_segment = AudioSegment.from_file(tmp_path)
            
            result = whisper_model.transcribe(
                tmp_path,
                language=None,           # auto-detect
                task="transcribe",
                fp16=(torch_device == "cuda"),
                verbose=False,
            )
            
            transcript = result["text"].strip()
            segments = result.get("segments", [])
            
            # ─── Prosody Analysis ───
            # 1. Pace (Words per minute)
            word_count = len(transcript.split())
            duration_sec = len(audio_segment) / 1000.0
            wpm = (word_count / duration_sec) * 60 if duration_sec > 0 else 0
            tempo_slow = (wpm > 0) and (wpm < 110)
            
            # 2. Hesitation (Filler words)
            hesitation_words = ["um", "uh", "ah", "hmm"]
            words_lower = [w.strip('.,?!').lower() for w in transcript.split()]
            hesitation_count = sum(1 for w in words_lower if w in hesitation_words)
            hesitation = hesitation_count >= 2
            
            # 3. Energy (Volume/Intensity)
            # dBFS typically ranges from -60 (silent) to 0 (loud)
            energy_low = audio_segment.dBFS < -30
            
            # Send prosody exactly as expected by the frontend hook
            prosody = {
                "pitch_low": False, # Pitch is omitted for lightweight processing
                "energy_low": energy_low,
                "tempo_slow": tempo_slow,
                "hesitation": hesitation,
            }

            return JSONResponse({
                "transcript": transcript,
                "language":   result.get("language", "unknown"),
                "segments":   segments,
                "voice_prosody": prosody
            })
    except Exception as e:
        print(f"[VoiceRouter] STT Error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(500, str(e))
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


@router.post("/tts")
async def text_to_speech(body: TTSRequest):
    global tts_engine, torch_device
    
    text = body.text.strip()
    speed = body.speed
    emotion = body.emotion

    if not text:
        raise HTTPException(400, "text is required")
    if len(text) > 2000:
        raise HTTPException(400, "text too long (max 2000 chars)")

    # ── Step 1: Text Preprocessing ────────────────────────────────────────────
    # Insert natural pauses and breathing room into "too perfect" AI text
    text = preprocess_tts_text(text)

    # ── Step 2: Emotion-Aware Speed Adjustment ────────────────────────────────
    if speed == 1.0:  # Only override if caller didn't set a custom speed
        if emotion == "sad":
            speed = 0.85       # Slower, more contemplative
        elif emotion == "fear":
            speed = 0.80       # Slow, careful
        elif emotion == "angry":
            speed = 1.1        # Slightly faster, more urgent
        elif emotion == "happy":
            speed = 1.05       # Slightly brighter/faster
        else:
            speed = 0.92       # Slightly below 1.0 for warmth

    # ── Step 3: Load TTS Engine (lazy) ────────────────────────────────────────
    if tts_engine is None:
        from TTS.api import TTS as CoquiTTS
        import torch
        print("[VoiceRouter] Lazy loading Coqui TTS model...")
        torch_device = "cuda" if torch.cuda.is_available() else "cpu"
        # Use VITS ljspeech — better prosody than jenny
        COQUI_MODEL = os.getenv("COQUI_MODEL", "tts_models/en/ljspeech/vits")
        tts_engine = CoquiTTS(COQUI_MODEL).to(torch_device)
        print("[VoiceRouter] Coqui TTS ready ✓")

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        out_path = tmp.name

    try:
        # ── Step 4: Generate Speech ───────────────────────────────────────────
        tts_engine.tts_to_file(text=text, file_path=out_path, speed=speed)
        
        # ── Step 5: Post-Processing with pydub ───────────────────────────────
        audio_bytes = postprocess_tts_audio(out_path, emotion)
            
        return StreamingResponse(
            io.BytesIO(audio_bytes),
            media_type="audio/wav",
            headers={"Content-Disposition": 'inline; filename="speech.wav"'},
        )
    except Exception as e:
        print(f"[VoiceRouter] TTS Error: {e}")
        raise HTTPException(500, str(e))
    finally:
        if os.path.exists(out_path):
            os.unlink(out_path)


# ── Text Preprocessing Utilities ──────────────────────────────────────────────

import re

def preprocess_tts_text(text: str) -> str:
    """
    Transform AI-generated text into speech-friendly text with natural pauses.
    This alone makes a HUGE difference in naturalness.
    """
    # 1. Break very long sentences at conjunctions (and, but, so, because)
    text = re.sub(r'\b(and|but|so|because|however|although|moreover)\b', r', \1', text, flags=re.IGNORECASE)
    
    # 2. Add pauses after colons and semicolons
    text = text.replace(":", ":... ")
    text = text.replace(";", ";... ")
    
    # 3. Add natural pause after sentence-ending periods (not abbreviations)
    text = re.sub(r'\.(\s+[A-Z])', r'.\1', text)
    
    # 4. Replace em-dashes with pauses
    text = text.replace("—", "... ")
    text = text.replace("–", "... ")
    
    # 5. Add breathing room before question marks
    text = re.sub(r'(\w)\?', r'\1 ?', text)
    
    # 6. Clean up excessive whitespace and duplicate commas
    text = re.sub(r',\s*,', ',', text)
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'\.\.\.\s*\.\.\.', '...', text)
    
    return text.strip()


# ── Audio Post-Processing ─────────────────────────────────────────────────────

def postprocess_tts_audio(wav_path: str, emotion: str = "neutral") -> bytes:
    """
    Apply subtle audio effects to make Coqui output sound warmer and less synthetic:
      - Normalize volume
      - Add subtle warmth (slight low-pass)
      - Add tiny room reverb (overlay with delay)
      - Export as WAV bytes
    """
    from pydub import AudioSegment
    from pydub.effects import normalize
    
    audio = AudioSegment.from_file(wav_path, format="wav")
    
    # 1. Normalize volume
    audio = normalize(audio)
    
    # 2. Add subtle warmth — reduce harshness by applying a gentle low-pass effect
    #    (pydub doesn't have a native low-pass, so we use a simple gain reduction
    #    on high frequencies by overlaying a slightly quieter copy)
    warm = audio.low_pass_filter(4000)
    audio = audio.overlay(warm - 6)  # Blend warm layer at -6 dB
    
    # 3. Add very subtle room reverb (delay + quiet overlay)
    silence = AudioSegment.silent(duration=40)  # 40ms delay
    reverb_tail = silence + (audio - 18)  # Very quiet echo at -18 dB
    # Make reverb same length as original
    if len(reverb_tail) > len(audio):
        reverb_tail = reverb_tail[:len(audio)]
    else:
        reverb_tail = reverb_tail + AudioSegment.silent(duration=len(audio) - len(reverb_tail))
    audio = audio.overlay(reverb_tail)
    
    # 4. Emotion-based volume adjustment
    if emotion == "sad":
        audio = audio - 2  # Slightly quieter for sad
    elif emotion == "angry":
        audio = audio + 1  # Slightly louder for angry
    
    # 5. Final normalize to prevent clipping
    audio = normalize(audio)
    
    # Export to bytes
    buf = io.BytesIO()
    audio.export(buf, format="wav")
    return buf.getvalue()

