export function showToast(message: string) {
    const el = document.createElement("div");
    el.innerText = message;
    el.style.position = "fixed";
    el.style.bottom = "24px";
    el.style.right = "24px";
    el.style.background = "#2d7a6b";
    el.style.color = "white";
    el.style.padding = "12px 24px";
    el.style.borderRadius = "12px";
    el.style.boxShadow = "0 8px 24px rgba(45, 122, 107, 0.3)";
    el.style.fontWeight = "600";
    el.style.fontSize = "14px";
    el.style.fontFamily = "var(--font-body), sans-serif";
    el.style.zIndex = "9999";
    el.style.opacity = "0";
    el.style.transform = "translateY(20px)";
    el.style.transition = "all 0.3s cubic-bezier(0.4, 0, 0.2, 1)";

    document.body.appendChild(el);

    // trigger animation
    setTimeout(() => {
        el.style.opacity = "1";
        el.style.transform = "translateY(0)";
    }, 10);

    setTimeout(() => {
        el.style.opacity = "0";
        el.style.transform = "translateY(20px)";
        setTimeout(() => el.remove(), 300);
    }, 3000);
}
