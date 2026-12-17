import React from "react";

/**
 * 6x6 Dot-matrix gauge inspired by the Liquid Glass design system.
 * Renders 36 dots (4px spacing) filled in orchid purple (#CF9BF5) proportionally to `ratio` (0..1).
 */
export function DotMatrixGauge({
  ratio,
  label,
  size = 63,
}: {
  ratio: number;
  label: string;
  size?: number;
}) {
  const clamped = Math.max(0, Math.min(1, ratio));
  const filledCount = Math.round(clamped * 36);
  const coords = [4, 15, 26, 37, 48, 59];

  const dots: Array<{ cx: number; cy: number; filled: boolean }> = [];
  let idx = 0;
  for (const cy of coords) {
    for (const cx of coords) {
      dots.push({ cx, cy, filled: idx < filledCount });
      idx += 1;
    }
  }

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 63 63"
      role="img"
      aria-label={label}
      className="dot-gauge"
      style={{ flex: "0 0 auto" }}
    >
      {dots.map((d, i) => (
        <circle
          key={i}
          cx={d.cx}
          cy={d.cy}
          r="3.5"
          className={d.filled ? "filled" : ""}
          fill={d.filled ? "var(--ac)" : "var(--line)"}
        />
      ))}
    </svg>
  );
}
