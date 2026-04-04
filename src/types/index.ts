export interface Message {
    id: string;
    role: "user" | "assistant" | "system";
    content: string;
    timestamp: Date;
    riskScore?: number;
}

export interface RiskScore {
    score: number;
    level: "low" | "moderate" | "high";
    mode: "A" | "B"; // A = Text, B = Voice
    textScore: number;
    voiceScore: number;
    dominantEmotion: string;
}

export interface TextData {
    emotions: Record<string, number>;
    dominant_emotion: string;
    distress_score: number;
    repetition_boost: number;
    crisis_detected?: boolean;
}

export interface ProsodyData {
    pitch_low: boolean;
    energy_low: boolean;
    tempo_slow: boolean;
    hesitation: boolean;
}

export interface Session {
    id: string;
    userId: string;
    startTime: Date;
    endTime?: Date;
    messageCount: number;
    finalRiskScore?: number;
    messages: Message[];
}

export interface EmotionTimelineEntry {
    time: string;
    score: number;
    emotion: string;
}

export interface CopingResource {
    title: string;
    description: string;
    type: "breathing" | "meditation" | "cbt" | "crisis";
    link?: string;
}

export type ChatMode = "empathy" | "cbt" | "mindfulness";

export interface Coupon {
    id: string;
    discount_percent: number; // 20 | 40 | 60 | 100
    issued_at: number;        // unix timestamp
    expires_at: number;       // unix timestamp (+7 days)
    used: boolean;
}

export interface UserPointsData {
    points_balance: number;
    points_earned_today: number;
    last_active_date: string; // ISO date string (YYYY-MM-DD for local timezone)
    streak_count: number;
    longest_streak: number;
    daily_chat_claimed: boolean;
    coloring_sessions_today: number;
    dino_sessions_today: number;
    coupons: Coupon[];
}
