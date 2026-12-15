export function confetti(count = 70) {
  const colors = ["#00450d", "#1b5e20", "#006e2f", "#6bff8f", "#acf4a4", "#333a4f"];
  const c = document.createElement("canvas");
  c.className = "confetti";
  document.body.appendChild(c);
  const ctx = c.getContext("2d");
  if (!ctx) { c.remove(); return; }
  c.width = innerWidth;
  c.height = innerHeight;
  const parts = Array.from({ length: count }, () => ({
    x: Math.random() * c.width,
    y: -20 - Math.random() * 140,
    vx: (Math.random() - 0.5) * 4,
    vy: 3 + Math.random() * 4,
    w: 7 + Math.random() * 6,
    h: 5 + Math.random() * 5,
    r: Math.random() * 6,
    vr: (Math.random() - 0.5) * 0.25,
    col: colors[Math.floor(Math.random() * colors.length)],
  }));
  let t = 0;
  const step = () => {
    t++;
    ctx.clearRect(0, 0, c.width, c.height);
    for (const p of parts) {
      p.x += p.vx;
      p.y += p.vy;
      p.vy += 0.08;
      p.r += p.vr;
      ctx.save();
      ctx.translate(p.x, p.y);
      ctx.rotate(p.r);
      ctx.fillStyle = p.col;
      ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h);
      ctx.restore();
    }
    if (t < 150) requestAnimationFrame(step);
    else c.remove();
  };
  requestAnimationFrame(step);
}
