import { useState, useRef, useCallback } from "react";

import type { ProsodyData } from "../types";

interface UseSpeechToTextProps {
    onTranscript?: (text: string, prosody?: ProsodyData) => void;
    onError?: (err: any) => void;
}

// Use the browser's built-in SpeechRecognition API — zero backend dependency
const SpeechRecognition =
    (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;

export function useSpeechToText({ onTranscript, onError }: UseSpeechToTextProps = {}) {
    const [isRecording, setIsRecording] = useState(false);
    const [isProcessing, setIsProcessing] = useState(false);
    const recognitionRef = useRef<any>(null);
    const startTimeRef = useRef<number>(0);

    const startRecording = useCallback(() => {
        if (!SpeechRecognition) {
            if (onError) onError(new Error("SpeechRecognition API not supported in this browser."));
            return;
        }

        try {
            const recognition = new SpeechRecognition();
            recognition.lang = "en-US";
            recognition.interimResults = false;
            recognition.maxAlternatives = 1;
            recognition.continuous = false;

            recognition.onresult = (event: any) => {
                const transcript = event.results[0][0].transcript as string;
                setIsProcessing(false);
                setIsRecording(false);

                // Calculate simple prosody client-side
                const durationSec = (Date.now() - startTimeRef.current) / 1000;
                const words = transcript.split(/\s+/).filter(w => w.length > 0);
                const wpm = durationSec > 0 ? (words.length / durationSec) * 60 : 0;
                const tempo_slow = durationSec > 3 && wpm < 110;

                const hesitations = transcript.toLowerCase().match(/\b(um|uh|ah|hmm)\b/g);
                const hesitation = hesitations ? hesitations.length >= 2 : false;

                const prosody: ProsodyData = {
                    pitch_low: false, // Cannot reliably calculate pitch from SpeechRecognition API
                    energy_low: false, // Cannot calculate energy cleanly here
                    tempo_slow,
                    hesitation
                };

                if (onTranscript) onTranscript(transcript.trim(), prosody);
            };

            recognition.onerror = (event: any) => {
                setIsProcessing(false);
                setIsRecording(false);
                if (onError) onError(event.error);
            };

            recognition.onend = () => {
                setIsRecording(false);
            };

            recognition.start();
            startTimeRef.current = Date.now();
            recognitionRef.current = recognition;
            setIsRecording(true);
        } catch (err) {
            if (onError) onError(err);
        }
    }, [onTranscript, onError]);

    const stopRecording = useCallback(() => {
        if (recognitionRef.current) {
            recognitionRef.current.stop();
            setIsRecording(false);
            setIsProcessing(true); // brief processing state while final result comes
        }
    }, []);

    const toggleRecording = useCallback(() => {
        isRecording ? stopRecording() : startRecording();
    }, [isRecording, startRecording, stopRecording]);

    return { isRecording, isProcessing, startRecording, stopRecording, toggleRecording };
}
