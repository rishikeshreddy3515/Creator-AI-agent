import React, { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Pause, Play, RefreshCw } from "lucide-react";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { DotMatrixGauge } from "../components/ui/DotMatrixGauge";
import { useApp } from "../context/AppContext";
import { apiClient, formatCurrency, formatRelativeTime } from "../lib/api";

export function TopicsPage() {
  const { creator, refreshCreator } = useApp();
  const queryClient = useQueryClient();

  const [platformChip, setPlatformChip] = useState<string>("All");
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [showEvidence, setShowEvidence] = useState<boolean>(false);
  const [showAllRanked, setShowAllRanked] = useState<boolean>(false);
  const [page, setPage] = useState<number>(1);

  const rankedQuery = useQuery({
    queryKey: ["topics", "editorial", platformChip, showAllRanked ? page : 1, showAllRanked ? 20 : 12],
    queryFn: () =>
      apiClient.listTopics({
        sort: "score_desc",
        platform: platformChip === "All" ? undefined : platformChip.toLowerCase(),
        min_score: 0,
        max_score: 10,
        page: showAllRanked ? page : 1,
        page_size: showAllRanked ? 20 : 12,
      }),
  });

  const dealsQuery = useQuery({
    queryKey: ["deals", "sidebar"],
    queryFn: () => apiClient.listDeals(),
  });

  const tokenQuery = useQuery({
    queryKey: ["tokens", "usage"],
    queryFn: () => apiClient.getTokenUsage(),
  });

  const sourcesQuery = useQuery({
    queryKey: ["trends", "sources"],
    queryFn: () => apiClient.listPlatformSources(),
  });

  const trendsQuery = useQuery({
    queryKey: ["trends", "sparkline"],
    queryFn: () => apiClient.listTrends({ days: 6 }),
  });

  const runMutation = useMutation({
    mutationFn: () => apiClient.runPipeline(),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["topics"] });
      await queryClient.invalidateQueries({ queryKey: ["tokens"] });
      await queryClient.invalidateQueries({ queryKey: ["trends"] });
      await refreshCreator();
    },
  });

  const actionMutation = useMutation({
    mutationFn: ({ id, action }: { id: number; action: "accept" | "reject" | "save" }) =>
      apiClient.topicAction(id, action),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["topics"] });
    },
  });

  const toggleAgentMutation = useMutation({
    mutationFn: () =>
      apiClient.updateCreator({
        agent_status: creator?.agent_status === "running" ? "paused" : "running",
      }),
    onSuccess: () => {
      void refreshCreator();
      void queryClient.invalidateQueries({ queryKey: ["topics"] });
    },
  });

  const items = rankedQuery.data?.items || [];
  const totalScored = rankedQuery.data?.total ?? items.length;
  const pageSize = rankedQuery.data?.page_size ?? 12;
  const totalPages = Math.max(1, Math.ceil(totalScored / pageSize));

  const currentHero = useMemo(() => {
    if (items.length === 0) return null;
    if (selectedId !== null) {
      const found = items.find((x) => x.id === selectedId);
      if (found) return found;
    }
    return (
      items.find((x) => x.is_final_pick && x.status !== "rejected") ||
      items.find((x) => x.status !== "rejected") ||
      items[0]
    );
  }, [items, selectedId]);

  const heroDetailQuery = useQuery({
    queryKey: ["topics", "detail", currentHero?.id],
    queryFn: () => apiClient.getTopicDetail(currentHero!.id),
    enabled: Boolean(currentHero?.id && showEvidence),
  });

  const acceptedTopics = useMemo(
    () => items.filter((x) => x.status === "accepted" || x.status === "posted"),
    [items]
  );

  const deals = dealsQuery.data || [];
  const openDeals = deals.filter((d) => d.status !== "paid" && d.status !== "cancelled");
  const overdueDeals = openDeals.filter((d) => d.status === "overdue" || d.days_until_due < 0);
  const dueSoonDeals = openDeals.filter((d) => d.days_until_due >= 0 && d.days_until_due <= 7);
  const openCash = openDeals.reduce((sum, d) => sum + Math.max(0, d.total_amount - d.paid_amount), 0);
  const cashCurrency = deals[0]?.currency || "INR";

  const activeSourcesCount = (sourcesQuery.data || []).filter((s) => s.enabled).length;
  const totalSourcesCount = (sourcesQuery.data || []).length || 3;
  const tokenPct = tokenQuery.data
    ? Math.min(100, Math.round((tokenQuery.data.creator_tokens_today / Math.max(1, tokenQuery.data.creator_daily_budget)) * 100))
    : 0;

  const sparkPts = useMemo(() => {
    const trends = trendsQuery.data || [];
    const vals = [8, 12, 10, 16, 14, 22, 19, 28, 24, 35, 30, 42];
    if (trends.length > 0) {
      for (let i = 0; i < trends.length; i++) {
        const bucket = Math.max(0, Math.min(11, 11 - Math.floor(trends[i].age_days * 2)));
        vals[bucket] += 8;
      }
    }
    const w = 330;
    const h = 110;
    const maxV = Math.max(...vals);
    const pts = vals.map(
      (y, i) => `${((i * w) / (vals.length - 1)).toFixed(1)},${(h - 6 - (y / maxV) * (h - 18)).toFixed(1)}`
    );
    return { w, h, pts: pts.join(" ") };
  }, [trendsQuery.data]);

  const formattedDate = new Intl.DateTimeFormat("en-GB", {
    weekday: "long",
    day: "numeric",
    month: "long",
  }).format(new Date());

  const isRunning = (rankedQuery.data?.agent_status || creator?.agent_status) === "running";

  const heroStatusLabel = useMemo(() => {
    if (!currentHero) return "";
    if (currentHero.status === "accepted") return "Accepted · added to production";
    if (currentHero.status === "saved") return "Saved for later";
    if (currentHero.status === "rejected") return "Not this one";
    if (currentHero.status === "posted") return "Posted · log metrics in Performance";
    const confPct = Math.round((currentHero.score.jev_confidence || 0.78) * 100);
    return `${currentHero.is_final_pick ? "Final pick" : `Rank #${currentHero.rank}`} · Jev confidence ${confPct}%`;
  }, [currentHero]);

  const onPersonaPct = Math.round((currentHero?.score.noul_checks?.on_persona ?? 0.92) * 100);

  return (
    <div className="stack" style={{ gap: 24 }}>
      {/* Header */}
      <header className="between" style={{ alignItems: "flex-end" }}>
        <div className="stack" style={{ gap: 4 }}>
          <div className="eyebrow">
            {formattedDate} · Last 6 days only · {isRunning ? "24/7 active" : "Paused"}
          </div>
          <h1>One video worth making today.</h1>
        </div>

        <div className="actions">
          <button
            type="button"
            className="ghost"
            onClick={() => runMutation.mutate()}
            disabled={runMutation.isPending}
          >
            <RefreshCw size={14} className={runMutation.isPending ? "spin" : ""} />
            {runMutation.isPending ? "Refreshing..." : "Refresh"}
          </button>
          <button
            type="button"
            className={isRunning ? "ghost" : "btn a"}
            onClick={() => toggleAgentMutation.mutate()}
            disabled={toggleAgentMutation.isPending}
          >
            {isRunning ? <Pause size={14} /> : <Play size={14} />}
            {toggleAgentMutation.isPending
              ? isRunning
                ? "Pausing..."
                : "Resuming..."
              : isRunning
              ? "Pause agent"
              : "Resume agent"}
          </button>
        </div>
      </header>

      {rankedQuery.isLoading ? (
        <LoadingState label="Scoring top topics with Jev..." />
      ) : rankedQuery.isError ? (
        <ErrorState
          message={rankedQuery.error instanceof Error ? rankedQuery.error.message : "Failed to load topics"}
          onRetry={() => rankedQuery.refetch()}
        />
      ) : !currentHero ? (
        <EmptyState
          title="No topics ready yet"
          description="Trigger a cycle or wait for the 24/7 worker to collect 6-day viral trends and score ideas."
          action={
            <button type="button" className="btn a" onClick={() => runMutation.mutate()}>
              Run cycle now
            </button>
          }
        />
      ) : (
        <>
          {/* Top Row: Lime Hero Card + Why Now Dot-Matrix Gauges */}
          <div className="layout" style={{ marginTop: 0 }}>
            <section className="lime-hero stack" style={{ gap: 20 }} aria-live="polite">
              <div style={{ fontSize: "14px", fontWeight: 600 }}>{heroStatusLabel}</div>

              <div style={{ display: "flex", flexWrap: "wrap", alignItems: "flex-start", gap: 14 }}>
                <div
                  className="num"
                  style={{
                    fontSize: "clamp(74px, 8vw, 120px)",
                    lineHeight: 0.94,
                    letterSpacing: "-0.05em",
                  }}
                >
                  {currentHero.score.total.toFixed(1)}
                </div>
                <div
                  className="num"
                  style={{
                    width: 62,
                    height: 62,
                    borderRadius: "50%",
                    background: "var(--fill)",
                    color: "#17131c",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: 20,
                    fontWeight: 600,
                  }}
                >
                  /10
                </div>
              </div>

              <h2
                style={{
                  margin: 0,
                  fontSize: "clamp(22px, 2.3vw, 29px)",
                  lineHeight: 1.25,
                  color: "#17131c",
                }}
              >
                {currentHero.title}
              </h2>

              <div style={{ fontSize: "14px", color: "rgba(23, 19, 28, 0.85)" }}>
                {currentHero.format} · {currentHero.source_count || 1} fresh source(s) from the last 6 days ·{" "}
                {currentHero.why_picked || currentHero.rationale}
              </div>

              <div className="actions">
                {currentHero.status === "accepted" ? (
                  <button
                    type="button"
                    className="btn dark-solid"
                    disabled={actionMutation.isPending}
                    onClick={() => actionMutation.mutate({ id: currentHero.id, action: "save" })}
                  >
                    Move to Saved
                  </button>
                ) : (
                  <>
                    <button
                      type="button"
                      className="btn dark-solid"
                      disabled={actionMutation.isPending}
                      onClick={() => actionMutation.mutate({ id: currentHero.id, action: "accept" })}
                    >
                      Accept pick
                    </button>
                    <button
                      type="button"
                      className="btn dark-outline"
                      disabled={actionMutation.isPending}
                      onClick={() => {
                        setSelectedId(null);
                        actionMutation.mutate({ id: currentHero.id, action: "reject" });
                      }}
                    >
                      Not this one
                    </button>
                    <button
                      type="button"
                      className="btn dark-outline"
                      disabled={actionMutation.isPending}
                      onClick={() => actionMutation.mutate({ id: currentHero.id, action: "save" })}
                    >
                      Save for later
                    </button>
                  </>
                )}

                <button
                  type="button"
                  onClick={() => setShowEvidence((v) => !v)}
                  style={{
                    background: "none",
                    border: 0,
                    color: "#17131c",
                    fontWeight: 600,
                    fontSize: "14px",
                    padding: "8px 4px",
                    textDecoration: "underline",
                    textUnderlineOffset: "4px",
                  }}
                >
                  {showEvidence ? "Hide the evidence" : "See the evidence"}
                </button>

                <Link
                  to={`/topics/${currentHero.id}`}
                  style={{
                    color: "#17131c",
                    fontWeight: 600,
                    fontSize: "14px",
                    padding: "8px 4px",
                  }}
                >
                  Script &amp; SEO pack →
                </Link>
              </div>

              {showEvidence && (
                <div className="ev stack" style={{ gap: 12 }}>
                  <div className="grid-2" style={{ gap: 14 }}>
                    <div>
                      <div className="between" style={{ fontSize: "13px", fontWeight: 600 }}>
                        <span>Novelty</span>
                        <span>{currentHero.score.novelty.toFixed(1)} / 10</span>
                      </div>
                      <div className="bar" style={{ background: "rgba(23,19,28,0.18)" }}>
                        <i style={{ width: `${Math.min(100, currentHero.score.novelty * 10)}%`, background: "#17131c" }} />
                      </div>
                    </div>
                    <div>
                      <div className="between" style={{ fontSize: "13px", fontWeight: 600 }}>
                        <span>Feasibility</span>
                        <span>{currentHero.score.feasibility.toFixed(1)} / 10</span>
                      </div>
                      <div className="bar" style={{ background: "rgba(23,19,28,0.18)" }}>
                        <i style={{ width: `${Math.min(100, currentHero.score.feasibility * 10)}%`, background: "#17131c" }} />
                      </div>
                    </div>
                  </div>

                  <div style={{ fontSize: "13.5px" }}>
                    <strong>Hook:</strong> &ldquo;{currentHero.hook}&rdquo;
                  </div>

                  <div style={{ fontSize: "13px", color: "rgba(23, 19, 28, 0.8)" }}>
                    <strong>Based on:</strong>{" "}
                    {heroDetailQuery.isLoading
                      ? "Loading 6-day source videos..."
                      : heroDetailQuery.data?.sources?.length
                      ? heroDetailQuery.data.sources
                          .map((s) => `${s.platform.toUpperCase()} (${s.age_days.toFixed(1)}d): ${s.title}`)
                          .join(" · ")
                      : currentHero.rationale}
                  </div>
                </div>
              )}
            </section>

            {/* Why Now Card with 6x6 Dot-Matrix Gauges */}
            <section className="glass-card stack" style={{ gap: 6 }}>
              <h2>Why now</h2>

              <div className="metric-row">
                <DotMatrixGauge ratio={onPersonaPct / 100} label={`On persona ${onPersonaPct}%`} />
                <div>
                  <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
                    <span className="num">{onPersonaPct}%</span>
                    <span>On persona</span>
                  </div>
                  <div className="micro">
                    {creator?.niche ? `Matches ${creator.niche}` : "Aligned with your persona"}
                  </div>
                </div>
              </div>

              <div className="metric-row">
                <DotMatrixGauge
                  ratio={currentHero.score.virality / 10}
                  label={`Virality ${currentHero.score.virality.toFixed(1)}`}
                />
                <div>
                  <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
                    <span className="num">{currentHero.score.virality.toFixed(1)}</span>
                    <span>Virality</span>
                  </div>
                  <div className="micro">Out of 10</div>
                </div>
              </div>

              <div className="metric-row" style={{ paddingBottom: 6 }}>
                <DotMatrixGauge
                  ratio={currentHero.score.goal_fit / 10}
                  label={`Goal fit ${currentHero.score.goal_fit.toFixed(1)}`}
                />
                <div>
                  <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
                    <span className="num">{currentHero.score.goal_fit.toFixed(1)}</span>
                    <span>Goal fit</span>
                  </div>
                  <div className="micro" style={{ textTransform: "capitalize" }}>
                    {creator?.goal || "growth"} optimization
                  </div>
                </div>
              </div>
            </section>
          </div>

          {/* Bottom Row: Top Ideas Queue + Right Side Glass Cards */}
          <div className="layout" style={{ marginTop: 0 }}>
            <section className="glass-card stack" style={{ gap: 16 }}>
              <div className="between">
                <h2 style={{ margin: 0 }}>Top ideas</h2>
                <button
                  type="button"
                  className="ghost"
                  style={{ minHeight: 36, fontSize: "13px" }}
                  onClick={() => {
                    setShowAllRanked((v) => !v);
                    setPage(1);
                  }}
                >
                  {showAllRanked ? "Show top 12" : `View all ${totalScored} scored`}
                </button>
              </div>

              <div className="chips" role="group" aria-label="Filter by platform">
                {["All", "YouTube", "TikTok", "X"].map((p) => (
                  <button
                    key={p}
                    type="button"
                    className="chip"
                    aria-pressed={platformChip === p}
                    onClick={() => {
                      setPlatformChip(p);
                      setPage(1);
                    }}
                  >
                    {p}
                  </button>
                ))}
              </div>

              <div>
                {items.map((x, idx) => {
                  const isCurrent = currentHero.id === x.id;
                  const rankNum = (page - 1) * pageSize + idx + 1;
                  return (
                    <button
                      key={x.id}
                      type="button"
                      className="q"
                      aria-current={isCurrent}
                      onClick={() => setSelectedId(x.id)}
                    >
                      <span className="mute">{rankNum}</span>
                      <span>
                        <div className="tt">{x.title}</div>
                        <div className="sub">
                          {x.platforms.join(", ").toUpperCase()} · {x.format} · Rules v{x.rule_version}
                          {x.is_final_pick ? " · Jev final pick" : x.is_jev_top5 ? " · Jev top 5" : ""}
                        </div>
                      </span>
                      <span
                        className="st"
                        style={{
                          color:
                            x.status === "accepted" || x.status === "posted"
                              ? "var(--ok)"
                              : x.status === "saved"
                              ? "var(--ac)"
                              : "var(--mute)",
                        }}
                      >
                        {x.status === "accepted"
                          ? "Accepted"
                          : x.status === "posted"
                          ? "Posted"
                          : x.status === "rejected"
                          ? "Passed"
                          : x.status === "saved"
                          ? "Saved"
                          : ""}
                      </span>
                      <span className="num" style={{ color: isCurrent || rankNum === 1 ? "var(--ac)" : "var(--ink)" }}>
                        {x.score.total.toFixed(1)}
                      </span>
                    </button>
                  );
                })}
              </div>

              <div className="between mute" style={{ paddingTop: 8, borderTop: "1px solid var(--line)", fontSize: "13px" }}>
                <span>
                  Showing {items.length} of {totalScored} ideas, highest score first (no cutoff).
                </span>
                {showAllRanked && totalPages > 1 && (
                  <div className="row" style={{ gap: 8 }}>
                    <button
                      type="button"
                      className="ghost"
                      style={{ minHeight: 32, padding: "0 12px" }}
                      disabled={page <= 1}
                      onClick={() => setPage((p) => Math.max(1, p - 1))}
                    >
                      <ChevronLeft size={13} /> Prev
                    </button>
                    <button
                      type="button"
                      className="ghost"
                      style={{ minHeight: 32, padding: "0 12px" }}
                      disabled={page >= totalPages}
                      onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                    >
                      Next <ChevronRight size={13} />
                    </button>
                  </div>
                )}
              </div>
            </section>

            {/* Right Stack */}
            <aside className="side">
              {(overdueDeals.length > 0 || dueSoonDeals.length > 0) && (
                <section className="stack" style={{ gap: 10 }}>
                  <h2 style={{ margin: 0 }}>Needs you</h2>
                  {overdueDeals.map((d) => (
                    <Link key={d.id} to={`/deals/${d.id}`} className="need">
                      <span className="dot bd" />
                      <span>
                        {d.brand_name} is {Math.abs(d.days_until_due)} days overdue
                      </span>
                    </Link>
                  ))}
                  {dueSoonDeals.map((d) => (
                    <Link key={d.id} to={`/deals/${d.id}`} className="need">
                      <span className="dot wa" />
                      <span>
                        {d.brand_name} payment due in {d.days_until_due} days
                      </span>
                    </Link>
                  ))}
                </section>
              )}

              <section className="stack" style={{ gap: 12 }}>
                <h2 style={{ margin: 0 }}>Ideas found</h2>
                <svg
                  viewBox={`0 0 ${sparkPts.w} ${sparkPts.h}`}
                  width="100%"
                  role="img"
                  aria-label="Ideas found over the last 6 days"
                >
                  <polygon
                    points={`0,${sparkPts.h} ${sparkPts.pts} ${sparkPts.w},${sparkPts.h}`}
                    fill="var(--lime)"
                    opacity="0.16"
                  />
                  <polyline points={sparkPts.pts} fill="none" stroke="var(--lime)" strokeWidth="2.5" />
                </svg>
                <div className="between mute" style={{ fontSize: "12px" }}>
                  <span>6 days ago</span>
                  <span>Now</span>
                </div>
              </section>

              <section className="stack" style={{ gap: 14 }}>
                <div className="between" style={{ fontSize: "14px" }}>
                  <span>Token budget</span>
                  <span>{tokenPct}% used today</span>
                </div>
                <div className="meter" style={{ width: "100%", height: 8, margin: 0 }}>
                  <i style={{ width: `${Math.max(3, tokenPct)}%` }} />
                </div>
                <div className="micro">
                  {activeSourcesCount} of {totalSourcesCount} collector APIs active · Last run{" "}
                  {formatRelativeTime(rankedQuery.data?.last_updated_at || creator?.last_agent_run_at || null)}
                </div>
              </section>

              <div className="grid-2" style={{ gap: 16 }}>
                <div className="glass-card glass-interactive" style={{ padding: "20px 22px" }}>
                  <div className="micro">In production</div>
                  <div className="num" style={{ marginTop: 6 }}>
                    {acceptedTopics.length}
                  </div>
                  <div className="micro" style={{ marginTop: 4 }}>
                    {acceptedTopics.length ? acceptedTopics[0].title.slice(0, 28) + "…" : "Accept a pick to start"}
                  </div>
                </div>

                <Link to="/deals" className="glass-card glass-interactive" style={{ padding: "20px 22px" }}>
                  <div className="micro">Cash</div>
                  <div className="num" style={{ marginTop: 6 }}>
                    {formatCurrency(openCash, cashCurrency)}
                  </div>
                  <div className="micro" style={{ marginTop: 4 }}>
                    Waiting to be paid
                  </div>
                </Link>
              </div>
            </aside>
          </div>
        </>
      )}
    </div>
  );
}
