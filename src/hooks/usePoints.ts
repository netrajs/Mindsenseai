import { useEffect, useState } from "react";
import { doc, onSnapshot, getDoc, setDoc } from "firebase/firestore";
import { db } from "../lib/firebase";
import { type UserPointsData, type Coupon } from "../types";

export type PointSource = "chat" | "coloring" | "dino";

export const POINTS_SHOP_TIERS = [
    { tier: "Bronze", cost: 300, discount: 20 },
    { tier: "Silver", cost: 500, discount: 40 },
    { tier: "Gold", cost: 750, discount: 60 },
    { tier: "Free session", cost: 1200, discount: 100 },
];

export const STREAK_MILESTONES = [3, 7, 14, 30];

export const DEFAULT_POINTS_DATA: UserPointsData = {
    points_balance: 0,
    points_earned_today: 0,
    last_active_date: "",
    streak_count: 0,
    longest_streak: 0,
    daily_chat_claimed: false,
    coloring_sessions_today: 0,
    dino_sessions_today: 0,
    coupons: []
};

// Get YYYY-MM-DD for local timezone
export function getLocalISODate() {
    const tzOffset = (new Date()).getTimezoneOffset() * 60000;
    return new Date(Date.now() - tzOffset).toISOString().split('T')[0];
}

// Initialize daily counters and streak — idempotent, safe to call multiple times
export async function initializeUserPoints(userId: string): Promise<{ streakMilestoneReached: number | null }> {
    if (!db) return { streakMilestoneReached: null };
    const dRef = doc(db, "user_points", userId);
    const snap = await getDoc(dRef);
    let user: UserPointsData = snap.exists() ? (snap.data() as UserPointsData) : { ...DEFAULT_POINTS_DATA };

    const today = getLocalISODate();
    let streakMilestoneReached: number | null = null;

    if (user.last_active_date !== today) {
        user.points_earned_today = 0;
        user.daily_chat_claimed = false;
        user.coloring_sessions_today = 0;
        user.dino_sessions_today = 0;

        if (!user.last_active_date) {
            // Brand new user — first ever day
            user.streak_count = 1;
        } else {
            const lastDate = new Date(user.last_active_date + "T00:00:00");
            const todayDate = new Date(today + "T00:00:00");
            const diffDays = Math.round((todayDate.getTime() - lastDate.getTime()) / (1000 * 60 * 60 * 24));

            if (diffDays === 1) {
                user.streak_count += 1;
                // Check milestone
                if (STREAK_MILESTONES.includes(user.streak_count)) {
                    streakMilestoneReached = user.streak_count;
                }
            } else {
                // Missed at least one full calendar day → reset
                user.streak_count = 1;
            }
        }

        user.last_active_date = today;
        user.longest_streak = Math.max(user.longest_streak, user.streak_count);
        await setDoc(dRef, user);
    }

    return { streakMilestoneReached };
}

export function usePoints(userId: string | undefined | null) {
    const [data, setData] = useState<UserPointsData | null>(null);
    const [streakMilestone, setStreakMilestone] = useState<number | null>(null);

    useEffect(() => {
        if (!userId || !db) return;

        // initialize on mount — check for streak milestone
        initializeUserPoints(userId)
            .then(({ streakMilestoneReached }) => {
                if (streakMilestoneReached) {
                    setStreakMilestone(streakMilestoneReached);
                    // Auto-clear after 5s
                    setTimeout(() => setStreakMilestone(null), 5000);
                }
            })
            .catch(console.error);

        const dRef = doc(db, "user_points", userId);
        const unsub = onSnapshot(dRef, (snap) => {
            if (snap.exists()) {
                setData(snap.data() as UserPointsData);
            } else {
                setData({ ...DEFAULT_POINTS_DATA });
            }
        });
        return unsub;
    }, [userId]);

    return { data, streakMilestone, clearStreakMilestone: () => setStreakMilestone(null) };
}

export async function awardPoints(userId: string, source: PointSource, baseAmount: number): Promise<number> {
    if (!db) return 0;
    const dRef = doc(db, "user_points", userId);

    // Always initialize/reset counters first — idempotent
    await initializeUserPoints(userId);

    const snap = await getDoc(dRef);
    if (!snap.exists()) return 0;

    const user = snap.data() as UserPointsData;
    let finalAmount = baseAmount;

    // Per-source limits (idempotent — calling twice costs nothing)
    if (source === "chat") {
        if (user.daily_chat_claimed) return 0;
        user.daily_chat_claimed = true;
        // Streak bonus awarded alongside chat (spec §2)
        const streakBonus = Math.min(user.streak_count * 5, 25);
        finalAmount += streakBonus;
    } else if (source === "coloring") {
        if (user.coloring_sessions_today >= 2) return 0;
        user.coloring_sessions_today += 1;
    } else if (source === "dino") {
        if (user.dino_sessions_today >= 2) return 0;
        user.dino_sessions_today += 1;
    }

    // Hard daily cap of 120 pts
    const remainingCap = Math.max(0, 120 - user.points_earned_today);
    const actualAward = Math.min(finalAmount, remainingCap);

    if (actualAward > 0) {
        user.points_balance += actualAward;
        user.points_earned_today += actualAward;
    }

    // Always persist claimed flags even if cap is 0
    user.longest_streak = Math.max(user.longest_streak, user.streak_count);
    await setDoc(dRef, user);

    return actualAward;
}

export async function redeemCoupon(userId: string, tierIndex: number): Promise<Coupon> {
    if (!db) throw new Error("Database offline");
    const tier = POINTS_SHOP_TIERS[tierIndex];
    if (!tier) throw new Error("Invalid tier");

    const dRef = doc(db, "user_points", userId);
    const snap = await getDoc(dRef);
    if (!snap.exists()) throw new Error("Points account not found");

    const user = snap.data() as UserPointsData;

    // Negative balance guard (spec §8)
    if (user.points_balance < tier.cost) {
        throw new Error(`Insufficient points — you need ${tier.cost - user.points_balance} more pts`);
    }

    user.points_balance -= tier.cost;

    const now = Date.now();
    const coupon: Coupon = {
        id: "MS-" + Math.random().toString(36).substring(2, 8).toUpperCase(),
        discount_percent: tier.discount,
        issued_at: now,
        expires_at: now + 7 * 24 * 60 * 60 * 1000,
        used: false
    };

    user.coupons = user.coupons || [];
    user.coupons.push(coupon);

    await setDoc(dRef, user);
    return coupon;
}
