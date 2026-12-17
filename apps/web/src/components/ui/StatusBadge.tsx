import React from "react";

export type StatusTone = "active" | "peach" | "blue" | "neutral";

const TONE_MAP: Record<string, StatusTone> = {
  active: "active",
  accepted: "active",
  paid: "active",
  posted: "active",
  running: "active",
  live: "active",
  enforced: "active",
  ready: "active",
  "ready to sync": "active",
  ok: "active",

  pending: "peach",
  "not configured": "peach",
  "not-configured": "peach",
  "pending approval": "peach",
  review: "peach",
  overdue: "peach",
  invoiced: "peach",
  rejected: "peach",
  negotiating: "peach",

  limited: "blue",
  configure: "blue",
  saved: "blue",
  "persona aligned": "blue",

  neutral: "neutral",
  paused: "neutral",
  cancelled: "neutral",
  draft: "neutral",
  suggested: "neutral",
  now: "neutral",
};

export function StatusBadge({
  label,
  tone,
}: {
  label: string;
  tone?: StatusTone;
}) {
  const resolvedTone = tone || TONE_MAP[label.trim().toLowerCase()] || "neutral";
  return <span className={`status-pill ${resolvedTone}`}>{label}</span>;
}
