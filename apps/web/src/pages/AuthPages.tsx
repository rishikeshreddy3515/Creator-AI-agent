import React, { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Moon, Sun } from "lucide-react";
import { GlassFilter } from "../components/ui/liquid-glass";
import { useApp } from "../context/AppContext";
import { apiClient } from "../lib/api";

export function AuthPage({ mode }: { mode: "login" | "signup" | "forgot" | "reset" }) {
  const { theme, toggleTheme, completeAuth } = useApp();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const authConfigQuery = useQuery({
    queryKey: ["auth", "config"],
    queryFn: () => apiClient.getAuthConfig(),
    staleTime: 60_000,
  });
  const demoEnabled = authConfigQuery.data?.demo_enabled === true;

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [resetToken, setResetToken] = useState(() => searchParams.get("token") || "");
  const [displayName, setDisplayName] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setLoading(true);
    try {
      if (mode === "forgot") {
        const res = await apiClient.forgotPassword(email);
        setNotice(res.message);
      } else if (mode === "reset") {
        const res = await apiClient.resetPassword(resetToken.trim(), password);
        setNotice(res.message);
      } else if (mode === "signup") {
        const tokens = await apiClient.register(email, password, displayName || email.split("@")[0]);
        await completeAuth(tokens);
        navigate(tokens.onboarded ? "/topics" : "/onboarding");
      } else {
        const tokens = await apiClient.login(email, password);
        await completeAuth(tokens);
        navigate(tokens.onboarded ? "/topics" : "/onboarding");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  const handleDemo = async () => {
    setError(null);
    setLoading(true);
    try {
      const tokens = await apiClient.demoLogin();
      await completeAuth(tokens);
      navigate("/topics");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Demo login failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="wrap" style={{ maxWidth: 520 }}>
      <GlassFilter />
      <header className="ed-header">
        <Link to="/" className="brand">
          <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true">
            <path d="M7 2h13l-5 18H2z" fill="var(--ac)" />
          </svg>
          <span>Creator Agent</span>
        </Link>
        <button type="button" className="ghost" onClick={toggleTheme} aria-label="Toggle theme">
          {theme === "dark" ? <Sun size={14} /> : <Moon size={14} />}
        </button>
      </header>

      <section className="hero stack" style={{ marginTop: 18 }}>
        <div className="eyebrow ac">
          {mode === "signup"
            ? "Create workspace"
            : mode === "forgot"
            ? "Password reset"
            : mode === "reset"
            ? "Set new password"
            : "Sign in"}
        </div>
        <div className="t" style={{ marginTop: 4 }}>
          {mode === "signup"
            ? "Create your creator studio."
            : mode === "forgot"
            ? "Reset your password."
            : mode === "reset"
            ? "Choose a new password."
            : "Welcome back."}
        </div>

        {error && (
          <div className="micro" style={{ color: "var(--bad)" }}>
            {error}
          </div>
        )}
        {notice && (
          <div className="micro" style={{ color: "var(--ok)" }}>
            {notice}
          </div>
        )}

        <form onSubmit={handleSubmit} className="stack">
          {mode === "signup" && (
            <div className="field">
              <label htmlFor="display_name">Creator / channel name</label>
              <input
                id="display_name"
                className="bento-input"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="e.g. Maya Kapoor"
                required
              />
            </div>
          )}

          {mode === "reset" ? (
            <div className="field">
              <label htmlFor="reset_token">Reset token</label>
              <input
                id="reset_token"
                className="bento-input"
                value={resetToken}
                onChange={(e) => setResetToken(e.target.value)}
                placeholder="Paste reset token from your email"
                required
              />
            </div>
          ) : (
            <div className="field">
              <label htmlFor="email">Email</label>
              <input
                id="email"
                type="email"
                className="bento-input"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="creator@studio.dev"
                required
              />
            </div>
          )}

          {mode !== "forgot" && (
            <div className="field">
              <label htmlFor="password">{mode === "reset" ? "New password" : "Password"}</label>
              <input
                id="password"
                type="password"
                className="bento-input"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                minLength={8}
                required
              />
            </div>
          )}

          <div className="actions" style={{ marginTop: 4 }}>
            <button type="submit" className="btn a" disabled={loading}>
              {loading
                ? "Please wait..."
                : mode === "signup"
                ? "Sign up & start onboarding"
                : mode === "forgot"
                ? "Send reset link"
                : mode === "reset"
                ? "Update password"
                : "Log in"}
            </button>
            {demoEnabled && mode !== "reset" && (
              <button type="button" className="btn" onClick={handleDemo} disabled={loading}>
                Demo workspace
              </button>
            )}
          </div>
        </form>

        <div className="between" style={{ paddingTop: 12, borderTop: "1px solid var(--line)", fontSize: "13px" }}>
          {mode === "login" ? (
            <>
              <Link to="/forgot-password" className="mute">
                Forgot password?
              </Link>
              <Link to="/signup" className="link">
                Need an account? Sign up
              </Link>
            </>
          ) : (
            <>
              <span />
              <Link to="/login" className="link">
                Already have an account? Log in
              </Link>
            </>
          )}
        </div>
      </section>
    </div>
  );
}
