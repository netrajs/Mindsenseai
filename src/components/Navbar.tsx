import React, { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { LogOut } from "lucide-react";
import { auth } from "../lib/firebase";
import { onAuthStateChanged, signOut, type User } from "firebase/auth";

export const Navbar: React.FC = () => {
    const location = useLocation();
    const navigate = useNavigate();
    const [user, setUser] = useState<User | null>(null);

    useEffect(() => {
        if (!auth) return;
        const unsub = onAuthStateChanged(auth, setUser);
        return unsub;
    }, []);

    const handleLogout = async () => {
        if (!auth) return;
        await signOut(auth);
        navigate("/");
    };

    const links = [
        { to: "/", label: "Home" },
        { to: "/chat", label: "Chat" },
        { to: "/dashboard", label: "Dashboard" },
        { to: "/reduce-stress", label: "Coping Tools" },
        { to: "/shop", label: "Shop ✨" },
    ];

    const isActive = (to: string) => location.pathname === to;

    return (
        <nav style={{
            position: "fixed",
            top: 14,
            left: "50%",
            transform: "translateX(-50%)",
            zIndex: 100,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 8,
            width: "auto",
            maxWidth: 860,
            padding: "6px 8px 6px 14px",
            borderRadius: 50,
            background: "rgba(255,255,255,0.55)",
            backdropFilter: "blur(18px)",
            WebkitBackdropFilter: "blur(18px)",
            border: "1px solid rgba(255,255,255,0.7)",
            boxShadow: "0 4px 20px rgba(0,0,0,0.07)",
        }}>
            {/* Brand */}
            <Link to="/" style={{ display: "flex", alignItems: "center", gap: 8, textDecoration: "none", flexShrink: 0 }}>
                <img src="/src/assets/logo.png" alt="logo" style={{ width: 26, height: 26, objectFit: "contain" }} />
                <span style={{ fontFamily: "var(--font-display)", fontSize: 16, fontWeight: 700, color: "var(--text-primary)", letterSpacing: "-0.3px" }}>
                    MindSense
                </span>
            </Link>

            {/* Divider */}
            <div style={{ width: 1, height: 18, background: "rgba(0,0,0,0.1)", margin: "0 4px", flexShrink: 0 }} />

            {/* Nav links */}
            <div style={{ display: "flex", alignItems: "center", gap: 2 }}>
                {links.map((link) => (
                    <Link key={link.to} to={link.to} style={{
                        textDecoration: "none",
                        padding: "6px 13px",
                        borderRadius: 50,
                        fontSize: 13,
                        fontWeight: isActive(link.to) ? 600 : 400,
                        color: isActive(link.to) ? "white" : "var(--text-secondary)",
                        background: isActive(link.to) ? "linear-gradient(135deg, #e91e8c, #9c27b0)" : "transparent",
                        transition: "all 0.2s ease",
                        whiteSpace: "nowrap",
                    }}>
                        {link.label}
                    </Link>
                ))}
            </div>

            {/* Divider */}
            <div style={{ width: 1, height: 18, background: "rgba(0,0,0,0.1)", margin: "0 4px", flexShrink: 0 }} />

            {/* Auth */}
            {user ? (
                <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                    <div style={{
                        display: "flex", alignItems: "center", gap: 6,
                        padding: "4px 10px 4px 4px", borderRadius: 50,
                        background: "rgba(233,30,140,0.07)",
                        border: "1px solid rgba(233,30,140,0.15)",
                    }}>
                        <div style={{
                            width: 22, height: 22, borderRadius: "50%",
                            background: "linear-gradient(135deg, #e91e8c, #9c27b0)",
                            display: "flex", alignItems: "center", justifyContent: "center",
                            fontSize: 10, fontWeight: 800, color: "white", flexShrink: 0,
                        }}>
                            {(user.displayName || user.email || "U")[0].toUpperCase()}
                        </div>
                        <span style={{ fontSize: 12, fontWeight: 500, color: "var(--text-primary)", maxWidth: 90, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                            {user.displayName || user.email?.split("@")[0] || "User"}
                        </span>
                    </div>
                    <button onClick={handleLogout} style={{
                        display: "flex", alignItems: "center", gap: 4,
                        padding: "6px 12px", borderRadius: 50,
                        border: "1px solid rgba(0,0,0,0.12)",
                        background: "transparent", cursor: "pointer",
                        fontSize: 12, fontWeight: 500, color: "var(--text-secondary)",
                        fontFamily: "var(--font-body)", transition: "all 0.2s ease",
                    }}>
                        <LogOut size={12} /> Log Out
                    </button>
                </div>
            ) : (
                <Link to="/auth" style={{ textDecoration: "none" }}>
                    <button style={{
                        padding: "7px 18px", borderRadius: 50, border: "none",
                        background: "linear-gradient(135deg, #e91e8c, #9c27b0)",
                        color: "white", fontWeight: 600, fontSize: 13, cursor: "pointer",
                        fontFamily: "var(--font-body)",
                    }}>
                        Sign In
                    </button>
                </Link>
            )}
        </nav>
    );
};
