import React, { useEffect, useMemo, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BarChart3, Bell, Flame, Menu, Settings, Sparkles, Sun, Moon, Wallet, X } from "lucide-react";
import { GlassDock, GlassFilter, type DockIcon } from "./ui/liquid-glass";
import { useApp } from "../context/AppContext";
import { apiClient } from "../lib/api";

function BrandMark() {
  return (
    <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true">
      <path d="M7 2h13l-5 18H2z" fill="var(--ac)" />
    </svg>
  );
}

export function AppShell() {
  const { creator, theme, toggleTheme, signOut } = useApp();
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const { data: unreadNotes } = useQuery({
    queryKey: ["notifications", "unread"],
    queryFn: () => apiClient.listNotifications(true),
    refetchInterval: 30000,
  });

  useEffect(() => {
    const streamUrl = apiClient.getStreamUrl();
    const es = new EventSource(streamUrl);
    es.addEventListener("topics_updated", () => {
      void queryClient.invalidateQueries({ queryKey: ["topics"] });
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
    });
    return () => {
      es.close();
    };
  }, [queryClient]);

  useEffect(() => {
    setMobileMenuOpen(false);
  }, [location.pathname]);

  const unreadCount = unreadNotes?.length || 0;
  const isCashActive =
    location.pathname.startsWith("/deals") ||
    location.pathname.startsWith("/brands") ||
    location.pathname.startsWith("/reports");
  const isTrendsActive =
    location.pathname.startsWith("/trends") || location.pathname.startsWith("/landscape");
  const isTopicsActive = location.pathname.startsWith("/topics");
  const isPerfActive = location.pathname.startsWith("/performance");
  const isAlertsActive = location.pathname.startsWith("/notifications");
  const isSettingsActive = location.pathname.startsWith("/profile");

  const isRunning = creator?.agent_status !== "paused";
  const displayName = creator?.display_name || "Creator";
  const avatarInitial = displayName.trim().charAt(0).toUpperCase() || "C";

  const dockIcons: DockIcon[] = useMemo(
    () => [
      { icon: <Sparkles size={18} />, alt: "Today", active: isTopicsActive, onClick: () => navigate("/topics") },
      { icon: <Wallet size={18} />, alt: "Cash & deals", active: isCashActive, onClick: () => navigate("/deals") },
      { icon: <Flame size={18} />, alt: "Trends", active: isTrendsActive, onClick: () => navigate("/trends") },
      { icon: <BarChart3 size={18} />, alt: "Performance", active: isPerfActive, onClick: () => navigate("/performance") },
      { icon: <Bell size={18} />, alt: "Alerts", active: isAlertsActive, onClick: () => navigate("/notifications") },
      { icon: <Settings size={18} />, alt: "Settings", active: isSettingsActive, onClick: () => navigate("/profile") },
    ],
    [isAlertsActive, isCashActive, isPerfActive, isSettingsActive, isTopicsActive, isTrendsActive, navigate]
  );

  return (
    <div className="studio-shell">
      <GlassFilter />

      {/* Desktop Liquid-Glass Sidebar */}
      <aside className="studio-sidebar">
        <NavLink to="/topics" className="brand" style={{ padding: "0 10px" }}>
          <BrandMark />
          <span>Creator Agent</span>
        </NavLink>

        <nav className="stack" style={{ gap: 4 }} aria-label="Main">
          <NavLink to="/topics" className={`studio-nav-link ${isTopicsActive ? "active" : ""}`}>
            <span>Today</span>
          </NavLink>
          <NavLink to="/deals" className={`studio-nav-link ${isCashActive ? "active" : ""}`}>
            <span>Cash &amp; deals</span>
          </NavLink>
          <NavLink to="/trends" className={`studio-nav-link ${isTrendsActive ? "active" : ""}`}>
            <span>Trends</span>
          </NavLink>
          <NavLink to="/performance" className={`studio-nav-link ${isPerfActive ? "active" : ""}`}>
            <span>Performance</span>
          </NavLink>
          <NavLink to="/notifications" className={`studio-nav-link ${isAlertsActive ? "active" : ""}`}>
            <span>Alerts</span>
            {unreadCount > 0 && <span className="badge-orchid">{unreadCount}</span>}
          </NavLink>
          <NavLink to="/profile" className={`studio-nav-link ${isSettingsActive ? "active" : ""}`}>
            <span>Settings</span>
          </NavLink>
        </nav>

        <div
          style={{
            marginTop: "auto",
            borderTop: "1px solid var(--line)",
            padding: "20px 10px 0",
            display: "flex",
            flexDirection: "column",
            gap: 14,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: "13.5px" }}>
            <span className={`dot ${isRunning ? "ok" : "wa"}`} style={{ marginRight: 2 }} aria-hidden="true" />
            <span>{isRunning ? "Agent running · 24/7" : "Agent paused"}</span>
          </div>

          <div className="between" style={{ gap: 8 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 10, minWidth: 0 }}>
              <span
                style={{
                  width: 36,
                  height: 36,
                  borderRadius: "50%",
                  background: "var(--fill)",
                  color: "var(--on)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontWeight: 600,
                  flexShrink: 0,
                }}
              >
                {avatarInitial}
              </span>
              <span style={{ fontSize: "14px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                {displayName}
              </span>
            </div>

            <button
              type="button"
              className="ghost"
              style={{ minHeight: 34, padding: "0 10px" }}
              onClick={toggleTheme}
              title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
              aria-label="Toggle light or dark theme"
            >
              {theme === "dark" ? <Sun size={14} /> : <Moon size={14} />}
            </button>
          </div>

          <button
            type="button"
            className="ghost"
            style={{ width: "100%" }}
            onClick={async () => {
              await signOut();
              navigate("/");
            }}
          >
            Sign out
          </button>
        </div>
      </aside>

      {/* Mobile Top Bar */}
      <header className="studio-mobile-bar">
        <NavLink to="/topics" className="brand">
          <BrandMark />
          <span>Creator Agent</span>
        </NavLink>

        <div className="row" style={{ gap: 8 }}>
          <NavLink to="/notifications" className="ghost" style={{ minHeight: 36, padding: "0 12px" }}>
            <Bell size={14} />
            {unreadCount > 0 && <span className="badge-orchid">{unreadCount}</span>}
          </NavLink>
          <button
            type="button"
            className="ghost"
            style={{ minHeight: 36, padding: "0 10px" }}
            onClick={toggleTheme}
            aria-label="Toggle theme"
          >
            {theme === "dark" ? <Sun size={14} /> : <Moon size={14} />}
          </button>
          <button
            type="button"
            className="ghost"
            style={{ minHeight: 36, padding: "0 10px" }}
            onClick={() => setMobileMenuOpen((v) => !v)}
            aria-label="Open menu"
          >
            {mobileMenuOpen ? <X size={16} /> : <Menu size={16} />}
          </button>
        </div>
      </header>

      {mobileMenuOpen && (
        <div className="glass-card" style={{ margin: "12px 16px 0", padding: 16 }}>
          <div className="stack" style={{ gap: 6 }}>
            <NavLink to="/topics" className={`studio-nav-link ${isTopicsActive ? "active" : ""}`}>
              Today
            </NavLink>
            <NavLink to="/deals" className={`studio-nav-link ${isCashActive ? "active" : ""}`}>
              Cash &amp; deals
            </NavLink>
            <NavLink to="/trends" className={`studio-nav-link ${isTrendsActive ? "active" : ""}`}>
              Trends
            </NavLink>
            <NavLink to="/performance" className={`studio-nav-link ${isPerfActive ? "active" : ""}`}>
              Performance
            </NavLink>
            <NavLink to="/notifications" className={`studio-nav-link ${isAlertsActive ? "active" : ""}`}>
              <span>Alerts</span>
              {unreadCount > 0 && <span className="badge-orchid">{unreadCount}</span>}
            </NavLink>
            <NavLink to="/profile" className={`studio-nav-link ${isSettingsActive ? "active" : ""}`}>
              Settings
            </NavLink>
            <button
              type="button"
              className="ghost"
              style={{ marginTop: 6 }}
              onClick={async () => {
                await signOut();
                navigate("/");
              }}
            >
              Sign out ({displayName})
            </button>
          </div>
        </div>
      )}

      {/* Main Content */}
      <main className="studio-main">
        <Outlet />
      </main>

      {/* Mobile Floating Liquid-Glass Dock */}
      <div className="md:hidden fixed bottom-3 left-1/2 -translate-x-1/2 z-40">
        <GlassDock icons={dockIcons} />
      </div>
    </div>
  );
}
