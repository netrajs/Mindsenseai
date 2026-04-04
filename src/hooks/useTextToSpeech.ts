import { useState, useRef, useCallback } from "react";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || `http://${window.location.hostname}:8000`;

/**
 * useTextToSpeech hook — Uses the Coqui TTS backend for natural, warm speech.
 * Falls back to browser speechSynthesis if the backend is unavailable.
 */
export function useTextToSpeech() {
    const [isSpeaking, setIsSpeaking] = useState(false);
    const [isLoading, setIsLoading] = useState(false);
    const audioRef = useRef<HTMLAudioElement | null>(null);

    const speak = useCallback(
        async (
            text: string,
            { speed = 1.0, emotion = "neutral", onEnd }: { speed?: number; emotion?: string; onEnd?: () => void } = {}
        ) => {
            if (!text) return;

            // Stop any current speech
            if (audioRef.current) {
                audioRef.current.pause();
                audioRef.current = null;
            }
            window.speechSynthesis?.cancel();

            setIsLoading(true);

            try {
                // ── Try Coqui Backend First ──────────────────────────────
                const res = await fetch(`${API_BASE_URL}/api/tts`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ text, speed, emotion }),
                });

                if (res.ok) {
                    const blob = await res.blob();
                    const url = URL.createObjectURL(blob);
                    const audio = new Audio(url);
                    audioRef.current = audio;

                    audio.onplay = () => {
                        setIsLoading(false);
                        setIsSpeaking(true);
                    };

                    audio.onended = () => {
                        setIsSpeaking(false);
                        URL.revokeObjectURL(url);
                        audioRef.current = null;
                        if (onEnd) onEnd();
                    };

                    audio.onerror = () => {
                        setIsSpeaking(false);
                        setIsLoading(false);
                        URL.revokeObjectURL(url);
                        audioRef.current = null;
                    };

                    await audio.play();
                    return;
                }

                // If backend returned an error, fall through to browser fallback
                console.warn("[TTS] Backend returned non-OK, falling back to browser speech");
            } catch (err) {
                console.warn("[TTS] Backend unreachable, falling back to browser speech:", err);
            }

            // ── Fallback: Browser speechSynthesis ────────────────────────
            if (window.speechSynthesis) {
                const utterance = new SpeechSynthesisUtterance(text);
                utterance.rate = speed;
                utterance.pitch = 1.0;

                // Try to pick a warm female voice
                const voices = window.speechSynthesis.getVoices();
                const preferred = voices.find(v =>
                    v.name.toLowerCase().includes("samantha") ||
                    v.name.toLowerCase().includes("karen") ||
                    v.name.toLowerCase().includes("moira") ||
                    v.name.toLowerCase().includes("google us english")
                );
                if (preferred) utterance.voice = preferred;

                utterance.onstart = () => {
                    setIsLoading(false);
                    setIsSpeaking(true);
                };
                utterance.onend = () => {
                    setIsSpeaking(false);
                    if (onEnd) onEnd();
                };
                utterance.onerror = () => {
                    setIsSpeaking(false);
                    setIsLoading(false);
                };

                window.speechSynthesis.speak(utterance);
            } else {
                setIsLoading(false);
            }
        },
        []
    );

    const stop = useCallback(() => {
        if (audioRef.current) {
            audioRef.current.pause();
            audioRef.current = null;
        }
        window.speechSynthesis?.cancel();
        setIsSpeaking(false);
        setIsLoading(false);
    }, []);

    return { speak, stop, isSpeaking, isLoading };
}
