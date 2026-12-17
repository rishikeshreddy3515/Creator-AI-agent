import React from "react";
import { RefreshCw } from "lucide-react";
import { DotMatrixGauge } from "./ui/DotMatrixGauge";
import { StatusBadge as EditorialBadge } from "./ui/StatusBadge";

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        textAlign: "center",
        gap: 14,
        padding: "40px 20px",
        border: "1px dashed var(--line)",
        borderRadius: 16,
      }}
    >
      <DotMatrixGauge ratio={0} label="No data yet" />
      <h3 className="serif" style={{ fontSize: "21px", margin: 0 }}>
        {title}
      </h3>
      <p className="mute" style={{ maxWidth: 420, margin: 0 }}>
        {description}
      </p>
      {action}
    </div>
  );
}

export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="glass-card between" style={{ borderColor: "var(--bad)", padding: "18px 22px" }}>
      <div>
        <div className="eyebrow" style={{ color: "var(--bad)" }}>
          Request failed
        </div>
        <div style={{ marginTop: 4 }}>{message}</div>
      </div>
      {onRetry && (
        <button type="button" className="ghost" onClick={onRetry}>
          <RefreshCw size={13} /> Retry
        </button>
      )}
    </div>
  );
}

export function LoadingState({ label = "Loading..." }: { label?: string }) {
  return (
    <div className="glass-card" style={{ padding: 32, textAlign: "center" }}>
      <div className="mute">{label}</div>
    </div>
  );
}

export function PlatformBadge({ platform }: { platform: string }) {
  const p = platform.toLowerCase();
  const label = p === "youtube" ? "YouTube" : p === "tiktok" ? "TikTok" : p === "x" ? "X" : platform;
  return <EditorialBadge label={label} tone="neutral" />;
}

export function StatusBadge({ status }: { status: string }) {
  return <EditorialBadge label={status} />;
}
