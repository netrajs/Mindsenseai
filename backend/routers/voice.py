from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel
from groq import Groq
import os
import tempfile
import io

router = APIRouter()

# Initialize Groq client
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

class TTSRequest(BaseModel):
    text: str
    speed: float = 1.0
    emotion: str = "neutral" 

@router.post("/stt")
async def speech_to_text(audio: UploadFile = File(...)):
    if audio.content_type not in {
        "audio/webm", "audio/wav", "audio/mpeg",
        "audio/ogg", "audio/mp4", "audio/x-m4a", "application/octet-stream"
    }:
        raise HTTPException(400, "Unsupported audio format")

    try:
        contents = await audio.read()

        # Write to a temp file — Groq needs a file path/object
        with tempfile.NamedTemporaryFile(suffix=".webm", delete=False) as tmp:
            tmp.write(contents)
            tmp_path = tmp.name

        try:
            # ─── Transcription using Groq (Whisper-v3) ───
            with open(tmp_path, "rb") as audio_file:
                transcription = client.audio.transcriptions.create(
                    file=(tmp_path, audio_file.read()),
                    model="whisper-large-v3",
                    response_format="verbose_json",
                )
            
            transcript = transcription.text
            
            # Load audio using pydub for Energy analysis
            from pydub import AudioSegment
            audio_segment = AudioSegment.from_file(tmp_path)
            
            # ─── Prosody Analysis ───
            word_count = len(transcript.split())
            duration_sec = len(audio_segment) / 1000.0
            wpm = (word_count / duration_sec) * 60 if duration_sec > 0 else 0
            tempo_slow = (wpm > 0) and (wpm < 110)
            
            hesitation_words = ["um", "uh", "ah", "hmm"]
            words_lower = [w.strip('.,?!').lower() for w in transcript.split()]
            hesitation_count = sum(1 for w in words_lower if w in hesitation_words)
            hesitation = hesitation_count >= 2
            
            energy_low = audio_segment.dBFS < -30
            
            prosody = {
                "pitch_low": False,
                "energy_low": energy_low,
                "tempo_slow": tempo_slow,
                "hesitation": hesitation,
            }

            return JSONResponse({
                "transcript": transcript,
                "language": transcription.language if hasattr(transcription, 'language') else "en",
                "voice_prosody": prosody
            })
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    except Exception as e:
        print(f"[VoiceRouter] STT Error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(500, str(e))


@router.post("/tts")
async def text_to_speech(body: TTSRequest):
    # Local TTS disabled to reduce deployment size/dependencies
    # Frontend should handle TTS via Web Speech API
    raise HTTPException(501, "Local TTS is disabled in this version. Use browser-native SpeechSynthesis.")

