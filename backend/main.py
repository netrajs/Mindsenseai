from dotenv import load_dotenv  # type: ignore
load_dotenv()

from fastapi import FastAPI  # type: ignore
from fastapi.middleware.cors import CORSMiddleware  # type: ignore
from routers import face_analysis, text_analysis, chat, voucher, insights, voice, emotion_fusion  # type: ignore
import os

app = FastAPI(title="MindSense AI Backend", version="1.0.0")

# Always include the production frontend URL.
# Additional origins can be added via ALLOWED_ORIGINS env var (comma-separated).
BASE_ORIGINS = [
    "https://mind-sense.vercel.app",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://mindsense:5173",
    "http://mindsense",
    "http://mindsense.local:5173",
    "http://mindsense.local"
]

extra_origins_raw = os.getenv("ALLOWED_ORIGINS", "")
extra_origins = [o.strip() for o in extra_origins_raw.split(",") if o.strip()]

allowed_origins = list(dict.fromkeys(BASE_ORIGINS + extra_origins))  # deduplicate, preserve order

print(f"[MindSense] CORS allowed origins: {allowed_origins}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(face_analysis.router, prefix="/api")
app.include_router(text_analysis.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(voucher.router, prefix="/api")
app.include_router(insights.router, prefix="/api")
app.include_router(voice.router, prefix="/api")
app.include_router(emotion_fusion.router, prefix="/api")


@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "mindsense-backend", "allowed_origins": allowed_origins}
