import React from "react";

export interface SoftBarPoint {
  label: string;
  primary: number;
  secondary?: number;
}

export function SoftBarChart({
  data,
  primaryLabel,
  secondaryLabel,
  height = 148,
}: {
  data: SoftBarPoint[];
  primaryLabel?: string;
  secondaryLabel?: string;
  height?: number;
}) {
  const maxVal = Math.max(1, ...data.flatMap((d) => [d.primary, d.secondary ?? 0]));

  return (
    <div>
      <div className="rev" style={{ height }} role="img" aria-label={primaryLabel || "Bar chart"}>
        {data.map((pt, idx) => {
          const pct = Math.max(8, Math.round((pt.primary / maxVal) * 100));
          const isBest = pct === 100;
          const isLow = pct < 35;
          const bg = isBest ? "var(--ac)" : isLow ? "var(--bad)" : "var(--lime)";
          return (
            <div
              key={`${pt.label}-${idx}`}
              className="rev-col"
              title={`${pt.label}: ${pt.primary.toLocaleString()}${
                pt.secondary !== undefined ? ` / ${pt.secondary.toLocaleString()}` : ""
              }`}
            >
              <div
                className="rev-bar"
                style={{
                  height: `${pct}%`,
                  background: bg,
                  opacity: isBest ? 1 : 0.88,
                }}
              />
            </div>
          );
        })}
      </div>

      <div className="between mute" style={{ fontSize: "11.5px", marginTop: 8 }}>
        <span>{data[0]?.label || ""}</span>
        {(primaryLabel || secondaryLabel) && (
          <span>
            {primaryLabel}
            {secondaryLabel ? ` · ${secondaryLabel}` : ""}
          </span>
        )}
        <span>{data[data.length - 1]?.label || ""}</span>
      </div>
    </div>
  );
}
