import React from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { apiClient, formatRelativeTime } from "../lib/api";

export function NotificationsPage() {
  const queryClient = useQueryClient();

  const notesQuery = useQuery({
    queryKey: ["notifications", "all"],
    queryFn: () => apiClient.listNotifications(false),
  });

  const markReadMutation = useMutation({
    mutationFn: (id: number) => apiClient.markNotificationRead(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const markAllMutation = useMutation({
    mutationFn: () => apiClient.markAllNotificationsRead(),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const items = notesQuery.data || [];

  return (
    <div className="stack" style={{ gap: 24 }}>
      <header className="between" style={{ alignItems: "flex-end" }}>
        <div className="stack" style={{ gap: 4 }}>
          <div className="eyebrow">Reminders &amp; agent events</div>
          <h1>Notifications</h1>
        </div>
        {items.some((n) => !n.read_at) && (
          <button
            type="button"
            className="ghost"
            disabled={markAllMutation.isPending}
            onClick={() => markAllMutation.mutate()}
          >
            Mark all read
          </button>
        )}
      </header>

      {notesQuery.isLoading ? (
        <LoadingState label="Loading notifications..." />
      ) : notesQuery.isError ? (
        <ErrorState
          message={notesQuery.error instanceof Error ? notesQuery.error.message : "Failed to load notifications"}
          onRetry={() => notesQuery.refetch()}
        />
      ) : items.length === 0 ? (
        <section className="glass-card" style={{ maxWidth: 960 }}>
          <EmptyState
            title="You're all caught up"
            description="New Jev topic batches and brand deal payment reminders will appear here."
          />
        </section>
      ) : (
        <section className="glass-card" style={{ maxWidth: 960, padding: "10px 28px" }}>
          {items.map((n, idx) => {
            const isUrgent = n.kind.includes("overdue") || n.kind.includes("budget");
            return (
              <div
                key={n.id}
                className="alert-row"
                style={{
                  borderTop: idx === 0 ? "0" : "1px solid var(--line)",
                  opacity: n.read_at ? 0.62 : 1,
                }}
              >
                <span
                  aria-hidden="true"
                  style={{
                    width: 8,
                    height: 8,
                    borderRadius: "50%",
                    flexShrink: 0,
                    background: n.read_at
                      ? "var(--line)"
                      : isUrgent
                      ? "var(--bad)"
                      : "var(--fill)",
                  }}
                />
                <div style={{ flex: "1 1 260px" }}>
                  <div style={{ fontWeight: 500 }}>
                    {n.title}{" "}
                    <span className="micro">· {formatRelativeTime(n.created_at)}</span>
                  </div>
                  <div className="mute" style={{ fontSize: "14px", marginTop: 2 }}>
                    {n.body}
                  </div>
                </div>

                <div className="actions">
                  <Link to={n.link || "/topics"} className="link" style={{ padding: "8px 6px", fontSize: "14px" }}>
                    Open
                  </Link>
                  {!n.read_at && (
                    <button
                      type="button"
                      className="ghost"
                      style={{ minHeight: 38 }}
                      disabled={markReadMutation.isPending}
                      onClick={() => markReadMutation.mutate(n.id)}
                    >
                      Mark read
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </section>
      )}
    </div>
  );
}
