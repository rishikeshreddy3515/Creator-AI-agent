import React, { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, Plus, X } from "lucide-react";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { SoftBarChart } from "../components/ui";
import { apiClient, formatCompactNumber } from "../lib/api";

export function PerformancePage() {
  const [searchParams] = useSearchParams();
  const queryClient = useQueryClient();

  const perfQuery = useQuery({
    queryKey: ["performance", "summary"],
    queryFn: () => apiClient.getPerformanceSummary(),
  });

  const [chartMode, setChartMode] = useState<"views" | "posts">("views");
  const [logModalOpen, setLogModalOpen] = useState(Boolean(searchParams.get("draft")));
  const [selectedDraftId, setSelectedDraftId] = useState<string>(searchParams.get("draft") || "");
  const [postedUrl, setPostedUrl] = useState("");
  const [views, setViews] = useState("45000");
  const [likes, setLikes] = useState("3200");
  const [comments, setComments] = useState("180");
  const [shares, setShares] = useState("520");
  const [watchTime, setWatchTime] = useState("64.5");

  const drafts = perfQuery.data?.recent_drafts || [];

  useEffect(() => {
    if (!selectedDraftId && drafts.length > 0) {
      setSelectedDraftId(String(drafts[0].id));
    }
  }, [drafts, selectedDraftId]);

  const logMutation = useMutation({
    mutationFn: () =>
      apiClient.logDraftFeedback(Number(selectedDraftId), {
        posted_url: postedUrl,
        views: Number(views) || 0,
        likes: Number(likes) || 0,
        comments: Number(comments) || 0,
        shares: Number(shares) || 0,
        watch_time_pct: Number(watchTime) || 0,
      }),
    onSuccess: () => {
      setPostedUrl("");
      setLogModalOpen(false);
      void queryClient.invalidateQueries({ queryKey: ["performance"] });
      void queryClient.invalidateQueries({ queryKey: ["topics"] });
    },
  });

  const chartSeries = useMemo(() => {
    const raw = perfQuery.data?.trend_series || [];
    if (raw.length === 0) {
      return [
        { label: "W1", primary: 32 },
        { label: "W2", primary: 48 },
        { label: "W3", primary: 42 },
        { label: "W4", primary: 65 },
        { label: "Now", primary: 82 },
      ];
    }
    return raw.map((r) => ({
      label: r.date.slice(5),
      primary: chartMode === "views" ? r.views : Math.round(r.watch_time_pct),
    }));
  }, [perfQuery.data, chartMode]);

  if (perfQuery.isLoading) return <LoadingState label="Loading performance..." />;
  if (perfQuery.isError || !perfQuery.data) {
    return (
      <ErrorState
        message={perfQuery.error instanceof Error ? perfQuery.error.message : "Failed to load performance"}
        onRetry={() => perfQuery.refetch()}
      />
    );
  }

  const data = perfQuery.data;

  return (
    <div className="stack" style={{ gap: 24 }}>
      <header className="between" style={{ alignItems: "flex-end" }}>
        <div className="stack" style={{ gap: 4 }}>
          <div className="eyebrow">Feedback loop · tunes next Jev picks</div>
          <h1>What worked after posting.</h1>
        </div>
        <button type="button" className="btn a" onClick={() => setLogModalOpen(true)}>
          <Plus size={14} /> Log posted result
        </button>
      </header>

      <div className="grid-4">
        <div className="glass-card" style={{ padding: "22px 24px" }}>
          <div className="micro">Posted videos</div>
          <div className="num" style={{ marginTop: 6 }}>{data.total_posted}</div>
        </div>
        <div className="glass-card" style={{ padding: "22px 24px" }}>
          <div className="micro">Average views</div>
          <div className="num" style={{ marginTop: 6 }}>
            {data.avg_views > 0 ? formatCompactNumber(Math.round(data.avg_views)) : "—"}
          </div>
        </div>
        <div className="glass-card" style={{ padding: "22px 24px" }}>
          <div className="micro">Average watch time</div>
          <div className="num" style={{ marginTop: 6 }}>
            {data.avg_watch_time_pct > 0 ? `${data.avg_watch_time_pct.toFixed(1)}%` : "—"}
          </div>
        </div>
        <div className="glass-card" style={{ padding: "22px 24px" }}>
          <div className="micro">Best format</div>
          <div className="num" style={{ marginTop: 6 }}>{data.best_format || "—"}</div>
        </div>
      </div>

      <div className="layout" style={{ marginTop: 0 }}>
        <section className="glass-card stack" style={{ gap: 18 }}>
          <div className="between">
            <h2 style={{ margin: 0 }}>Reach trend</h2>
            <div className="chips">
              <button
                type="button"
                className="chip"
                aria-pressed={chartMode === "views"}
                onClick={() => setChartMode("views")}
              >
                Views
              </button>
              <button
                type="button"
                className="chip"
                aria-pressed={chartMode === "posts"}
                onClick={() => setChartMode("posts")}
              >
                Watch %
              </button>
            </div>
          </div>

          {data.feedback_logs.length === 0 ? (
            <EmptyState
              title="No posted results logged yet"
              description="Accept a topic on Today, then log your posted URL and views so the next batch adapts."
              action={
                <button type="button" className="btn a" onClick={() => setLogModalOpen(true)}>
                  Log first result
                </button>
              }
            />
          ) : (
            <>
              <SoftBarChart
                data={chartSeries}
                primaryLabel={chartMode === "views" ? "Observed views" : "Watch time %"}
                height={160}
              />

              <div className="cols" style={{ paddingTop: 12, borderTop: "1px solid var(--line)" }}>
                <table className="t">
                  <thead>
                    <tr>
                      <th>Post</th>
                      <th>Format</th>
                      <th>Views</th>
                      <th>Likes</th>
                      <th>Watch time</th>
                      <th>Link</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.feedback_logs.map((fb) => (
                      <tr key={fb.id}>
                        <td>
                          <Link to={`/topics/${fb.draft_id}`} style={{ fontWeight: 500 }}>
                            {fb.topic_title}
                          </Link>
                        </td>
                        <td className="mute">{fb.topic_format}</td>
                        <td className="num" style={{ fontSize: 20 }}>
                          {formatCompactNumber(fb.views)}
                        </td>
                        <td className="mute">{formatCompactNumber(fb.likes)}</td>
                        <td className="mute">{fb.watch_time_pct}%</td>
                        <td>
                          <a href={fb.posted_url} target="_blank" rel="noreferrer" className="link row">
                            Video <ExternalLink size={12} />
                          </a>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </section>

        <aside className="side">
          <section className="stack" style={{ gap: 12 }}>
            <h2 style={{ margin: 0 }}>Format breakdown</h2>
            {data.format_breakdown.length === 0 ? (
              <p className="mute" style={{ margin: 0 }}>Log posted results to see format performance.</p>
            ) : (
              data.format_breakdown.map((f) => (
                <div key={f.format} className="between" style={{ padding: "8px 0", borderTop: "1px solid var(--line)" }}>
                  <span>{f.format}</span>
                  <span className="num" style={{ fontSize: 20 }}>
                    {formatCompactNumber(Math.round(f.avg_views))}
                  </span>
                </div>
              ))
            )}
          </section>

          <section className="stack" style={{ gap: 12 }}>
            <h2 style={{ margin: 0 }}>Learned Jev multipliers</h2>
            {!Object.keys(data.feedback_weights?.formats || {}).length ? (
              <div>
                <div className="num" style={{ fontSize: 56, lineHeight: 1 }}>1.00x</div>
                <div className="micro" style={{ marginTop: 6 }}>Neutral baseline</div>
              </div>
            ) : (
              <div className="row" style={{ gap: 8 }}>
                {Object.entries(data.feedback_weights?.formats || {}).map(([fmt, mult]) => (
                  <span key={fmt} className="status-pill active">
                    {fmt}: {Number(mult).toFixed(2)}x
                  </span>
                ))}
                {Object.entries(data.feedback_weights?.platforms || {}).map(([plat, mult]) => (
                  <span key={plat} className="status-pill blue">
                    {plat}: {Number(mult).toFixed(2)}x
                  </span>
                ))}
              </div>
            )}
          </section>
        </aside>
      </div>

      {logModalOpen && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <form
            className="modal-card stack"
            onSubmit={(e) => {
              e.preventDefault();
              if (selectedDraftId) logMutation.mutate();
            }}
          >
            <div className="between">
              <h3 className="serif">Log posted video result</h3>
              <button type="button" className="ghost" style={{ minHeight: 34 }} onClick={() => setLogModalOpen(false)}>
                <X size={15} />
              </button>
            </div>

            {drafts.length === 0 ? (
              <EmptyState
                title="No drafts available to log"
                description="Accept or save a topic on Today first, then log its posted URL and metrics."
                action={
                  <Link to="/topics" className="btn a">
                    Go to Today
                  </Link>
                }
              />
            ) : (
              <>
                <div className="field">
                  <label htmlFor="p-draft">Topic draft</label>
                  <select
                    id="p-draft"
                    className="bento-select"
                    value={selectedDraftId}
                    onChange={(e) => setSelectedDraftId(e.target.value)}
                  >
                    {drafts.map((d) => (
                      <option key={d.id} value={d.id}>
                        [{d.status}] {d.title} ({d.format})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="field">
                  <label htmlFor="p-url">Posted URL</label>
                  <input
                    id="p-url"
                    className="bento-input"
                    placeholder="https://youtube.com/watch?v=..."
                    value={postedUrl}
                    onChange={(e) => setPostedUrl(e.target.value)}
                    required
                  />
                </div>

                <div className="grid-3">
                  <div className="field">
                    <label htmlFor="p-views">Views</label>
                    <input id="p-views" type="number" className="bento-input" value={views} onChange={(e) => setViews(e.target.value)} required />
                  </div>
                  <div className="field">
                    <label htmlFor="p-likes">Likes</label>
                    <input id="p-likes" type="number" className="bento-input" value={likes} onChange={(e) => setLikes(e.target.value)} required />
                  </div>
                  <div className="field">
                    <label htmlFor="p-comments">Comments</label>
                    <input id="p-comments" type="number" className="bento-input" value={comments} onChange={(e) => setComments(e.target.value)} required />
                  </div>
                </div>

                <div className="grid-2">
                  <div className="field">
                    <label htmlFor="p-shares">Shares</label>
                    <input id="p-shares" type="number" className="bento-input" value={shares} onChange={(e) => setShares(e.target.value)} required />
                  </div>
                  <div className="field">
                    <label htmlFor="p-watch">Watch time %</label>
                    <input id="p-watch" type="number" step="0.1" max="100" className="bento-input" value={watchTime} onChange={(e) => setWatchTime(e.target.value)} required />
                  </div>
                </div>

                {logMutation.isError && (
                  <ErrorState
                    message={logMutation.error instanceof Error ? logMutation.error.message : "Failed to save result"}
                  />
                )}

                <div className="between">
                  <button type="button" className="btn" onClick={() => setLogModalOpen(false)}>
                    Cancel
                  </button>
                  <button type="submit" className="btn a" disabled={logMutation.isPending}>
                    {logMutation.isPending ? "Saving..." : "Save & update agent"}
                  </button>
                </div>
              </>
            )}
          </form>
        </div>
      )}
    </div>
  );
}
