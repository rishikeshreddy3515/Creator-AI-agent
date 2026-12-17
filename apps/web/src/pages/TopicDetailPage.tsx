import React, { useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Copy, ExternalLink } from "lucide-react";
import { ErrorState, LoadingState } from "../components/States";
import { apiClient, formatCompactNumber } from "../lib/api";

type SeoPlatform = "youtube" | "tiktok" | "reels" | "x";

export function TopicDetailPage() {
  const { id } = useParams();
  const draftId = Number(id);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [seoPlatform, setSeoPlatform] = useState<SeoPlatform>("youtube");
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["topics", "detail", draftId],
    queryFn: () => apiClient.getTopicDetail(draftId),
    enabled: Number.isFinite(draftId),
  });

  const actionMutation = useMutation({
    mutationFn: (action: "accept" | "reject" | "save" | "posted") => apiClient.topicAction(draftId, action),
    onSuccess: (_res, action) => {
      void queryClient.invalidateQueries({ queryKey: ["topics"] });
      void queryClient.invalidateQueries({ queryKey: ["performance"] });
      if (action === "posted") {
        navigate(`/performance?draft=${draftId}`);
      }
    },
  });

  const seoPack = useMemo(() => {
    if (!data) return null;
    const words = data.title
      .replace(/[^a-zA-Z0-9\s]/g, "")
      .split(/\s+/)
      .filter((w) => w.length >= 4)
      .slice(0, 3)
      .map((w) => `#${w.charAt(0).toUpperCase()}${w.slice(1)}`);
    const baseTags = Array.from(new Set([...words, "#CreatorTips", "#StepByStep"])).slice(0, 5);
    const fullScript = [
      `TITLE: ${data.title}`,
      `FORMAT: ${data.format}`,
      "",
      `0:00–0:04 HOOK (Say to camera):`,
      `"${data.hook}"`,
      "",
      `WHY THIS WORKS:`,
      data.angle,
      "",
      "STEP-BY-STEP SHOOTING SCRIPT:",
      ...data.outline,
    ].join("\n");

    const packs: Record<
      SeoPlatform,
      {
        label: string;
        maxTitleChars: number;
        title: string;
        caption: string;
        hashtags: string[];
        scriptHook: string;
        fullScript: string;
      }
    > = {
      youtube: {
        label: "YouTube",
        maxTitleChars: 100,
        title: data.title.slice(0, 96),
        caption: `${data.hook}\n\nWhat you'll learn:\n${data.outline.map((o, i) => `${i + 1}. ${o}`).join("\n")}\n\n${data.angle}`,
        hashtags: baseTags.slice(0, 4),
        scriptHook: `0:00–0:04 (Say to camera):\n"${data.hook}"\n\n0:04–0:12 (Next line / Why keep watching):\n${data.angle}`,
        fullScript,
      },
      tiktok: {
        label: "TikTok",
        maxTitleChars: 80,
        title: data.hook.slice(0, 78),
        caption: `${data.hook} Save this step-by-step guide before your next project.`,
        hashtags: [...baseTags.slice(0, 3), "#LearnOnTikTok"],
        scriptHook: `On-screen text: "${data.title.slice(0, 44)}"\n0:00–0:04 (Say to camera): "${data.hook}"\n0:04–0:12 (Bridge): ${data.angle}`,
        fullScript,
      },
      reels: {
        label: "Instagram Reels",
        maxTitleChars: 90,
        title: data.title.slice(0, 86),
        caption: `${data.hook}\n\nStep-by-step beats:\n• ${data.outline.slice(0, 3).join("\n• ")}`,
        hashtags: baseTags,
        scriptHook: `Visual frame: Direct to camera + screen overlay\n0:00–0:04 (Say): "${data.hook}"\n0:04–0:12 (Bridge): ${data.angle}`,
        fullScript,
      },
      x: {
        label: "X",
        maxTitleChars: 280,
        title: `${data.hook.slice(0, 210)}\n\nA step-by-step breakdown (${data.format}):`,
        caption: `1/ ${data.hook}\n\n2/ ${data.outline[0] || data.angle}\n\n3/ ${data.outline[1] || data.rationale}`,
        hashtags: baseTags.slice(0, 2),
        scriptHook: `Thread opener (280 chars max):\n"${data.hook}"\n\nFollow-up context:\n${data.angle}`,
        fullScript,
      },
    };
    return packs[seoPlatform];
  }, [data, seoPlatform]);

  const handleCopy = async (key: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(null), 1600);
    } catch {
      // ignore clipboard errors
    }
  };

  if (isLoading) return <LoadingState label="Loading topic brief..." />;
  if (error || !data) {
    return (
      <ErrorState
        message={error instanceof Error ? error.message : "Could not load topic detail"}
        onRetry={() => refetch()}
      />
    );
  }

  return (
    <div className="stack" style={{ gap: 24 }}>
      <div className="between">
        <Link to="/topics" className="ghost">
          <ArrowLeft size={14} /> Back to Today
        </Link>
        <div className="actions">
          <button
            type="button"
            className="btn a"
            disabled={actionMutation.isPending}
            onClick={() => actionMutation.mutate("accept")}
          >
            Accept pick
          </button>
          <button
            type="button"
            className="btn"
            disabled={actionMutation.isPending}
            onClick={() => actionMutation.mutate("save")}
          >
            Save for later
          </button>
          <button
            type="button"
            className="btn"
            disabled={actionMutation.isPending}
            onClick={() => actionMutation.mutate("posted")}
          >
            Mark posted &amp; log
          </button>
          <button
            type="button"
            className="btn"
            disabled={actionMutation.isPending}
            onClick={() => actionMutation.mutate("reject")}
          >
            Not this one
          </button>
        </div>
      </div>

      <section className="hero">
        <div className="eyebrow ac">
          Rank #{data.rank} · {data.format} · {data.platforms.join(", ")} · {data.status}
        </div>
        <div className="t">{data.title}</div>
        <p style={{ margin: "0 0 8px" }}>
          <strong>Hook:</strong> {data.hook}
        </p>
        <p className="mute" style={{ margin: 0 }}>
          {data.angle} · {data.why_picked || data.rationale}
        </p>

        <div className="proof">
          <div>
            <div className="num">{data.score.total.toFixed(1)}</div>
            <div className="mute">Score of 10</div>
          </div>
          <div>
            <div className="num">{Math.round(data.score.jev_confidence * 100)}%</div>
            <div className="mute">Jev confidence</div>
          </div>
          <div>
            <div className="num">v{data.rule_version}</div>
            <div className="mute">Rules version</div>
          </div>
        </div>
      </section>

      {seoPack && (
        <section className="bento-card stack" style={{ gap: 16 }}>
          <div className="between">
            <div>
              <h2>Video script &amp; platform SEO pack</h2>
              <div className="mute" style={{ fontSize: "13px" }}>
                Platform-tailored title, script hook, caption, and character/hashtag checks
              </div>
            </div>

            <div className="chips" style={{ margin: 0 }}>
              {(
                [
                  ["youtube", "YouTube"],
                  ["tiktok", "TikTok"],
                  ["reels", "Instagram Reels"],
                  ["x", "X"],
                ] as const
              ).map(([val, label]) => (
                <button
                  key={val}
                  type="button"
                  className="chip"
                  aria-pressed={seoPlatform === val}
                  onClick={() => setSeoPlatform(val)}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <div className="grid-2">
            <div className="bento-card-subtle stack" style={{ gap: 10 }}>
              <div className="between">
                <span className="eyebrow">
                  {seoPack.label} Title ({seoPack.title.length} / {seoPack.maxTitleChars} chars)
                </span>
                <button
                  type="button"
                  className="ghost"
                  style={{ minHeight: 30, fontSize: "12px" }}
                  onClick={() => void handleCopy("title", seoPack.title)}
                >
                  <Copy size={12} /> {copiedKey === "title" ? "Copied" : "Copy"}
                </button>
              </div>
              <div style={{ fontWeight: 500 }}>{seoPack.title}</div>

              <div className="between" style={{ marginTop: 8 }}>
                <span className="eyebrow">Opening script beat</span>
                <button
                  type="button"
                  className="ghost"
                  style={{ minHeight: 30, fontSize: "12px" }}
                  onClick={() => void handleCopy("hook", seoPack.scriptHook)}
                >
                  <Copy size={12} /> {copiedKey === "hook" ? "Copied" : "Copy"}
                </button>
              </div>
              <pre style={{ margin: 0, whiteSpace: "pre-wrap", fontFamily: "inherit" }} className="mute">
                {seoPack.scriptHook}
              </pre>
            </div>

            <div className="bento-card-subtle stack" style={{ gap: 10 }}>
              <div className="between">
                <span className="eyebrow">
                  Caption &amp; {seoPack.hashtags.length} hashtags ({seoPack.caption.length} chars)
                </span>
                <button
                  type="button"
                  className="ghost"
                  style={{ minHeight: 30, fontSize: "12px" }}
                  onClick={() => void handleCopy("caption", `${seoPack.caption}\n\n${seoPack.hashtags.join(" ")}`)}
                >
                  <Copy size={12} /> {copiedKey === "caption" ? "Copied" : "Copy"}
                </button>
              </div>
              <pre style={{ margin: 0, whiteSpace: "pre-wrap", fontFamily: "inherit" }} className="mute">
                {seoPack.caption}
              </pre>
              <div className="row" style={{ gap: 6 }}>
                {seoPack.hashtags.map((tag) => (
                  <span key={tag} className="status-pill">
                    {tag}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </section>
      )}

      <div className="grid-2">
        <section className="bento-card stack">
          <div className="between">
            <h2 style={{ margin: 0 }}>Step-by-step shooting script</h2>
            {seoPack && (
              <button
                type="button"
                className="ghost"
                style={{ minHeight: 32, padding: "0 12px", fontSize: "12.5px" }}
                onClick={() => void handleCopy("full", seoPack.fullScript)}
              >
                <Copy size={12} /> {copiedKey === "full" ? "Copied script" : "Copy full script"}
              </button>
            )}
          </div>
          <ol style={{ margin: 0, paddingLeft: 20, lineHeight: 1.6 }} className="stack">
            {data.outline.map((step, i) => (
              <li key={i}>{step}</li>
            ))}
          </ol>
        </section>

        <section className="bento-card stack">
          <h2>How Jev scored it</h2>
          {[
            ["Relevance to you", data.score.relevance],
            ["Virality (6d)", data.score.virality],
            ["Fit with your goal", data.score.goal_fit],
            ["Novelty", data.score.novelty],
            ["Easy to make", data.score.feasibility],
          ].map(([label, val]) => (
            <div key={String(label)} className="sc" style={{ margin: "4px 0" }}>
              <div>
                <span>{label}</span>
                <span className="num" style={{ fontSize: 20 }}>
                  {Number(val).toFixed(1)}
                </span>
              </div>
              <div className="bar">
                <i style={{ width: `${Math.min(100, Number(val) * 10)}%` }} />
              </div>
            </div>
          ))}
          <div className="row" style={{ paddingTop: 10, borderTop: "1px solid var(--line)" }}>
            {Object.entries(data.score.noul_checks || {}).map(([k, prob]) => (
              <span key={k} className="status-pill">
                {k}: {Math.round(prob * 100)}%
              </span>
            ))}
          </div>
        </section>
      </div>

      <section className="bento-card stack">
        <h2>Source viral videos (last 6 days)</h2>
        {data.sources.length === 0 ? (
          <p className="mute" style={{ margin: 0 }}>
            Source video details aged past the 6-day freshness window.
          </p>
        ) : (
          <div className="cols">
            <table className="ed-table">
              <thead>
                <tr>
                  <th>Platform</th>
                  <th>Title</th>
                  <th>Creator</th>
                  <th>Views</th>
                  <th>Age</th>
                  <th>Source</th>
                </tr>
              </thead>
              <tbody>
                {data.sources.map((src) => (
                  <tr key={src.id}>
                    <td>{src.platform}</td>
                    <td>{src.title}</td>
                    <td className="mute">{src.creator_handle}</td>
                    <td className="num" style={{ fontSize: 18 }}>
                      {formatCompactNumber(src.views)}
                    </td>
                    <td className="mute">{src.age_days.toFixed(1)}d</td>
                    <td>
                      <a href={src.url} target="_blank" rel="noreferrer" className="link row">
                        Open <ExternalLink size={12} />
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
