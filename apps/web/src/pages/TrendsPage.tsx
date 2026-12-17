import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, RefreshCw, X } from "lucide-react";
import type { TrendItem } from "@shared/index";
import { DotMatrixGauge } from "../components/ui/DotMatrixGauge";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { apiClient, formatCompactNumber } from "../lib/api";

export function TrendsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [platform, setPlatform] = useState("");
  const [region, setRegion] = useState("");
  const [niche, setNiche] = useState("");
  const [days, setDays] = useState(6);
  const [selected, setSelected] = useState<TrendItem | null>(null);
  const [customFormat, setCustomFormat] = useState("Short");
  const [customNote, setCustomNote] = useState("");

  const trendsQuery = useQuery({
    queryKey: ["trends", platform, region, niche, days],
    queryFn: () =>
      apiClient.listTrends({
        platform: platform || undefined,
        region: region || undefined,
        niche: niche || undefined,
        days,
      }),
  });

  const sourcesQuery = useQuery({
    queryKey: ["trends", "sources"],
    queryFn: () => apiClient.listPlatformSources(),
  });

  const runResearchMutation = useMutation({
    mutationFn: () => apiClient.runPipeline(),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["trends"] });
      void queryClient.invalidateQueries({ queryKey: ["topics"] });
    },
  });

  const createIdeaMutation = useMutation({
    mutationFn: (trendId: number) =>
      apiClient.createIdeaFromTrend(trendId, {
        format: customFormat,
        custom_note: customNote || undefined,
      }),
    onSuccess: (createdTopic) => {
      void queryClient.invalidateQueries({ queryKey: ["topics"] });
      setSelected(null);
      navigate(`/topics/${createdTopic.id}`);
    },
  });

  const items = trendsQuery.data || [];
  const sources = sourcesQuery.data || [];

  return (
    <div className="stack" style={{ gap: 24 }}>
      <header className="between" style={{ alignItems: "flex-end" }}>
        <div className="stack" style={{ gap: 4 }}>
          <div className="eyebrow">Official collectors · strict 6-day freshness window</div>
          <h1>What went viral in the last {days} days.</h1>
        </div>
        <div className="actions">
          <Link to="/landscape" className="ghost">
            Creator landscape
          </Link>
          <button
            type="button"
            className="btn a"
            onClick={() => runResearchMutation.mutate()}
            disabled={runResearchMutation.isPending}
          >
            <RefreshCw size={14} className={runResearchMutation.isPending ? "spin" : ""} />
            {runResearchMutation.isPending ? "Scanning..." : "Run collectors"}
          </button>
        </div>
      </header>

      <div className="grid-3">
        {sources.map((src) => {
          const ratio = src.quota_used_today / Math.max(1, src.quota_daily_limit);
          const label = src.platform === "x" ? "X" : src.platform === "tiktok" ? "TikTok" : "YouTube";
          return (
            <div
              key={src.platform}
              className="glass-card"
              style={{ padding: "20px 24px", display: "flex", alignItems: "center", gap: 18 }}
            >
              <DotMatrixGauge
                ratio={Math.max(0.06, ratio)}
                label={`${label} quota ${src.quota_used_today} / ${src.quota_daily_limit}`}
              />
              <div>
                <div style={{ fontSize: "16px", fontWeight: 500 }}>{label}</div>
                <div className="num" style={{ fontSize: 24, marginTop: 2 }}>
                  {src.quota_used_today.toLocaleString()} / {src.quota_daily_limit.toLocaleString()}
                </div>
                <div className="micro">{src.enabled ? "quota used" : "disabled"}</div>
              </div>
            </div>
          );
        })}
      </div>

      <section className="glass-card stack" style={{ gap: 18 }}>
        <div className="between">
          <div className="chips">
            {["", "youtube", "tiktok", "x"].map((p) => (
              <button
                key={p || "all"}
                type="button"
                className="chip"
                aria-pressed={platform === p}
                onClick={() => setPlatform(p)}
                style={{ textTransform: p === "x" ? "uppercase" : "capitalize" }}
              >
                {p || "All"}
              </button>
            ))}
          </div>

          <div className="row">
            <select
              aria-label="Region filter"
              className="bento-select"
              style={{ width: "auto" }}
              value={region}
              onChange={(e) => setRegion(e.target.value)}
            >
              <option value="">All regions</option>
              <option value="US">US</option>
              <option value="IN">IN</option>
              <option value="GB">GB</option>
              <option value="CA">CA</option>
            </select>
            <select
              aria-label="Days filter"
              className="bento-select"
              style={{ width: "auto" }}
              value={days}
              onChange={(e) => setDays(Number(e.target.value))}
            >
              <option value={1}>Last 24h</option>
              <option value={3}>Last 3 days</option>
              <option value={6}>Last 6 days (max)</option>
            </select>
            <input
              aria-label="Niche filter"
              className="bento-input"
              style={{ width: 170 }}
              placeholder="Filter niche..."
              value={niche}
              onChange={(e) => setNiche(e.target.value)}
            />
          </div>
        </div>

        {trendsQuery.isLoading ? (
          <LoadingState label="Loading viral items..." />
        ) : trendsQuery.isError ? (
          <ErrorState
            message={trendsQuery.error instanceof Error ? trendsQuery.error.message : "Failed to load trends"}
            onRetry={() => trendsQuery.refetch()}
          />
        ) : items.length === 0 ? (
          <EmptyState
            title="No viral items match those filters"
            description="Widen your days filter (up to 6 days) or clear region/niche filters."
            action={
              <button
                type="button"
                className="btn"
                onClick={() => {
                  setPlatform("");
                  setRegion("");
                  setNiche("");
                  setDays(6);
                }}
              >
                Reset filters
              </button>
            }
          />
        ) : (
          <div className="cols">
            <table className="t" style={{ minWidth: 920 }}>
              <thead>
                <tr>
                  <th style={{ width: "9%" }}>Platform</th>
                  <th style={{ width: "33%" }}>Title and niche</th>
                  <th style={{ width: "17%" }}>Creator</th>
                  <th style={{ width: "9%" }}>Views</th>
                  <th style={{ width: "11%" }}>Velocity</th>
                  <th style={{ width: "7%" }}>Age</th>
                  <th style={{ width: "14%" }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id}>
                    <td className="mute" style={{ textTransform: "capitalize" }}>
                      {item.platform === "x" ? "X" : item.platform === "tiktok" ? "TikTok" : "YouTube"}
                    </td>
                    <td>
                      <div style={{ fontSize: "15px", fontWeight: 500 }}>{item.title}</div>
                      <div className="micro">
                        {item.niche} · {item.region}
                      </div>
                    </td>
                    <td className="mute">{item.creator_handle}</td>
                    <td className="num" style={{ fontSize: 22 }}>
                      {formatCompactNumber(item.views)}
                    </td>
                    <td style={{ color: "var(--lime)", fontWeight: 500 }}>
                      {Math.round(item.velocity).toLocaleString()}/hr
                    </td>
                    <td className="mute">{item.age_days.toFixed(1)}d</td>
                    <td>
                      <button
                        type="button"
                        className="ghost"
                        style={{ minHeight: 38, padding: "0 14px", fontSize: "13px" }}
                        onClick={() => setSelected(item)}
                      >
                        Create idea
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="micro">{items.length} fresh viral items</div>
      </section>

      {selected && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-card stack">
            <div className="between">
              <span className="eyebrow ac">
                {selected.platform} · {selected.age_days.toFixed(1)} days old
              </span>
              <button type="button" className="ghost" style={{ minHeight: 34 }} onClick={() => setSelected(null)}>
                <X size={15} />
              </button>
            </div>

            <h3 className="serif">{selected.title}</h3>
            <div className="row mute" style={{ fontSize: "13px" }}>
              <span>{selected.creator_handle}</span>
              <span>·</span>
              <span>{formatCompactNumber(selected.views)} views</span>
              <span>·</span>
              <a href={selected.url} target="_blank" rel="noreferrer" className="link row">
                Source <ExternalLink size={12} />
              </a>
            </div>

            <div className="grid-2">
              <div className="field">
                <label htmlFor="spin-fmt">Output format</label>
                <select
                  id="spin-fmt"
                  className="bento-select"
                  value={customFormat}
                  onChange={(e) => setCustomFormat(e.target.value)}
                >
                  <option value="Short">Short</option>
                  <option value="Long-form">Long-form</option>
                  <option value="Reel">Reel</option>
                  <option value="Thread">Thread</option>
                  <option value="Carousel">Carousel</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor="spin-note">Custom angle (optional)</label>
                <input
                  id="spin-note"
                  className="bento-input"
                  value={customNote}
                  onChange={(e) => setCustomNote(e.target.value)}
                  placeholder="e.g. Compare with INR sponsor rates"
                />
              </div>
            </div>

            {createIdeaMutation.isError && (
              <ErrorState
                message={
                  createIdeaMutation.error instanceof Error
                    ? createIdeaMutation.error.message
                    : "Failed to create idea"
                }
              />
            )}

            <div className="between">
              <button type="button" className="btn" onClick={() => setSelected(null)}>
                Cancel
              </button>
              <button
                type="button"
                className="btn a"
                disabled={createIdeaMutation.isPending}
                onClick={() => createIdeaMutation.mutate(selected.id)}
              >
                {createIdeaMutation.isPending ? "Scoring with Jev..." : "Create & score idea"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
