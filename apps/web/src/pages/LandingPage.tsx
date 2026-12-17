import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { BarChart3, Bell, Flame, Sparkles, Sun, Moon, Video, Wallet } from "lucide-react";
import { GlassButton, GlassDock, GlassFilter, type DockIcon } from "../components/ui/liquid-glass";
import { useApp } from "../context/AppContext";
import { apiClient } from "../lib/api";

export function LandingPage() {
  const { theme, toggleTheme, completeAuth, isAuthenticated } = useApp();
  const navigate = useNavigate();
  const [demoLoading, setDemoLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const authConfigQuery = useQuery({
    queryKey: ["auth", "config"],
    queryFn: () => apiClient.getAuthConfig(),
    staleTime: 60_000,
  });
  const demoEnabled = authConfigQuery.data?.demo_enabled === true;

  const handleDemo = async () => {
    setDemoLoading(true);
    setError(null);
    try {
      const tokens = await apiClient.demoLogin();
      await completeAuth(tokens);
      navigate("/topics");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start demo workspace");
    } finally {
      setDemoLoading(false);
    }
  };

  const dockIcons: DockIcon[] = [
    { icon: <Sparkles size={19} />, alt: "Jev topic picker", active: true, onClick: () => navigate(isAuthenticated ? "/topics" : "/signup") },
    { icon: <Flame size={19} />, alt: "6-day viral trends", onClick: () => navigate(isAuthenticated ? "/trends" : "/signup") },
    { icon: <Video size={19} />, alt: "Script & SEO packs", onClick: () => navigate(isAuthenticated ? "/topics" : "/signup") },
    { icon: <Wallet size={19} />, alt: "Brand deals & GST", onClick: () => navigate(isAuthenticated ? "/deals" : "/signup") },
    { icon: <BarChart3 size={19} />, alt: "Performance feedback", onClick: () => navigate(isAuthenticated ? "/performance" : "/signup") },
    { icon: <Bell size={19} />, alt: "Payment alerts", onClick: () => navigate(isAuthenticated ? "/notifications" : "/signup") },
  ];

  return (
    <div className="wrap">
      <GlassFilter />

      <header className="ed-header">
        <div className="brand">
          <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true">
            <path d="M7 2h13l-5 18H2z" fill="var(--ac)" />
          </svg>
          <span>Creator Agent</span>
        </div>

        <nav className="ed-nav">
          <button type="button" className="ghost" onClick={toggleTheme} aria-label="Toggle theme">
            {theme === "dark" ? <Sun size={14} /> : <Moon size={14} />}
          </button>
          {isAuthenticated ? (
            <Link to="/topics" className="btn a">
              Open studio
            </Link>
          ) : (
            <>
              <Link to="/login" className="ghost">
                Log in
              </Link>
              <Link to="/signup" className="btn a">
                Sign up
              </Link>
            </>
          )}
        </nav>
      </header>

      <main className="stack" style={{ gap: 24, marginTop: 18 }}>
        <section className="glass-card stack" style={{ gap: 18, padding: "40px 36px" }}>
          <div className="between" style={{ alignItems: "flex-start", gap: 24 }}>
            <div className="stack" style={{ gap: 12, flex: "1 1 520px" }}>
              <div className="eyebrow ac">24/7 Trend Agent · Jev decision layer · GST brand deals</div>
              <h1 style={{ fontSize: "clamp(34px, 5vw, 52px)", lineHeight: 1.08 }}>
                One video worth making today.
              </h1>
              <p className="mute" style={{ maxWidth: 620, fontSize: "15.5px", margin: 0 }}>
                An autonomous studio agent that learns your voice, scans what went viral across YouTube, TikTok, and X
                in the last 6 days only, ranks every topic with Jev, and tracks your brand deals, GST, and payment
                reminders.
              </p>
            </div>

            <div className="hidden lg:flex flex-col items-end gap-4">
              <GlassDock icons={dockIcons} />
              <GlassButton onClick={() => navigate(isAuthenticated ? "/topics" : "/signup")}>
                <span className="text-sm font-medium">
                  {isAuthenticated ? "Launch Studio →" : "How can I help you create today?"}
                </span>
              </GlassButton>
            </div>
          </div>

          {error && (
            <div className="micro" style={{ color: "var(--bad)" }}>
              {error}
            </div>
          )}

          <div className="actions" style={{ marginTop: 6 }}>
            {demoEnabled && (
              <button type="button" className="btn a" onClick={handleDemo} disabled={demoLoading}>
                {demoLoading ? "Preparing workspace..." : "Try demo workspace"}
              </button>
            )}
            <Link to="/signup" className={demoEnabled ? "btn" : "btn a"}>
              Create account
            </Link>
            <Link to="/login" className="ghost">
              Log in
            </Link>
          </div>
        </section>

        <section className="lime-hero">
          <div className="grid-4" style={{ gap: 24 }}>
            <div>
              <div className="num" style={{ fontSize: 38 }}>7 Qs</div>
              <div className="mute">Persona &amp; goal setup</div>
            </div>
            <div>
              <div className="num" style={{ fontSize: 38 }}>6 days</div>
              <div className="mute">Strict viral freshness window</div>
            </div>
            <div>
              <div className="num" style={{ fontSize: 38 }}>Top 10</div>
              <div className="mute">Ranked high to low, zero cutoff</div>
            </div>
            <div>
              <div className="num" style={{ fontSize: 38 }}>Net-N</div>
              <div className="mute">GST &amp; automatic reminders</div>
            </div>
          </div>
        </section>

        <div className="grid-2">
          <section className="glass-card glass-interactive stack" style={{ gap: 10 }}>
            <div className="eyebrow ac">01 · Trend-topic agent</div>
            <h2>One final pick, plus your ranked queue.</h2>
            <p className="mute" style={{ margin: 0 }}>
              Plain math and embeddings narrow thousands of fresh 6-day videos down to dozens before any LLM call; Jev
              scores and selects the top picks following a versioned rules file.
            </p>
          </section>

          <section className="glass-card glass-interactive stack" style={{ gap: 10 }}>
            <div className="eyebrow ac">02 · Cash &amp; brand deals</div>
            <h2>Know what is waiting to be paid.</h2>
            <p className="mute" style={{ margin: 0 }}>
              Server-computed GST, custom payment terms (like Net 40 days), scheduled creator and brand email reminders,
              and monthly/quarterly revenue planning insights.
            </p>
          </section>
        </div>
      </main>
    </div>
  );
}
