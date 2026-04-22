# 🧠 MindSense AI

> An AI-powered mental wellness platform with real-time chat, voice analysis, and facial expression tracking — built for a hackathon.

---

## ✨ Features

- 🤖 **AI Chat** — Conversational mental health support powered by Groq LLM
- 🎙️ **Voice Chat** — Speech-to-text and text-to-speech for hands-free interaction
- 😐 **Facial Expression Analysis** — Real-time emotion detection via webcam (OpenCV)
- 🔥 **Firebase Auth** — Secure login / signup with Google Firebase Authentication
- ⚡ **FastAPI Backend** — High-performance Python API with rate limiting
- 🌐 **React Frontend** — Modern UI built with React 19 + Vite + TypeScript

---

## 🛠️ Tech Stack & Versions

### Frontend

| Resource | Version |
|---|---|
| React | `^19.2.4` |
| React DOM | `^19.2.4` |
| React Router DOM | `^7.13.2` |
| TypeScript | `~5.9.3` |
| Vite | `^8.0.1` |
| @vitejs/plugin-react | `^6.0.1` |
| Firebase | `^12.11.0` |
| Framer Motion | `^12.38.0` |
| Lucide React | `^1.7.0` |
| Styled Components | `^6.3.12` |
| Three.js | `^0.183.2` |
| @react-three/fiber | `^9.5.0` |
| @react-three/drei | `^10.7.7` |
| @react-three/postprocessing | `^3.0.4` |
| @splinetool/react-spline | `^4.1.0` |
| canvas-confetti | `^1.9.4` |
| bcryptjs | `^3.0.3` |
| clsx | `^2.1.1` |
| ESLint | `^9.39.4` |

### Backend (Python / FastAPI)

| Resource | Version |
|---|---|
| Python | `3.11+` |
| FastAPI | latest |
| Uvicorn | latest |
| Groq SDK | latest |
| OpenCV (headless) | latest |
| Pillow | latest |
| NumPy | `<2` |
| python-multipart | latest |
| python-dotenv | latest |
| slowapi | latest |
| pydub | latest |
| soundfile | latest |

### Services & APIs

| Service | Purpose |
|---|---|
| **Groq API** | LLM inference (LLaMA 3) |
| **Firebase Auth** | User authentication |
| **Firebase Realtime DB** | Data persistence |
| **Firebase Storage** | File storage |

---

## ⚙️ Environment Variables

Create a `.env` file at the project root (already included in repo):

```env
# Firebase
VITE_FIREBASE_API_KEY=...
VITE_FIREBASE_AUTH_DOMAIN=...
VITE_FIREBASE_DATABASE_URL=...
VITE_FIREBASE_PROJECT_ID=...
VITE_FIREBASE_STORAGE_BUCKET=...
VITE_FIREBASE_MESSAGING_SENDER_ID=...
VITE_FIREBASE_APP_ID=...
VITE_FIREBASE_MEASUREMENT_ID=...
VITE_FIREBASE_VAPID_KEY=...

# Backend API (FastAPI)
VITE_API_BASE_URL=http://localhost:8000

# Groq LLM
GROQ_API_KEY=...
```

---

## 🚀 Getting Started

### 1. Clone the repo

```bash
git clone https://github.com/tripathidhruv/mindsenseh.git
cd mindsenseh
```

### 2. Frontend setup

```bash
npm install
npm run dev
```

Frontend runs at `http://localhost:5173`

### 3. Backend setup

```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Backend runs at `http://localhost:8000`

---

## 📁 Project Structure

```
MindSense/
├── src/                  # React frontend source
│   ├── components/       # UI components
│   ├── hooks/            # Custom hooks (useChat, useVoice, etc.)
│   ├── pages/            # Route pages
│   └── lib/              # Firebase & utility config
├── backend/
│   ├── main.py           # FastAPI app entry point
│   ├── routers/          # API route handlers
│   │   ├── voice.py
│   │   ├── text_analysis.py
│   │   └── face_analysis.py
│   ├── models/           # Pydantic models
│   ├── limiter.py        # Rate limiter config
│   └── requirements.txt
├── public/               # Static assets
├── .env                  # Environment variables
├── package.json
├── vite.config.ts
└── tsconfig.json
```

---

## 📜 License

MIT — feel free to fork and build upon it.
