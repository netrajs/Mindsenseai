import React, { useEffect, useState } from "react";
import { usePoints, POINTS_SHOP_TIERS, redeemCoupon } from "../hooks/usePoints";
import { auth } from "../lib/firebase";
import { onAuthStateChanged, type User } from "firebase/auth";
import { showToast } from "../lib/toast";
import { type Coupon } from "../types";

const TIER_COLORS = [
    { bg: "#4a7c37", accent: "rgba(255,255,255,0.18)" },
    { bg: "#1a5c4f", accent: "rgba(255,255,255,0.18)" },
    { bg: "#3730a3", accent: "rgba(255,255,255,0.18)" },
    { bg: "#7c2d12", accent: "rgba(255,255,255,0.18)" },
];

function formatExpiry(ts: number) {
    return new Date(ts).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

function isCouponExpired(c: Coupon) {
    return Date.now() > c.expires_at;
}

function CouponCard({ c }: { c: Coupon }) {
    const expired = isCouponExpired(c);
    const inactive = c.used || expired;
    return (
        <div style={{
            display: "flex", alignItems: "center", justifyContent: "space-between",
            padding: "16px 20px", borderRadius: 16, flexWrap: "wrap", gap: 12,
            background: inactive ? "#f5f5f5" : "white",
            border: `1.5px solid ${inactive ? "#e0e0e0" : "#b8e4d8"}`,
            opacity: inactive ? 0.6 : 1,
        }}>
            <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
                <div style={{ fontSize: "1.6rem", fontWeight: 900, minWidth: 60, color: inactive ? "#aaa" : "#1a5c4f" }}>
                    {c.discount_percent === 100 ? "FREE" : `${c.discount_percent}%`}
                </div>
                <div>
                    <div style={{ fontWeight: 700, fontSize: 14, color: inactive ? "#999" : "#2d7a6b" }}>
                        Therapy Session Coupon
                    </div>
                    <div style={{ fontSize: 12, color: "#aaa", marginTop: 2 }}>
                        {c.used ? "✓ Used" : expired ? "⚠ Expired" : `Expires ${formatExpiry(c.expires_at)}`}
                    </div>
                </div>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <code style={{
                    fontFamily: "monospace", fontWeight: 700, letterSpacing: 2, fontSize: 13,
                    background: inactive ? "#ebebeb" : "#e8f8f3", padding: "5px 12px", borderRadius: 8,
                    color: inactive ? "#aaa" : "#1a5c4f",
                }}>
                    {c.id}
                </code>
                {!inactive && (
                    <button onClick={() => {
                        navigator.clipboard.writeText(c.id)
                            .then(() => showToast("Code copied!"))
                            .catch(() => showToast(c.id));
                    }} style={{
                        padding: "6px 14px", borderRadius: 20, border: "1.5px solid #b8e4d8",
                        background: "white", color: "#2d7a6b", fontWeight: 700, fontSize: 12, cursor: "pointer",
                    }}>
                        Copy
                    </button>
                )}
            </div>
        </div>
    );
}

export const ShopPage: React.FC = () => {
    const [user, setUser] = useState<User | null>(null);
    const { data: pointsData } = usePoints(user?.uid);
    const [redeeming, setRedeeming] = useState<number | null>(null);
    const [lastCoupon, setLastCoupon] = useState<Coupon | null>(null);

    useEffect(() => {
        if (!auth) return;
        // Set initial user synchronously so we don't flash "sign in"
        setUser(auth.currentUser);
        const unsub = onAuthStateChanged(auth, setUser);
        return unsub;
    }, []);

    const handleRedeem = async (index: number) => {
        if (!user) return showToast("Log in to redeem points!");
        try {
            setRedeeming(index);
            const coupon = await redeemCoupon(user.uid, index);
            setLastCoupon(coupon);
        } catch (err: unknown) {
            const msg = err instanceof Error ? err.message : "Redemption failed.";
            showToast(msg);
        } finally {
            setRedeeming(null);
        }
    };

    const balance = pointsData?.points_balance ?? 0;
    const todayPts = pointsData?.points_earned_today ?? 0;
    const streakCount = pointsData?.streak_count ?? 0;
    const todayPct = Math.min(100, (todayPts / 120) * 100);
    const allCoupons: Coupon[] = pointsData?.coupons ?? [];
    const activeCoupons = allCoupons.filter(c => !c.used && !isCouponExpired(c));
    const pastCoupons = allCoupons.filter(c => c.used || isCouponExpired(c));

    // ── Success screen after redemption ──────────────────────────────────────
    if (lastCoupon) {
        return (
            <div style={{
                minHeight: "100vh", paddingTop: 140,
                background: "linear-gradient(135deg, #f8faf9, #e2f4ef)",
                display: "flex", alignItems: "flex-start", justifyContent: "center",
                fontFamily: "var(--font-body)",
            }}>
                <div style={{ maxWidth: 480, width: "100%", textAlign: "center", padding: "0 20px" }}>
                    <div style={{ fontSize: "4rem", marginBottom: 16 }}>🎉</div>
                    <h2 style={{ fontSize: "2rem", fontWeight: 800, color: "#1a5c4f", marginBottom: 10 }}>
                        {lastCoupon.discount_percent === 100 ? "Free Session Unlocked!" : `${lastCoupon.discount_percent}% Off Coupon!`}
                    </h2>
                    <p style={{ color: "#5a9e8e", marginBottom: 32 }}>
                        Your coupon has been added to your wallet.
                    </p>
                    <div style={{
                        background: "white", borderRadius: 20, padding: 28,
                        border: "2px dashed #7cc8b5", boxShadow: "0 12px 40px rgba(45,122,107,0.1)", marginBottom: 24,
                    }}>
                        <div style={{ fontSize: "2.5rem", fontWeight: 900, color: "#1a5c4f", marginBottom: 6 }}>
                            {lastCoupon.discount_percent === 100 ? "FREE" : `${lastCoupon.discount_percent}% OFF`}
                        </div>
                        <code style={{ display: "block", fontSize: "1.4rem", fontFamily: "monospace", letterSpacing: 4, fontWeight: 800, color: "#2d7a6b", marginBottom: 12 }}>
                            {lastCoupon.id}
                        </code>
                        <div style={{ fontSize: 13, color: "#aaa" }}>Valid until {formatExpiry(lastCoupon.expires_at)}</div>
                    </div>
                    <button onClick={() => {
                        navigator.clipboard.writeText(lastCoupon!.id)
                            .then(() => showToast("Code copied!"))
                            .catch(() => showToast(lastCoupon!.id));
                    }} style={{
                        padding: "14px 32px", borderRadius: 100, border: "none", cursor: "pointer",
                        background: "linear-gradient(135deg, #2d7a6b, #1a5c4f)", color: "white",
                        fontWeight: 700, fontSize: "1rem", marginBottom: 12, width: "100%",
                    }}>
                        Copy Code
                    </button>
                    <button onClick={() => setLastCoupon(null)} style={{
                        padding: "12px 32px", borderRadius: 100, border: "1.5px solid #b8e4d8",
                        background: "white", color: "#2d7a6b", fontWeight: 700, fontSize: "1rem",
                        cursor: "pointer", width: "100%",
                    }}>
                        Back to Shop
                    </button>
                </div>
            </div>
        );
    }

    // ── Main shop ─────────────────────────────────────────────────────────────
    return (
        <div style={{
            minHeight: "100vh", paddingTop: 120, paddingBottom: 80,
            background: "linear-gradient(135deg, #f8faf9, #e2f4ef)",
            fontFamily: "var(--font-body), sans-serif",
        }}>
            <div style={{ maxWidth: 960, margin: "0 auto", padding: "0 20px" }}>

                {/* ── Header with balance, streak, progress ── */}
                <div style={{ textAlign: "center", marginBottom: 50 }}>
                    <h1 style={{ fontSize: "2.5rem", color: "#1a5c4f", fontWeight: 800, marginBottom: 10, fontFamily: "var(--font-display)" }}>
                        Points Shop ✨
                    </h1>
                    <p style={{ fontSize: "1.05rem", color: "#5a9e8e", marginBottom: 28 }}>
                        Redeem your points for therapy session discounts.
                    </p>

                    <div style={{ display: "inline-flex", flexDirection: "column", alignItems: "center", gap: 12, minWidth: 300 }}>
                        {/* Balance + streak row */}
                        <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
                            <div style={{
                                padding: "10px 22px", borderRadius: 100, border: "2px solid #b8e4d8",
                                background: "white", fontWeight: 700, color: "#2d7a6b", fontSize: "1.05rem",
                            }}>
                                ✨ {balance} pts
                            </div>
                            <div style={{
                                padding: "10px 16px", borderRadius: 100, border: `2px solid ${streakCount > 0 ? "rgba(255,152,0,0.35)" : "#e0e0e0"}`,
                                background: streakCount > 0 ? "rgba(255,152,0,0.1)" : "#f5f5f5",
                                fontWeight: 700, color: streakCount > 0 ? "#e65100" : "#bbb", fontSize: "1rem",
                                display: "flex", alignItems: "center", gap: 6,
                            }}>
                                <span style={{ filter: streakCount === 0 ? "grayscale(1)" : "none" }}>🔥</span>
                                {streakCount} day streak
                            </div>
                        </div>

                        {/* Daily progress bar */}
                        <div style={{ display: "flex", alignItems: "center", gap: 10, width: "100%" }}>
                            <span style={{ fontSize: 12, color: "#7cc8b5", fontWeight: 600, whiteSpace: "nowrap" }}>Today</span>
                            <div style={{ flex: 1, height: 7, background: "#d4f0e6", borderRadius: 10, overflow: "hidden" }}>
                                <div style={{
                                    height: "100%", borderRadius: 10,
                                    width: `${todayPct}%`,
                                    background: "linear-gradient(90deg, #2d7a6b, #7cc8b5)",
                                    transition: "width 0.5s ease",
                                }} />
                            </div>
                            <span style={{ fontSize: 12, color: "#2d7a6b", fontWeight: 700, whiteSpace: "nowrap" }}>
                                {todayPts} / 120 pts
                            </span>
                        </div>
                    </div>
                </div>

                {/* ── Tier cards ── */}
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 20, marginBottom: 60 }}>
                    {POINTS_SHOP_TIERS.map((tier, idx) => {
                        const canAfford = balance >= tier.cost;
                        const shortfall = tier.cost - balance;
                        const col = TIER_COLORS[idx];
                        return (
                            <div key={idx} style={{
                                background: col.bg, color: "white", padding: 28, borderRadius: 24,
                                boxShadow: "0 14px 40px rgba(0,0,0,0.12)",
                                display: "flex", flexDirection: "column", alignItems: "center", textAlign: "center",
                                position: "relative", overflow: "hidden",
                            }}>
                                <div style={{
                                    position: "absolute", top: -22, right: -22, width: 90, height: 90,
                                    background: col.accent, borderRadius: "50%",
                                }} />
                                <div style={{ fontSize: "2.8rem", fontWeight: 900, lineHeight: 1, marginBottom: 8, position: "relative" }}>
                                    {tier.discount < 100 ? `${tier.discount}%` : "FREE"}
                                </div>
                                <div style={{ fontWeight: 600, opacity: 0.85, marginBottom: 20, fontSize: 14 }}>
                                    Therapy Session — {tier.tier}
                                </div>
                                <div style={{
                                    background: col.accent, padding: "7px 18px", borderRadius: 100,
                                    fontWeight: 800, fontSize: 14, marginBottom: 22,
                                }}>
                                    💰 {tier.cost} pts
                                </div>
                                <button
                                    onClick={() => handleRedeem(idx)}
                                    disabled={!canAfford || redeeming !== null}
                                    style={{
                                        width: "100%", padding: "12px", borderRadius: 100,
                                        border: "2px solid rgba(255,255,255,0.4)",
                                        background: canAfford ? "rgba(255,255,255,0.22)" : "rgba(255,255,255,0.07)",
                                        color: canAfford ? "white" : "rgba(255,255,255,0.4)",
                                        fontWeight: 800, fontSize: "0.95rem",
                                        cursor: canAfford && !redeeming ? "pointer" : "not-allowed",
                                        marginTop: "auto",
                                    }}
                                >
                                    {redeeming === idx ? "Redeeming…" : canAfford ? "Redeem" : `Need ${shortfall} more pts`}
                                </button>
                            </div>
                        );
                    })}
                </div>

                {/* ── My Coupons ── */}
                <div>
                    <h2 style={{ fontFamily: "var(--font-display)", fontSize: "1.5rem", fontWeight: 800, color: "#1a5c4f", marginBottom: 20 }}>
                        My Coupons 🎟️
                    </h2>
                    {!user ? (
                        <div style={{ textAlign: "center", color: "#aaa", padding: "40px 0" }}>
                            Sign in to see your wallet.
                        </div>
                    ) : allCoupons.length === 0 ? (
                        <div style={{
                            textAlign: "center", padding: "40px 0",
                            background: "white", borderRadius: 20, border: "1.5px dashed #b8e4d8", color: "#aaa",
                        }}>
                            No coupons yet — redeem points above!
                        </div>
                    ) : (
                        <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                            {activeCoupons.length > 0 && (
                                <>
                                    <div style={{ fontWeight: 700, fontSize: 13, color: "#2d7a6b", marginBottom: 4 }}>Active</div>
                                    {activeCoupons.map(c => <CouponCard key={c.id} c={c} />)}
                                </>
                            )}
                            {pastCoupons.length > 0 && (
                                <>
                                    <div style={{ fontWeight: 700, fontSize: 13, color: "#aaa", marginTop: 12, marginBottom: 4 }}>Used / Expired</div>
                                    {pastCoupons.map(c => <CouponCard key={c.id} c={c} />)}
                                </>
                            )}
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
};
