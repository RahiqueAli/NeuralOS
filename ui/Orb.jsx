import React, { useEffect, useRef } from "react";

// A rippled, rotating surface drawn in layers of tiny ink-like particles.
export function Orb({ busy }) {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current,
      ctx = canvas.getContext("2d");
    const { sin, cos, PI } = Math;
    let seed = 17567;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const ink = [
      "#fc5526",
      "#fa6830",
      "#ff8951",
      "#ffab78",
      "#c84422",
      "#9c342a",
      "#6a3238",
      "#41293c",
    ];
    const particles = [];
    for (let i = 0; i < 252; i++) {
      const u = (i / 252) * 2 * PI;
      for (let j = 0; j < 133; j++) {
        const v = ((j + rnd() * 0.3) / 133) * 2 * PI;
        particles.push({
          u: u + 0.006 * rnd(),
          v,
          cv: cos(v),
          sv: sin(v),
          a: rnd(),
          s: rnd(),
        });
      }
    }
    let frame,
      prev = -100;
    const draw = (time) => {
      if (time - prev < 65) {
        frame = requestAnimationFrame(draw);
        return;
      }
      prev = time;
      const t = busy ? time * 0.0013 : 0;
      ctx.clearRect(0, 0, 600, 540);
      ctx.save();
      ctx.translate(300, 270);
      ctx.rotate(-0.61);
      const buckets = ink.map(() => new Path2D());
      for (const { u, cv, sv, a, s } of particles) {
        const wave = sin(3 * u + t + 0.75 * sv);
        const r = 149 + 10 * wave + (76 + 11 * cos(2 * u + t)) * cv;
        const depth = r * sin(u);
        const x = r * cos(u) + 18 * sv,
          y = depth * 0.77 + sv * 80 + 28 * cos(2 * u + t) + 10 * wave;
        const k = Math.max(
          0,
          Math.min(
            7,
            Math.floor(
              2.5 + 2.2 * cos(u + 0.4) + y * 0.012 + sv * 0.9 + 1.6 * (a - 0.5),
            ),
          ),
        );
        const size = (1.25 + s * 1.95) * (1 + depth * 0.0016);
        buckets[k].rect(x, y, size, size);
      }
      ctx.globalAlpha = 0.85;
      buckets.forEach((p, i) => {
        ctx.fillStyle = ink[i];
        ctx.fill(p);
      });
      ctx.restore();
      if (busy && !matchMedia("(prefers-reduced-motion: reduce)").matches)
        frame = requestAnimationFrame(draw);
    };
    draw(0);
    return () => cancelAnimationFrame(frame);
  }, [busy]);
  return (
    <canvas
      className="orb"
      width="600"
      height="540"
      ref={ref}
      aria-hidden="true"
    />
  );
}
