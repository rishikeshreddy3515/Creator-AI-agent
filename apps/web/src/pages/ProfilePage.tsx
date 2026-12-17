import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw, Save, X } from "lucide-react";
import type { GoalType } from "@shared/index";
import { ErrorState, LoadingState } from "../components/States";
import { useApp } from "../context/AppContext";
import { apiClient } from "../lib/api";

interface IntegrationCardSpec {
  id: string;
  name: string;
  desc: string;
  defaultStatus: string;
  hasModelInput?: boolean;
  defaultModel?: string;
  howToSteps?: string;
  noKeyRequired?: boolean;
}

const INTEGRATION_CARDS: IntegrationCardSpec[] = [
  {
    id: "jev",
    name: "Jev (TypeSafe Decision API)",
    desc: "Typed scoring judgments (noul, score, choice) governed by jev_rules.yaml.",
    defaultStatus: "not configured",
    hasModelInput: true,
    defaultModel: "typesafe/jev-1.14",
    howToSteps: "Visit docs.typesafe.ai or OpenRouter Decisions API (typesafe/jev-1.14) and set JEV_API_KEY in infra/.env.",
  },
  {
    id: "openai",
    name: "OpenAI / Small Idea LLM",
    desc: "Generates candidate topics in your style within daily token budgets.",
    defaultStatus: "not configured",
    hasModelInput: true,
    defaultModel: "gpt-4o-mini",
    howToSteps: "Create a restricted API key in OpenAI Platform and set LLM_API_KEY + LLM_MODEL in infra/.env.",
  },
  {
    id: "youtube",
    name: "YouTube Data API v3",
    desc: "Official videos.list(chart=mostPopular) collector with daily quota tracker.",
    defaultStatus: "not configured",
    howToSteps: "Enable YouTube Data API v3 in Google Cloud Console and set YOUTUBE_API_KEY in infra/.env.",
  },
  {
    id: "tiktok",
    name: "TikTok Official API",
    desc: "Requires app approval before enabling commercial trending collection.",
    defaultStatus: "pending approval",
  },
  {
    id: "x",
    name: "X (Twitter) API v2",
    desc: "Requires paid tier Bearer Token for recent search.",
    defaultStatus: "pending approval",
  },
];

