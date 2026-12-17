import React, { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, X } from "lucide-react";
import type { Deal, DealStatus } from "@shared/index";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { apiClient, formatCurrency } from "../lib/api";

function computeDuePreview(invoiceDateStr: string, termsDays: number): string {
  if (!invoiceDateStr) return "";
  const dt = new Date(`${invoiceDateStr}T00:00:00Z`);
  if (Number.isNaN(dt.getTime())) return "";
  dt.setUTCDate(dt.getUTCDate() + (Number(termsDays) || 0));
  return dt.toISOString().slice(0, 10);
}

export function DealsPage() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState("");
  const [modalOpen, setModalOpen] = useState(false);

  // Add deal form state
  const todayStr = new Date().toISOString().slice(0, 10);
  const [brandMode, setBrandMode] = useState<"existing" | "new">("existing");
  const [brandId, setBrandId] = useState<string>("");
  const [newBrandName, setNewBrandName] = useState("");
  const [newBrandEmail, setNewBrandEmail] = useState("");
  const [newBrandCategory, setNewBrandCategory] = useState("Creator SaaS");
  const [title, setTitle] = useState("");
  const [agencyName, setAgencyName] = useState("");
  const [agencyNumber, setAgencyNumber] = useState("");
  const [priceAmount, setPriceAmount] = useState("100000");
  const [currency, setCurrency] = useState("INR");
  const [gstPercent, setGstPercent] = useState("18");
  const [termsPreset, setTermsPreset] = useState<string>("40");
  const [customDays, setCustomDays] = useState("40");
  const [invoiceDate, setInvoiceDate] = useState(todayStr);
  const [dueDateOverride, setDueDateOverride] = useState("");
  const [dealStatus, setDealStatus] = useState<DealStatus>("invoiced");
  const [notes, setNotes] = useState("");

  const dealsQuery = useQuery({
    queryKey: ["deals", statusFilter],
    queryFn: () => apiClient.listDeals(statusFilter || undefined),
  });

  const allDealsQuery = useQuery({
    queryKey: ["deals", "all-summary"],
    queryFn: () => apiClient.listDeals(),
  });

  const brandsQuery = useQuery({
    queryKey: ["brands"],
    queryFn: () => apiClient.listBrands(),
  });

  const revenueQuery = useQuery({
    queryKey: ["reports", "revenue", "month"],
    queryFn: () => apiClient.getRevenueReport("month"),
  });

  const createDealMutation = useMutation({
    mutationFn: () => {
      const effectiveDays = termsPreset === "custom" ? Number(customDays) || 0 : Number(termsPreset) || 0;
      const computedDue = dueDateOverride || computeDuePreview(invoiceDate, effectiveDays);
      return apiClient.createDeal({
        brand_id: brandMode === "existing" && brandId ? Number(brandId) : undefined,
        new_brand:
          brandMode === "new"
            ? {
                name: newBrandName,
                contact_email: newBrandEmail,
                agency_name: agencyName,
                agency_number: agencyNumber,
                category: newBrandCategory,
              }
            : undefined,
        title,
        agency_name: agencyName,
        agency_number: agencyNumber,
        price_amount: Number(priceAmount),
        currency,
        gst_percent: Number(gstPercent),
        payment_terms_days: effectiveDays,
        invoice_date: invoiceDate,
        due_date: computedDue || undefined,
        status: dealStatus,
        notes,
      });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["deals"] });
      void queryClient.invalidateQueries({ queryKey: ["brands"] });
      void queryClient.invalidateQueries({ queryKey: ["reports"] });
      setModalOpen(false);
      setTitle("");
      setNotes("");
      setDueDateOverride("");
    },
  });

  const markPaidMutation = useMutation({
    mutationFn: (deal: Deal) =>
      apiClient.addPayment(deal.id, {
        amount: Math.max(0.01, deal.total_amount - deal.paid_amount),
        received_at: todayStr,
        method: "Bank Transfer",
        notes: "Marked paid from Cash & deals",
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["deals"] });
      void queryClient.invalidateQueries({ queryKey: ["reports"] });
    },
  });

  const sweepRemindersMutation = useMutation({
    mutationFn: () => apiClient.processRemindersNow(),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["deals"] });
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const deals = dealsQuery.data || [];
  const allDeals = allDealsQuery.data || deals;
  const brands = brandsQuery.data || [];
  const cur = allDeals[0]?.currency || "INR";

  const metrics = useMemo(() => {
    const active = allDeals.filter((d) => d.status !== "cancelled");
    const open = active.filter((d) => d.status !== "paid" && d.total_amount - d.paid_amount > 0);
    const waiting = open.reduce((s, d) => s + Math.max(0, d.total_amount - d.paid_amount), 0);
    const dueSoon = open
      .filter((d) => d.days_until_due >= 0 && d.days_until_due <= 7)
      .reduce((s, d) => s + Math.max(0, d.total_amount - d.paid_amount), 0);
    const overdue = open
      .filter((d) => d.status === "overdue" || d.days_until_due < 0)
      .reduce((s, d) => s + Math.max(0, d.total_amount - d.paid_amount), 0);
    const received = active.reduce((s, d) => s + d.paid_amount, 0);
    return { waiting, dueSoon, overdue, received };
  }, [allDeals]);

  const monthlyBars = useMemo(() => {
    const buckets = revenueQuery.data?.buckets || [];
    if (buckets.length === 0) {
      return [40, 55, 30, 70, 100, 85, 45, 25, 60, 75, 90, 65].map((pct) => ({ pct, label: "" }));
    }
    const maxR = Math.max(1, ...buckets.map((b) => b.revenue_total));
    return buckets.map((b) => ({
      pct: Math.max(10, Math.round((b.revenue_total / maxR) * 100)),
      label: `${b.label}: ${formatCurrency(b.revenue_total, cur)}`,
    }));
  }, [revenueQuery.data, cur]);

  const effectiveTermsDays = termsPreset === "custom" ? Number(customDays) || 0 : Number(termsPreset) || 0;
  const computedDue = dueDateOverride || computeDuePreview(invoiceDate, effectiveTermsDays);
  const priceNum = Number(priceAmount) || 0;
  const gstNum = Number(gstPercent) || 0;
  const gstAmtPreview = Math.round(priceNum * (gstNum / 100));
  const totalPreview = priceNum + gstAmtPreview;

  return (
    <div className="stack" style={{ gap: 24 }}>
      <header className="between" style={{ alignItems: "flex-end" }}>
        <div className="stack" style={{ gap: 4 }}>
          <div className="eyebrow">Cash &amp; brand deals</div>
          <h1>Cash &amp; deals</h1>
        </div>
        <div className="actions">
          <Link to="/brands" className="ghost">
            Brands ({brands.length})
          </Link>
          <Link to="/reports" className="ghost">
            Full reports
          </Link>
          <button
            type="button"
            className="btn a"
            onClick={() => {
              if (!brandId && brands.length > 0) setBrandId(String(brands[0].id));
              else if (brands.length === 0) setBrandMode("new");
              setModalOpen(true);
            }}
          >
            <Plus size={14} /> Add deal
          </button>
        </div>
      </header>

      <section
        className="lime-hero"
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          gap: 24,
          alignItems: "flex-end",
        }}
      >
        <div>
          <div style={{ fontSize: "14px", fontWeight: 600 }}>
            {metrics.waiting > 0 ? "Waiting to be paid" : "Everything is paid"}
          </div>
          <div
            className="num"
            style={{
              fontSize: "clamp(52px, 6vw, 84px)",
              lineHeight: 1.05,
              letterSpacing: "-0.04em",
              marginTop: 6,
            }}
          >
            {formatCurrency(metrics.waiting > 0 ? metrics.waiting : metrics.dueSoon, cur)}
          </div>
          <div style={{ fontSize: "14px", marginTop: 4 }}>
            {formatCurrency(metrics.dueSoon, cur)} due in the next 7 days
          </div>
        </div>

        <div style={{ display: "flex", gap: 40, flexWrap: "wrap" }}>
          <div>
            <div className="num" style={{ fontSize: 36 }}>
              {formatCurrency(metrics.overdue, cur)}
            </div>
            <div style={{ fontSize: "14px" }}>overdue</div>
          </div>
          <div>
            <div className="num" style={{ fontSize: 36 }}>
              {formatCurrency(metrics.received, cur)}
            </div>
            <div style={{ fontSize: "14px" }}>received</div>
          </div>
        </div>
      </section>

      <div className="layout" style={{ marginTop: 0 }}>
        <section className="glass-card stack" style={{ gap: 16 }}>
          <h2 style={{ margin: 0 }}>Deals by due date</h2>
          <div className="chips">
            {["", "invoiced", "overdue", "paid"].map((st) => (
              <button
                key={st || "all"}
                type="button"
                className="chip"
                aria-pressed={statusFilter === st}
                onClick={() => setStatusFilter(st)}
                style={{ textTransform: "capitalize" }}
              >
                {st || "All"}
              </button>
            ))}
          </div>

          {dealsQuery.isLoading ? (
            <LoadingState label="Loading brand deals..." />
          ) : dealsQuery.isError ? (
            <ErrorState
              message={dealsQuery.error instanceof Error ? dealsQuery.error.message : "Failed to load deals"}
              onRetry={() => dealsQuery.refetch()}
            />
          ) : deals.length === 0 ? (
            <EmptyState
              title="No deals in this view"
              description="Add a sponsorship deal to calculate GST, payment terms, and automated reminders."
              action={
                <button
                  type="button"
                  className="btn a"
                  onClick={() => {
                    if (!brandId && brands.length > 0) setBrandId(String(brands[0].id));
                    else if (brands.length === 0) setBrandMode("new");
                    setModalOpen(true);
                  }}
                >
                  Add first deal
                </button>
              }
            />
          ) : (
            <div className="cols">
              <table className="t">
                <thead>
                  <tr>
                    <th>Brand · agency no.</th>
                    <th>Price</th>
                    <th>GST</th>
                    <th>Terms</th>
                    <th>Due</th>
                    <th>Status</th>
                    <th>
                      <span style={{ position: "absolute", left: -9999 }}>Action</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {deals.map((d) => {
                    const isPaid = d.status === "paid" || d.paid_amount >= d.total_amount;
                    const dotCls = isPaid
                      ? "ok"
                      : d.days_until_due < 0 || d.status === "overdue"
                      ? "bd"
                      : d.days_until_due <= 7
                      ? "wa"
                      : "ok";
                    const statusLabel = isPaid
                      ? "Paid"
                      : d.days_until_due < 0
                      ? `${Math.abs(d.days_until_due)} days overdue`
                      : d.days_until_due <= 7
                      ? `Due in ${d.days_until_due} days`
                      : "On track";

                    return (
                      <tr key={d.id}>
                        <td>
                          <Link to={`/deals/${d.id}`} style={{ fontWeight: 500 }}>
                            {d.brand_name}
                          </Link>{" "}
                          <span className="mute">{d.agency_number || d.agency_name || "Direct"}</span>
                          <div className="micro">{d.title}</div>
                        </td>
                        <td>{formatCurrency(d.price_amount, d.currency)}</td>
                        <td className="mute">{formatCurrency(d.gst_amount, d.currency)}</td>
                        <td className="mute">{d.payment_terms_days} days</td>
                        <td className="mute">{d.due_date}</td>
                        <td>
                          <span className={`dot ${dotCls}`} />
                          {statusLabel}
                        </td>
                        <td>
                          {!isPaid ? (
                            <button
                              type="button"
                              className="chip"
                              style={{ minHeight: 34, padding: "0 14px", fontSize: "12.5px" }}
                              disabled={markPaidMutation.isPending}
                              onClick={() => markPaidMutation.mutate(d)}
                            >
                              Mark paid
                            </button>
                          ) : (
                            <Link to={`/deals/${d.id}`} className="link" style={{ fontSize: "13px" }}>
                              Details
                            </Link>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <aside className="side">
          <section className="stack" style={{ gap: 14 }}>
            <h2 style={{ margin: 0 }}>Reminders</h2>
            <p className="mute" style={{ margin: 0, fontSize: "13.5px" }}>
              You get an email 7 days and 1 day before each due date, and on the day. Brands get a polite note before
              and on due dates, then every 3 days while overdue.
            </p>
            <button
              type="button"
              className="ghost"
              disabled={sweepRemindersMutation.isPending}
              onClick={() => sweepRemindersMutation.mutate()}
            >
              {sweepRemindersMutation.isPending ? "Checking..." : "Run reminder check"}
            </button>
            {sweepRemindersMutation.isSuccess && (
              <div className="micro">
                Processed {sweepRemindersMutation.data.sent_reminders} reminder(s), flagged{" "}
                {sweepRemindersMutation.data.marked_overdue} overdue.
              </div>
            )}
          </section>

          <section className="stack" style={{ gap: 14 }}>
            <div className="between">
              <h2 style={{ margin: 0 }}>Revenue by month</h2>
              <Link to="/reports" className="link" style={{ fontSize: "12.5px" }}>
                Insights
              </Link>
            </div>
            <div className="rev" role="img" aria-label="Revenue by month">
              {monthlyBars.map((b, i) => {
                const bg = b.pct === 100 ? "var(--ac)" : b.pct < 35 ? "var(--bad)" : "var(--line)";
                return (
                  <div key={i} className="rev-col" title={b.label}>
                    <div
                      className="rev-bar"
                      style={{
                        height: `${b.pct}%`,
                        background: bg,
                        opacity: bg === "var(--line)" ? 1 : 0.9,
                      }}
                    />
                  </div>
                );
              })}
            </div>
            <div className="micro">
              Purple marks your peak month; coral highlights seasonal dips to plan around next year.
            </div>
          </section>
        </aside>
      </div>

      {modalOpen && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <form
            className="modal-card stack"
            onSubmit={(e) => {
              e.preventDefault();
              createDealMutation.mutate();
            }}
          >
            <div className="between">
              <h3 className="serif">New brand deal</h3>
              <button type="button" className="ghost" style={{ minHeight: 34 }} onClick={() => setModalOpen(false)}>
                <X size={15} />
              </button>
            </div>

            <div className="row" style={{ gap: 8 }}>
              <button
                type="button"
                className="chip"
                aria-pressed={brandMode === "existing"}
                onClick={() => setBrandMode("existing")}
                disabled={brands.length === 0}
              >
                Pick existing brand
              </button>
              <button
                type="button"
                className="chip"
                aria-pressed={brandMode === "new"}
                onClick={() => setBrandMode("new")}
              >
                + Add new brand
              </button>
            </div>

            {brandMode === "existing" ? (
              <div className="field">
                <label htmlFor="d-brand">Brand</label>
                <select id="d-brand" className="bento-select" value={brandId} onChange={(e) => setBrandId(e.target.value)} required>
                  {brands.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name} ({b.category})
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              <div className="grid-3">
                <div className="field">
                  <label htmlFor="nb-name">Brand name</label>
                  <input id="nb-name" className="bento-input" value={newBrandName} onChange={(e) => setNewBrandName(e.target.value)} required />
                </div>
                <div className="field">
                  <label htmlFor="nb-email">Billing email</label>
                  <input id="nb-email" type="email" className="bento-input" value={newBrandEmail} onChange={(e) => setNewBrandEmail(e.target.value)} />
                </div>
                <div className="field">
                  <label htmlFor="nb-cat">Category</label>
                  <input id="nb-cat" className="bento-input" value={newBrandCategory} onChange={(e) => setNewBrandCategory(e.target.value)} />
                </div>
              </div>
            )}

            <div className="field">
              <label htmlFor="d-title">Deal title / deliverable</label>
              <input
                id="d-title"
                className="bento-input"
                placeholder="e.g. Dedicated YouTube Integration + 2 Shorts"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                required
              />
            </div>

            <div className="grid-2">
              <div className="field">
                <label htmlFor="d-ag">Agency name</label>
                <input id="d-ag" className="bento-input" value={agencyName} onChange={(e) => setAgencyName(e.target.value)} placeholder="Direct or Agency" />
              </div>
              <div className="field">
                <label htmlFor="d-agnum">Agency contact number</label>
                <input id="d-agnum" className="bento-input" value={agencyNumber} onChange={(e) => setAgencyNumber(e.target.value)} placeholder="+91 ..." />
              </div>
            </div>

            <div className="grid-3">
              <div className="field">
                <label htmlFor="d-price">Price</label>
                <input id="d-price" type="number" min={1} className="bento-input" value={priceAmount} onChange={(e) => setPriceAmount(e.target.value)} required />
              </div>
              <div className="field">
                <label htmlFor="d-gst">GST %</label>
                <input id="d-gst" type="number" min={0} max={50} step="0.5" className="bento-input" value={gstPercent} onChange={(e) => setGstPercent(e.target.value)} required />
              </div>
              <div className="field">
                <label htmlFor="d-cur">Currency</label>
                <select id="d-cur" className="bento-select" value={currency} onChange={(e) => setCurrency(e.target.value)}>
                  <option value="INR">INR</option>
                  <option value="USD">USD</option>
                  <option value="EUR">EUR</option>
                </select>
              </div>
            </div>

            <div className="bento-card-subtle between">
              <span className="micro">Computed GST + Total</span>
              <span>
                GST {formatCurrency(gstAmtPreview, currency)} →{" "}
                <strong>{formatCurrency(totalPreview, currency)}</strong>
              </span>
            </div>

            <div className="grid-3">
              <div className="field">
                <label htmlFor="d-terms">Payment terms</label>
                <select id="d-terms" className="bento-select" value={termsPreset} onChange={(e) => setTermsPreset(e.target.value)}>
                  <option value="15">Net 15 days</option>
                  <option value="30">Net 30 days</option>
                  <option value="40">Net 40 days</option>
                  <option value="45">Net 45 days</option>
                  <option value="60">Net 60 days</option>
                  <option value="custom">Custom days...</option>
                </select>
              </div>
              {termsPreset === "custom" ? (
                <div className="field">
                  <label htmlFor="d-cdays">Custom days</label>
                  <input id="d-cdays" type="number" min={0} max={365} className="bento-input" value={customDays} onChange={(e) => setCustomDays(e.target.value)} />
                </div>
              ) : (
                <div className="field">
                  <label htmlFor="d-inv">Invoice date</label>
                  <input id="d-inv" type="date" className="bento-input" value={invoiceDate} onChange={(e) => setInvoiceDate(e.target.value)} required />
                </div>
              )}
              <div className="field">
                <label htmlFor="d-due">Due date</label>
                <input id="d-due" type="date" className="bento-input" value={computedDue} onChange={(e) => setDueDateOverride(e.target.value)} />
              </div>
            </div>

            {termsPreset === "custom" && (
              <div className="field">
                <label htmlFor="d-inv2">Invoice date</label>
                <input id="d-inv2" type="date" className="bento-input" value={invoiceDate} onChange={(e) => setInvoiceDate(e.target.value)} required />
              </div>
            )}

            <div className="grid-2">
              <div className="field">
                <label htmlFor="d-status">Initial status</label>
                <select id="d-status" className="bento-select" value={dealStatus} onChange={(e) => setDealStatus(e.target.value as DealStatus)}>
                  <option value="negotiating">negotiating</option>
                  <option value="active">active</option>
                  <option value="invoiced">invoiced</option>
                  <option value="paid">paid</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor="d-notes">Notes</label>
                <input id="d-notes" className="bento-input" value={notes} onChange={(e) => setNotes(e.target.value)} />
              </div>
            </div>

            {createDealMutation.isError && (
              <ErrorState
                message={
                  createDealMutation.error instanceof Error
                    ? createDealMutation.error.message
                    : "Failed to save deal"
                }
              />
            )}

            <div className="between">
              <button type="button" className="btn" onClick={() => setModalOpen(false)}>
                Cancel
              </button>
              <button type="submit" className="btn a" disabled={createDealMutation.isPending}>
                {createDealMutation.isPending ? "Saving..." : "Save deal & schedule reminders"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
