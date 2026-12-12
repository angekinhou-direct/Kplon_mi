/** Petite pluie de confettis aux couleurs du thème actif (ignorée si l'utilisateur réduit les animations). */
export function confetti(count = 150) {
  if (typeof window === "undefined" || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
  const css = getComputedStyle(document.documentElement);
  const colors = ["--primary", "--success", "--warning", "--danger"].map((v) => css.getPropertyValue(v).trim()).filter(Boolean);
  if (!colors.length) colors.push("#6d56f0", "#22c55e", "#f59e0b");

  const canvas = document.createElement("canvas");
  canvas.className = "confetti";
  canvas.setAttribute("aria-hidden", "true");
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const W = (canvas.width = window.innerWidth * dpr);
  const H = (canvas.height = window.innerHeight * dpr);
  document.body.appendChild(canvas);
  const ctx = canvas.getContext("2d");
  if (!ctx) return canvas.remove();

  const parts = Array.from({ length: count }, (_, i) => {
    const left = i % 2 === 0; // deux « canons » en bas à gauche et à droite
    const angle = (left ? -60 : -120) * (Math.PI / 180) + (Math.random() - 0.5) * 0.9;
    const speed = (9 + Math.random() * 11) * dpr;
    return {
      x: (left ? 0.08 : 0.92) * W, y: H * 0.95,
      vx: Math.cos(angle) * speed, vy: Math.sin(angle) * speed,
      s: (6 + Math.random() * 7) * dpr, r: Math.random() * Math.PI, vr: (Math.random() - 0.5) * 0.4,
      c: colors[Math.floor(Math.random() * colors.length)], round: Math.random() < 0.3,
    };
  });

  const start = performance.now();
  const DURATION = 3200;
  const frame = (now: number) => {
    const t = now - start;
    ctx.clearRect(0, 0, W, H);
    ctx.globalAlpha = t > DURATION - 700 ? Math.max(0, (DURATION - t) / 700) : 1;
    for (const p of parts) {
      p.vy += 0.38 * dpr; p.vx *= 0.992; p.x += p.vx; p.y += p.vy; p.r += p.vr;
      ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.r); ctx.fillStyle = p.c;
      if (p.round) { ctx.beginPath(); ctx.arc(0, 0, p.s / 2, 0, Math.PI * 2); ctx.fill(); } else ctx.fillRect(-p.s / 2, -p.s / 4, p.s, p.s / 2);
      ctx.restore();
    }
    if (t < DURATION) requestAnimationFrame(frame); else canvas.remove();
  };
  requestAnimationFrame(frame);
}