export function ProfilePage() {
  const { creator, refreshCreator } = useApp();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<"persona" | "keys" | "jev">("persona");
  const [keyValues, setKeyValues] = useState<Record<string, string>>({});
  const [modelValues, setModelValues] = useState<Record<string, string>>(() => {
    const init: Record<string, string> = {};
    for (const c of INTEGRATION_CARDS) {
      if (c.defaultModel) init[c.id] = c.defaultModel;
    }
    return init;
  });
  const [savedCards, setSavedCards] = useState<Record<string, boolean>>(() => {
    try {
      const raw = localStorage.getItem("cta_saved_integrations");
      return raw ? JSON.parse(raw) : {};
    } catch {
      return {};
    }
  });
  const [testMessages, setTestMessages] = useState<Record<string, string>>({});
  const [howToCard, setHowToCard] = useState<IntegrationCardSpec | null>(null);

  const [displayName, setDisplayName] = useState(creator?.display_name || "");
  const [niche, setNiche] = useState(creator?.niche || "");
  const [audience, setAudience] = useState(creator?.audience || "");
  const [tone, setTone] = useState(creator?.tone || "");
  const [goal, setGoal] = useState<GoalType>((creator?.goal as GoalType) || "growth");
  const [platforms, setPlatforms] = useState<string>(creator?.platforms?.join(", ") || "youtube, tiktok, x");
  const [languages, setLanguages] = useState<string>(creator?.languages?.join(", ") || "English");
  const [avoid, setAvoid] = useState<string>(creator?.topics_to_avoid?.join(", ") || "");
  const [digestTiming, setDigestTiming] = useState(creator?.email_digest_timing || "daily_morning");
  const [emailAlerts, setEmailAlerts] = useState(creator?.email_alerts_enabled ?? true);

  const rulesQuery = useQuery({
    queryKey: ["jev", "rules"],
    queryFn: () => apiClient.getJevRules(),
  });

  const tokensQuery = useQuery({
    queryKey: ["tokens", "usage"],
    queryFn: () => apiClient.getTokenUsage(),
  });

  const [rulesYaml, setRulesYaml] = useState("");

  useEffect(() => {
    if (creator) {
      setDisplayName(creator.display_name);
      setNiche(creator.niche);
      setAudience(creator.audience);
      setTone(creator.tone);
      setGoal((creator.goal as GoalType) || "growth");
      setPlatforms(creator.platforms.join(", "));
      setLanguages(creator.languages.join(", "));
      setAvoid(creator.topics_to_avoid.join(", "));
      setDigestTiming(creator.email_digest_timing);
      setEmailAlerts(creator.email_alerts_enabled);
    }
  }, [creator]);

  useEffect(() => {
    if (rulesQuery.data?.yaml_text) {
      setRulesYaml(rulesQuery.data.yaml_text);
    }
  }, [rulesQuery.data]);

  const saveProfileMutation = useMutation({
    mutationFn: () =>
      apiClient.updateCreator({
        display_name: displayName,
        niche,
        audience,
        tone,
        goal,
        platforms: platforms
          .split(",")
          .map((s) => s.trim().toLowerCase())
          .filter(Boolean),
        languages: languages
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        topics_to_avoid: avoid
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        email_digest_timing: digestTiming,
        email_alerts_enabled: emailAlerts,
      }),
    onSuccess: async () => {
      await refreshCreator();
      await queryClient.invalidateQueries({ queryKey: ["topics"] });
    },
  });

  const saveRulesMutation = useMutation({
    mutationFn: () => apiClient.updateJevRules(rulesYaml),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["jev", "rules"] });
      void queryClient.invalidateQueries({ queryKey: ["topics"] });
    },
  });

  return (
    <div className="stack" style={{ gap: 24 }}>
      <header className="between" style={{ alignItems: "flex-end" }}>
        <div className="stack" style={{ gap: 4 }}>
          <div className="eyebrow">Workspace configuration</div>
          <h1>Persona, API keys &amp; Jev rules</h1>
        </div>
        <Link to="/onboarding" className="ghost">
          Re-run onboarding
        </Link>
      </header>

      <div className="chips">
        <button type="button" className="chip" aria-pressed={tab === "persona"} onClick={() => setTab("persona")}>
          Creator persona
        </button>
        <button type="button" className="chip" aria-pressed={tab === "keys"} onClick={() => setTab("keys")}>
          API keys
        </button>
        <button type="button" className="chip" aria-pressed={tab === "jev"} onClick={() => setTab("jev")}>
          Jev rules &amp; tokens
        </button>
      </div>

      {tab === "persona" && (
        <section className="glass-card stack" style={{ maxWidth: 960 }}>
          <form
            className="stack"
            style={{ gap: 18 }}
            onSubmit={(e) => {
              e.preventDefault();
              saveProfileMutation.mutate();
            }}
          >
            <div className="grid-2">
              <div className="field">
                <label htmlFor="pr-name">Display name</label>
                <input id="pr-name" className="bento-input" value={displayName} onChange={(e) => setDisplayName(e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="pr-goal">Primary goal</label>
                <select id="pr-goal" className="bento-select" value={goal} onChange={(e) => setGoal(e.target.value as GoalType)}>
                  <option value="money">money (brand &amp; revenue fit)</option>
                  <option value="fame">fame (high virality)</option>
                  <option value="growth">growth (audience retention)</option>
                  <option value="other">other</option>
                </select>
              </div>
            </div>

            <div className="grid-2">
              <div className="field">
                <label htmlFor="pr-niche">Niche</label>
                <input id="pr-niche" className="bento-input" value={niche} onChange={(e) => setNiche(e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="pr-tone">Tone &amp; voice</label>
                <input id="pr-tone" className="bento-input" value={tone} onChange={(e) => setTone(e.target.value)} />
              </div>
            </div>

            <div className="field">
              <label htmlFor="pr-aud">Audience</label>
              <input id="pr-aud" className="bento-input" value={audience} onChange={(e) => setAudience(e.target.value)} />
            </div>

            <div className="grid-3">
              <div className="field">
                <label htmlFor="pr-plat">Platforms</label>
                <input id="pr-plat" className="bento-input" value={platforms} onChange={(e) => setPlatforms(e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="pr-lang">Languages</label>
                <input id="pr-lang" className="bento-input" value={languages} onChange={(e) => setLanguages(e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="pr-avoid">Topics to avoid</label>
                <input id="pr-avoid" className="bento-input" value={avoid} onChange={(e) => setAvoid(e.target.value)} />
              </div>
            </div>

            <div className="grid-2">
              <div className="field">
                <label htmlFor="pr-email">Email digest timing</label>
                <select id="pr-email" className="bento-select" value={digestTiming} onChange={(e) => setDigestTiming(e.target.value)}>
                  <option value="realtime">Real-time (every 2h Jev batch)</option>
                  <option value="daily_morning">Daily Morning Digest (08:00)</option>
                  <option value="daily_evening">Daily Evening Digest (19:00)</option>
                  <option value="weekly">Weekly Summary</option>
                </select>
              </div>
              <div className="field" style={{ justifyContent: "flex-end" }}>
                <label className="row" style={{ cursor: "pointer", minHeight: 44, color: "var(--ink)" }}>
                  <input
                    type="checkbox"
                    style={{ width: 18, height: 18, accentColor: "var(--ac)" }}
                    checked={emailAlerts}
                    onChange={(e) => setEmailAlerts(e.target.checked)}
                  />
                  <span>Send email deal and topic reminders</span>
                </label>
              </div>
            </div>

            {saveProfileMutation.isSuccess && <span className="status-pill active">Profile saved</span>}
            {saveProfileMutation.isError && (
              <ErrorState
                message={
                  saveProfileMutation.error instanceof Error
                    ? saveProfileMutation.error.message
                    : "Failed to save profile"
                }
              />
            )}

            <div>
              <button type="submit" className="btn a" disabled={saveProfileMutation.isPending}>
                <Save size={14} /> {saveProfileMutation.isPending ? "Saving..." : "Save persona"}
              </button>
            </div>
          </form>
        </section>
      )}

      {tab === "keys" && (
        <div className="grid-2">
          {INTEGRATION_CARDS.map((card) => {
            const effectiveStatus = savedCards[card.id] ? "active" : card.defaultStatus;
            return (
              <section key={card.id} className="bento-card stack" style={{ gap: 12 }}>
                <div className="between">
                  <div>
                    <h3 className="serif" style={{ fontSize: 19 }}>{card.name}</h3>
                    <div className="micro">{card.desc}</div>
                  </div>
                  <span className={`status-pill ${effectiveStatus === "active" ? "active" : "peach"}`}>
                    {effectiveStatus}
                  </span>
                </div>

                {!card.noKeyRequired && (
                  <input
                    aria-label={`${card.name} API key`}
                    type="password"
                    className="bento-input"
                    placeholder="Paste API key / token..."
                    value={keyValues[card.id] || ""}
                    onChange={(e) => setKeyValues((p) => ({ ...p, [card.id]: e.target.value }))}
                  />
                )}

                {card.hasModelInput && (
                  <input
                    aria-label={`${card.name} model`}
                    className="bento-input"
                    value={modelValues[card.id] || ""}
                    onChange={(e) => setModelValues((p) => ({ ...p, [card.id]: e.target.value }))}
                  />
                )}

                {testMessages[card.id] && <div className="micro">{testMessages[card.id]}</div>}

                <div className="actions">
                  <button
                    type="button"
                    className="btn a sm"
                    onClick={() => {
                      const next = { ...savedCards, [card.id]: Boolean(keyValues[card.id]?.trim()) || savedCards[card.id] || false };
                      setSavedCards(next);
                      localStorage.setItem("cta_saved_integrations", JSON.stringify(next));
                      setTestMessages((prev) => ({
                        ...prev,
                        [card.id]: "Saved. Add live secret to infra/.env for server worker execution.",
                      }));
                    }}
                  >
                    Save
                  </button>
                  <button
                    type="button"
                    className="btn sm"
                    onClick={() =>
                      setTestMessages((prev) => ({
                        ...prev,
                        [card.id]: "Running in seeded/rule-driven mode until live credentials are supplied.",
                      }))
                    }
                  >
                    Test connection
                  </button>
                  {card.howToSteps && (
                    <button type="button" className="ghost" style={{ minHeight: 32, fontSize: 12 }} onClick={() => setHowToCard(card)}>
                      How to get key
                    </button>
                  )}
                </div>
              </section>
            );
          })}
        </div>
      )}

      {tab === "jev" && (
        <div className="grid-2">
          <section className="bento-card stack">
            <div className="between">
              <h2 style={{ margin: 0 }}>Jev rules (jev_rules.yaml)</h2>
              {rulesQuery.data && <span className="status-pill active">v{rulesQuery.data.version} active</span>}
            </div>

            {rulesQuery.isLoading ? (
              <LoadingState label="Loading Jev rules..." />
            ) : rulesQuery.isError ? (
              <ErrorState
                message={rulesQuery.error instanceof Error ? rulesQuery.error.message : "Failed to load rules"}
                onRetry={() => rulesQuery.refetch()}
              />
            ) : (
              <>
                <textarea
                  aria-label="Jev YAML rules"
                  className="bento-textarea"
                  style={{ minHeight: 280, fontFamily: "ui-monospace, monospace", fontSize: "12px" }}
                  value={rulesYaml}
                  onChange={(e) => setRulesYaml(e.target.value)}
                />
                {saveRulesMutation.isError && (
                  <ErrorState
                    message={
                      saveRulesMutation.error instanceof Error
                        ? saveRulesMutation.error.message
                        : "Invalid YAML rules"
                    }
                  />
                )}
                {saveRulesMutation.isSuccess && (
                  <span className="status-pill active">Published v{saveRulesMutation.data.version} &amp; re-ranked</span>
                )}
                <div>
                  <button
                    type="button"
                    className="btn a"
                    disabled={saveRulesMutation.isPending}
                    onClick={() => saveRulesMutation.mutate()}
                  >
                    <RefreshCw size={14} />
                    {saveRulesMutation.isPending ? "Re-scoring..." : "Publish rule version"}
                  </button>
                </div>
              </>
            )}
          </section>

          <section className="bento-card stack">
            <div className="between">
              <h2 style={{ margin: 0 }}>Token budget log</h2>
              {tokensQuery.data && (
                <span className="status-pill blue">
                  {tokensQuery.data.creator_tokens_today.toLocaleString()} /{" "}
                  {tokensQuery.data.creator_daily_budget.toLocaleString()}
                </span>
              )}
            </div>

            {tokensQuery.data && (
              <div className="cols">
                <table className="ed-table" style={{ minWidth: 360 }}>
                  <thead>
                    <tr>
                      <th>Job</th>
                      <th>Model</th>
                      <th>In / Out</th>
                      <th>Cost</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tokensQuery.data.recent_logs.slice(0, 8).map((l) => (
                      <tr key={l.id}>
                        <td>{l.job_name}</td>
                        <td className="mute">{l.model}</td>
                        <td>
                          {l.input_tokens} / {l.output_tokens}
                        </td>
                        <td>${l.cost_est.toFixed(5)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
      )}

      {howToCard && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-card stack">
            <div className="between">
              <h3 className="serif">How to get key: {howToCard.name}</h3>
              <button type="button" className="ghost" style={{ minHeight: 34 }} onClick={() => setHowToCard(null)}>
                <X size={15} />
              </button>
            </div>
            <p className="mute" style={{ margin: 0 }}>{howToCard.howToSteps}</p>
            <div>
              <button type="button" className="btn a" onClick={() => setHowToCard(null)}>
                Got it
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
