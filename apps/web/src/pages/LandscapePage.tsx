import React, { useMemo } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ExternalLink } from "lucide-react";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { useApp } from "../context/AppContext";
import { apiClient, formatCompactNumber } from "../lib/api";

export function LandscapePage() {
  const { creator } = useApp();

  const trendsQuery = useQuery({
    queryKey: ["trends", "landscape"],
    queryFn: () => apiClient.listTrends({ days: 6 }),
  });

  const topicsQuery = useQuery({
    queryKey: ["topics", "landscape"],
    queryFn: () => apiClient.listTopics({ page: 1, page_size: 40 }),
  });

  const trends = trendsQuery.data || [];
  const topics = topicsQuery.data?.items || [];

  const distinctAccounts = useMemo(() => new Set(trends.map((t) => t.creator_handle)).size, [trends]);
  const languagesList = creator?.languages?.length ? creator.languages : ["English"];

  const pillarMomentum = useMemo(() => {
    const map = new Map<string, number>();
    for (const t of trends) {
      map.set(t.niche, (map.get(t.niche) || 0) + 1);
    }
    const entries = Array.from(map.entries()).map(([niche, count]) => ({ niche, count }));
    entries.sort((a, b) => b.count - a.count);
    const maxC = Math.max(1, ...entries.map((e) => e.count));
    return entries.map((e) => ({ ...e, pct: Math.round((e.count / maxC) * 100) }));
  }, [trends]);

  return (
    <div className="stack" style={{ gap: 22 }}>
      <div className="between">
        <div>
          <div className="eyebrow">Rolling 144h window</div>
          <h1>Creator landscape.</h1>
        </div>
        <Link to="/trends" className="ghost">
          <ArrowLeft size={14} /> Back to Trends
        </Link>
      </div>

      <div className="proofrow">
        <div>
          <div className="num">{distinctAccounts}</div>
          <div className="mute">observed accounts</div>
        </div>
        <div>
          <div className="num">{topics.length}</div>
          <div className="mute">qualified topic clusters</div>
        </div>
        <div>
          <div className="num">{languagesList.length}</div>
          <div className="mute">{languagesList.join(", ")}</div>
        </div>
        <div>
          <div className="num">6 days</div>
          <div className="mute">strict eligibility window</div>
        </div>
      </div>

      <div className="layout">
        <div className="cols">
          <h2>Observed accounts &amp; signals</h2>
          {trendsQuery.isLoading ? (
            <LoadingState label="Loading observed creators..." />
          ) : trendsQuery.isError ? (
            <ErrorState
              message={trendsQuery.error instanceof Error ? trendsQuery.error.message : "Failed to load landscape"}
              onRetry={() => trendsQuery.refetch()}
            />
          ) : trends.length === 0 ? (
            <EmptyState
              title="No observed accounts yet"
              description="Run collectors on Trends or Today to populate creator landscape."
            />
          ) : (
            <table className="ed-table">
              <thead>
                <tr>
                  <th>Account</th>
                  <th>Platform</th>
                  <th>Niche</th>
                  <th>Recent viral signal</th>
                  <th>Views</th>
                  <th>Source</th>
                </tr>
              </thead>
              <tbody>
                {trends.map((t) => (
                  <tr key={t.id}>
                    <td style={{ fontWeight: 500 }}>{t.creator_handle}</td>
                    <td style={{ textTransform: "uppercase", fontSize: 12 }}>{t.platform}</td>
                    <td className="mute">{t.niche}</td>
                    <td>{t.title}</td>
                    <td className="num" style={{ fontSize: 18 }}>
                      {formatCompactNumber(t.views)}
                    </td>
                    <td>
                      <a href={t.url} target="_blank" rel="noreferrer" className="link row">
                        Open <ExternalLink size={12} />
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <aside className="side">
          <section>
            <h2>Topic momentum by pillar</h2>
            {pillarMomentum.map((p) => (
              <div key={p.niche} className="sc">
                <div>
                  <span>{p.niche}</span>
                  <span className="num" style={{ fontSize: 20 }}>
                    {p.count}
                  </span>
                </div>
                <div className="bar">
                  <i style={{ width: `${Math.max(12, p.pct)}%` }} />
                </div>
              </div>
            ))}
          </section>

          <section>
            <h2>Storytelling structures</h2>
            <div className="row" style={{ gap: 6 }}>
              {["Problem -> reveal", "Build in public", "Myth vs reality", "Explainer"].map((tag) => (
                <span key={tag} className="status-pill">
                  {tag}
                </span>
              ))}
            </div>
          </section>
        </aside>
      </div>
    </div>
  );
}
