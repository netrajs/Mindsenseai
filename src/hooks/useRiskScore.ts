"use client";

import { useState, useCallback, useRef } from "react";
import type { RiskScore, ProsodyData } from "../types";

// ─── Helpers ──────────────────────────────────────────────
function calculateLevel(score: number): "low" | "moderate" | "high" {
    if (score <= 40) return "low";
    if (score <= 70) return "moderate";
    return "high";
}

/** Clamp a value between 0 and 100. */
function clamp(v: number): number {
    return Math.max(0, Math.min(100, v));
}

// ─── Constants ────────────────────────────────────────────
const CRISIS_FLOOR = 85;           // Immediate override for extreme cases

// ─── Hook ─────────────────────────────────────────────────
export function useRiskScore() {
    const [riskScore, setRiskScore] = useState<RiskScore>({
        score: 50,      // Start at 50 — neutral baseline
        level: "moderate",
        mode: "A",
        textScore: 50,
        voiceScore: 50,
        dominantEmotion: "neutral",
    });

    const [micActive, setMicActive] = useState(false);
    const micRef = useRef(false);

    // ── Dampening: Track keywords from the last 3 inputs ─
    const [recentInputKeywords, setRecentInputKeywords] = useState<string[][]>([]);

    // ── Mic toggle (triggers Mode B) ──────────────────────
    const setMicActiveWrapped = useCallback((val: boolean) => {
        micRef.current = val;
        setMicActive(val);
        if (!val) {
            setRiskScore((prev) => {
                const score = Math.round(clamp(prev.textScore));
                return { ...prev, voiceScore: 0, score, level: calculateLevel(score), mode: "A" as const };
            });
        }
    }, []);

    // ══════════════════════════════════════════════════════
    //  MODE A: Text score update — INCREMENTAL ACCUMULATION
    // ══════════════════════════════════════════════════════
    const updateTextScore = useCallback(
        (backendDelta: number, pureKeywords: string[], dominantEmotion: string, crisisDetected?: boolean) => {
            // Update the rolling window of the last 3 inputs' keywords
            setRecentInputKeywords(prev => {
                const updated = [...prev, pureKeywords];
                if (updated.length > 3) return updated.slice(updated.length - 3);
                return updated;
            });

            setRiskScore((prev) => {
                // Safeguard against backend signature mismatch or hot-reload NaN bleeding
                let delta = backendDelta;
                if (typeof delta !== "number" || isNaN(delta)) {
                    console.warn("[useRiskScore] Backend delta is missing or NaN. Ensure Python server is restarted.");
                    delta = 0;
                }

                // Prevent a single overly-positive text from crashing the score straight to 0
                if (delta < -15) {
                    delta = -15;
                }

                // Determine new absolute text score by adding the precise delta from the backend
                let newTextScore = clamp(prev.textScore + delta);
                let score = Math.round(newTextScore);

                // ── Crisis Override: floor to ≥85 (not 100, keeps system stable)
                if (crisisDetected) {
                    score = Math.max(score, CRISIS_FLOOR);
                    newTextScore = score;
                }

                // If currently in voice mode, text still updates in background
                return {
                    ...prev,
                    score: prev.mode === "A" ? score : prev.score,
                    level: calculateLevel(prev.mode === "A" ? score : prev.score),
                    textScore: newTextScore,
                    dominantEmotion: prev.mode === "A" ? dominantEmotion : prev.dominantEmotion,
                };
            });
        },
        []
    );

    // ══════════════════════════════════════════════════════
    //  MODE B: Voice score update (unchanged — still fusion-based)
    // ══════════════════════════════════════════════════════
    const updateVoiceScore = useCallback(
        (transcriptDelta: number, prosody: ProsodyData, dominantEmotion: string, crisisDetected?: boolean) => {
            setRiskScore((prev) => {
                let delta = transcriptDelta;
                if (typeof delta !== "number" || isNaN(delta)) {
                    delta = 0;
                }
                if (delta < -15) delta = -15;

                // For voice mode, we're currently fusing the latest transcript absolute score with prosody.
                // Wait, if the backend returns a delta now, transcriptScore here is actually a DELTA.
                // Let's accumulate it on the current textScore base!
                const newBase = clamp(prev.textScore + delta);

                // 1. Prosody Score Calculation
                let prosodyScore = 0;
                if (prosody.pitch_low) prosodyScore += 20;
                if (prosody.tempo_slow) prosodyScore += 20;
                if (prosody.hesitation) prosodyScore += 20;
                if (prosody.energy_low) prosodyScore += 15;

                prosodyScore += (newBase / 100) * 25;
                const clampedProsody = clamp(prosodyScore);

                // 2. Fused Score (Transcript Base 0.6, Prosody 0.4)
                let fusedScore = (newBase * 0.6) + (clampedProsody * 0.4);

                // 3. Mismatch Bonus
                if (clampedProsody > 60 && newBase < 40) {
                    fusedScore = clamp(fusedScore + 15);
                }

                // 4. Crisis Override at 85
                if (crisisDetected) {
                    fusedScore = Math.max(fusedScore, CRISIS_FLOOR);
                }

                const score = Math.round(clamp(fusedScore));

                return {
                    ...prev,
                    score,
                    level: calculateLevel(score),
                    mode: "B" as const,
                    textScore: newBase, // update the hidden text base too
                    voiceScore: fusedScore,
                    dominantEmotion,
                };
            });
        },
        []
    );

    return {
        riskScore,
        micActive,
        setMicActive: setMicActiveWrapped,
        updateTextScore,
        updateVoiceScore,
        flatRecentKeywords: recentInputKeywords.flat(),
    };
}
