import React from "react";

export type PastelTone = "mint" | "peach" | "sky" | "lavender" | "white";

export function PastelKpiCard({
  label,
  value,
  sublabel,
  subtext,
}: {
  label: string;
  value: string | number;
  sublabel?: string;
  subtext?: string;
  tone?: PastelTone;
  sparkline?: number[];
  bars?: number[];
  showSparkline?: boolean;
}) {
  const caption = subtext ?? sublabel;
  return (
    <div className="bento-card" style={{ padding: "20px 22px" }}>
      <div className="eyebrow">{label}</div>
      <div className="num" style={{ marginTop: 8 }}>
        {value}
      </div>
      {caption && (
        <div className="mute" style={{ fontSize: "12.5px", marginTop: 4 }}>
          {caption}
        </div>
      )}
    </div>
  );
}
