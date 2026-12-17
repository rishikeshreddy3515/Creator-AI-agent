import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Moon, Sun } from "lucide-react";
import { ErrorState, LoadingState } from "../components/States";
import { useApp } from "../context/AppContext";
import { apiClient } from "../lib/api";

export function OnboardingPage() {
  const navigate = useNavigate();
  const { theme, toggleTheme, refreshCreator } = useApp();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["persona-questions"],
    queryFn: () => apiClient.getPersonaQuestions(),
  });

  const [stepIndex, setStepIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  useEffect(() => {
    if (data?.questions) {
      const initial: Record<string, string> = {};
      for (const q of data.questions) {
        if (q.current_answer) initial[q.key] = q.current_answer;
      }
      setAnswers((prev) => ({ ...initial, ...prev }));
    }
  }, [data]);

  if (isLoading) {
    return (
      <div className="wrap" style={{ maxWidth: 720 }}>
        <LoadingState label="Loading persona interview..." />
      </div>
    );
  }
  if (error || !data) {
    return (
      <div className="wrap" style={{ maxWidth: 720 }}>
        <ErrorState
          message={error instanceof Error ? error.message : "Failed to load onboarding questions"}
          onRetry={() => refetch()}
        />
      </div>
    );
  }

  const questions = data.questions;
  const isSummaryStep = stepIndex >= questions.length;
  const currentQ = questions[stepIndex];
  const progressPct = Math.round((Math.min(stepIndex + 1, questions.length + 1) / (questions.length + 1)) * 100);

  const toggleMultiOption = (key: string, opt: string) => {
    const existing = (answers[key] || "")
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const exists = existing.includes(opt);
    const next = exists ? existing.filter((x) => x !== opt) : [...existing, opt];
    setAnswers((prev) => ({ ...prev, [key]: next.join(", ") }));
  };

  const handleConfirmPersona = async () => {
    setSaving(true);
    setSubmitError(null);
    try {
      const payloadAnswers = questions.map((q) => ({
        question_key: q.key,
        answer_text: answers[q.key] || q.current_answer || "",
      }));
      await apiClient.submitPersonaAnswers({ answers: payloadAnswers, confirm: true });
      await refreshCreator();
      navigate("/topics");
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Could not save persona");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="wrap" style={{ maxWidth: 740 }}>
      <header className="ed-header">
        <Link to="/topics" className="brand">
          <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true">
            <path d="M7 2h13l-5 18H2z" fill="var(--ac)" />
          </svg>
          <span>Creator Agent</span>
        </Link>
        <button type="button" className="ghost" onClick={toggleTheme} aria-label="Toggle theme">
          {theme === "dark" ? <Sun size={14} /> : <Moon size={14} />}
        </button>
      </header>

      <div className="between" style={{ marginBottom: 8 }}>
        <span className="eyebrow ac">Persona setup</span>
        <span className="mute" style={{ fontSize: "12.5px" }}>
          {isSummaryStep ? "Review & confirm" : `Step ${stepIndex + 1} of ${questions.length}`}
        </span>
      </div>
      <div className="bar" style={{ marginBottom: 24 }}>
        <i style={{ width: `${progressPct}%` }} />
      </div>

      {!isSummaryStep && currentQ ? (
        <section className="hero stack">
          <div className="t">{currentQ.prompt}</div>
          <p className="mute" style={{ margin: 0 }}>
            {currentQ.helper}
          </p>

          {currentQ.input_type === "single_select" && (
            <div className="chips" style={{ margin: "6px 0" }}>
              {currentQ.options.map((opt) => (
                <button
                  key={opt}
                  type="button"
                  className="chip"
                  aria-pressed={(answers[currentQ.key] || "").toLowerCase() === opt.toLowerCase()}
                  onClick={() => setAnswers((p) => ({ ...p, [currentQ.key]: opt }))}
                  style={{ textTransform: "capitalize" }}
                >
                  {opt}
                </button>
              ))}
            </div>
          )}

          {(currentQ.input_type === "multi_select" || currentQ.input_type === "tags") && (
            <div className="stack">
              <div className="chips" style={{ margin: 0 }}>
                {currentQ.options.map((opt) => {
                  const selected = (answers[currentQ.key] || "")
                    .split(",")
                    .map((s) => s.trim().toLowerCase())
                    .includes(opt.toLowerCase());
                  return (
                    <button
                      key={opt}
                      type="button"
                      className="chip"
                      aria-pressed={selected}
                      onClick={() => toggleMultiOption(currentQ.key, opt)}
                    >
                      {opt}
                    </button>
                  );
                })}
              </div>
              <input
                className="bento-input"
                value={answers[currentQ.key] || ""}
                onChange={(e) => setAnswers((p) => ({ ...p, [currentQ.key]: e.target.value }))}
                placeholder="Type comma-separated values..."
              />
            </div>
          )}

          {currentQ.input_type === "text" && (
            <textarea
              className="bento-textarea"
              value={answers[currentQ.key] || ""}
              onChange={(e) => setAnswers((p) => ({ ...p, [currentQ.key]: e.target.value }))}
              placeholder="Write your answer..."
            />
          )}

          <div className="between" style={{ marginTop: 8 }}>
            <button
              type="button"
              className="btn"
              disabled={stepIndex === 0}
              onClick={() => setStepIndex((i) => Math.max(0, i - 1))}
            >
              Back
            </button>
            <button type="button" className="btn a" onClick={() => setStepIndex((i) => i + 1)}>
              {stepIndex + 1 === questions.length ? "Review summary" : "Next question"}
            </button>
          </div>
        </section>
      ) : (
        <section className="hero stack">
          <div className="t">Confirm your creator persona.</div>
          <p className="mute" style={{ margin: 0 }}>
            Edit any field directly below before confirming. Confirming triggers your first 6-day scan and Jev ranking.
          </p>

          {submitError && <ErrorState message={submitError} />}

          <div className="stack">
            {questions.map((q) => (
              <div key={q.key} className="field">
                <label htmlFor={`sum-${q.key}`}>{q.prompt}</label>
                <input
                  id={`sum-${q.key}`}
                  className="bento-input"
                  value={answers[q.key] || ""}
                  onChange={(e) => setAnswers((p) => ({ ...p, [q.key]: e.target.value }))}
                />
              </div>
            ))}
          </div>

          <div className="between" style={{ marginTop: 8 }}>
            <button type="button" className="btn" onClick={() => setStepIndex(questions.length - 1)}>
              Back to questions
            </button>
            <button type="button" className="btn a" onClick={handleConfirmPersona} disabled={saving}>
              {saving ? "Scoring topics..." : "Confirm & build Today"}
            </button>
          </div>
        </section>
      )}
    </div>
  );
}
