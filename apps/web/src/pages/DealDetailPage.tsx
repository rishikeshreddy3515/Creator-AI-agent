import React, { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Edit3, Plus, Trash2, X } from "lucide-react";
import type { DealStatus } from "@shared/index";
import { ErrorState, LoadingState } from "../components/States";
import { apiClient, formatCurrency } from "../lib/api";

export function DealDetailPage() {
  const { id } = useParams();
  const dealId = Number(id);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["deals", "detail", dealId],
    queryFn: () => apiClient.getDealDetail(dealId),
    enabled: Number.isFinite(dealId),
  });

  const [payAmount, setPayAmount] = useState("");
  const [payDate, setPayDate] = useState(new Date().toISOString().slice(0, 10));
  const [payMethod, setPayMethod] = useState("NEFT / Wire Transfer");
  const [payNotes, setPayNotes] = useState("");

  const [remAudience, setRemAudience] = useState<"creator" | "brand">("brand");
  const [remDate, setRemDate] = useState(new Date().toISOString().slice(0, 16));

  const [editOpen, setEditOpen] = useState(false);
  const [editTitle, setEditTitle] = useState("");
  const [editAgencyName, setEditAgencyName] = useState("");
  const [editAgencyNumber, setEditAgencyNumber] = useState("");
  const [editPrice, setEditPrice] = useState("");
  const [editGst, setEditGst] = useState("");
  const [editTerms, setEditTerms] = useState("");
  const [editInvoiceDate, setEditInvoiceDate] = useState("");
  const [editDueDate, setEditDueDate] = useState("");
  const [editNotes, setEditNotes] = useState("");

  const openEditModal = () => {
    if (!data) return;
    setEditTitle(data.title);
    setEditAgencyName(data.agency_name);
    setEditAgencyNumber(data.agency_number);
    setEditPrice(String(data.price_amount));
    setEditGst(String(data.gst_percent));
    setEditTerms(String(data.payment_terms_days));
    setEditInvoiceDate(data.invoice_date);
    setEditDueDate(data.due_date);
    setEditNotes(data.notes);
    setEditOpen(true);
  };

  const editDealMutation = useMutation({
    mutationFn: () =>
      apiClient.updateDeal(dealId, {
        title: editTitle,
        agency_name: editAgencyName,
        agency_number: editAgencyNumber,
        price_amount: Number(editPrice),
        gst_percent: Number(editGst),
        payment_terms_days: Number(editTerms),
        invoice_date: editInvoiceDate,
        due_date: editDueDate,
        notes: editNotes,
      }),
    onSuccess: () => {
      setEditOpen(false);
      void queryClient.invalidateQueries({ queryKey: ["deals"] });
      void queryClient.invalidateQueries({ queryKey: ["reports"] });
    },
  });

  const statusMutation = useMutation({
    mutationFn: (status: DealStatus) => apiClient.updateDeal(dealId, { status }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["deals"] });
      void queryClient.invalidateQueries({ queryKey: ["reports"] });
    },
  });

  const paymentMutation = useMutation({
    mutationFn: () =>
      apiClient.addPayment(dealId, {
        amount: Number(payAmount),
        received_at: payDate,
        method: payMethod,
        notes: payNotes,
      }),
    onSuccess: () => {
      setPayAmount("");
      setPayNotes("");
      void queryClient.invalidateQueries({ queryKey: ["deals"] });
      void queryClient.invalidateQueries({ queryKey: ["reports"] });
    },
  });

  const addReminderMutation = useMutation({
    mutationFn: () => {
      const existing = (data?.reminders || [])
        .filter((r) => !r.sent_at)
        .map((r) => ({
          audience: (r.audience === "brand" ? "brand" : "creator") as "creator" | "brand",
          kind: r.kind,
          remind_at: r.remind_at,
          channel: (r.channel === "in_app" ? "in_app" : "email") as "email" | "in_app",
        }));
      existing.push({
        audience: remAudience,
        kind: "custom",
        remind_at: new Date(remDate).toISOString(),
        channel: "email",
      });
      return apiClient.replaceDealReminders(dealId, existing);
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["deals", "detail", dealId] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: () => apiClient.deleteDeal(dealId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["deals"] });
      navigate("/deals");
    },
  });

  if (isLoading) return <LoadingState label="Loading brand deal..." />;
  if (error || !data) {
    return (
      <ErrorState
        message={error instanceof Error ? error.message : "Could not load deal"}
        onRetry={() => refetch()}
      />
    );
  }

  const remaining = Math.max(0, data.total_amount - data.paid_amount);

  return (
    <div className="stack" style={{ gap: 22 }}>
      <div className="between">
        <Link to="/deals" className="ghost">
          <ArrowLeft size={14} /> Back to Cash &amp; deals
        </Link>
        <div className="actions">
          <button type="button" className="ghost" onClick={openEditModal}>
            <Edit3 size={14} /> Edit deal
          </button>
          <select
            aria-label="Deal status"
            className="bento-select"
            style={{ width: "auto", borderRadius: 999 }}
            value={data.status}
            onChange={(e) => statusMutation.mutate(e.target.value as DealStatus)}
          >
            <option value="negotiating">negotiating</option>
            <option value="active">active</option>
            <option value="invoiced">invoiced</option>
            <option value="overdue">overdue</option>
            <option value="paid">paid</option>
            <option value="cancelled">cancelled</option>
          </select>
          <button
            type="button"
            className="btn-pill danger sm"
            onClick={() => {
              if (window.confirm("Delete this brand deal?")) deleteMutation.mutate();
            }}
          >
            <Trash2 size={13} /> Delete
          </button>
        </div>
      </div>

      <section className="hero">
        <div className="eyebrow ac">
          {data.brand.name} · {data.status} · Net {data.payment_terms_days} days
        </div>
        <div className="t">{data.title}</div>
        <p className="mute" style={{ margin: 0 }}>
          Invoice {data.invoice_date} · Due {data.due_date}
          {data.notes ? ` · ${data.notes}` : ""}
        </p>

        <div className="proof">
          <div>
            <div className="num">{formatCurrency(data.price_amount, data.currency)}</div>
            <div className="mute">Price</div>
          </div>
          <div>
            <div className="num">{formatCurrency(data.gst_amount, data.currency)}</div>
            <div className="mute">GST ({data.gst_percent}%)</div>
          </div>
          <div>
            <div className="num">{formatCurrency(remaining, data.currency)}</div>
            <div className="mute">Waiting to be paid</div>
          </div>
        </div>
      </section>

      <div className="grid-2">
        <section className="bento-card stack">
          <h2>Reminder schedule</h2>
          {data.reminders.length === 0 ? (
            <p className="mute" style={{ margin: 0 }}>No reminders scheduled.</p>
          ) : (
            <div>
              {data.reminders.map((r) => (
                <div
                  key={r.id}
                  className="between"
                  style={{ padding: "10px 0", borderTop: "1px solid var(--line)" }}
                >
                  <div>
                    <div style={{ fontWeight: 500 }}>
                      {r.audience} · {r.kind.replace(/_/g, " ")}
                    </div>
                    <div className="micro">{new Date(r.remind_at).toLocaleString()}</div>
                  </div>
                  <span className="status-pill">{r.sent_at ? "Sent" : "Scheduled"}</span>
                </div>
              ))}
            </div>
          )}

          <div style={{ paddingTop: 12, borderTop: "1px solid var(--line)" }} className="stack">
            <span className="eyebrow">Add custom email reminder</span>
            <div className="row">
              <select
                aria-label="Reminder audience"
                className="bento-select"
                style={{ flex: 1 }}
                value={remAudience}
                onChange={(e) => setRemAudience(e.target.value as "creator" | "brand")}
              >
                <option value="brand">To Brand ({data.brand.contact_email || data.brand.name})</option>
                <option value="creator">To Creator</option>
              </select>
              <input
                aria-label="Reminder timestamp"
                type="datetime-local"
                className="bento-input"
                style={{ flex: 1 }}
                value={remDate}
                onChange={(e) => setRemDate(e.target.value)}
              />
              <button
                type="button"
                className="btn a sm"
                disabled={addReminderMutation.isPending}
                onClick={() => addReminderMutation.mutate()}
              >
                <Plus size={13} /> Add
              </button>
            </div>
          </div>
        </section>

        <section className="bento-card stack">
          <h2>Payments ledger</h2>
          {data.payments.length === 0 ? (
            <p className="mute" style={{ margin: 0 }}>No payments recorded yet.</p>
          ) : (
            <div>
              {data.payments.map((p) => (
                <div
                  key={p.id}
                  className="between"
                  style={{ padding: "10px 0", borderTop: "1px solid var(--line)" }}
                >
                  <div>
                    <div style={{ fontWeight: 500 }}>{p.method}</div>
                    <div className="micro">
                      {p.received_at}
                      {p.notes ? ` · ${p.notes}` : ""}
                    </div>
                  </div>
                  <div className="num" style={{ fontSize: 20 }}>
                    {formatCurrency(p.amount, data.currency)}
                  </div>
                </div>
              ))}
            </div>
          )}

          <form
            style={{ paddingTop: 12, borderTop: "1px solid var(--line)" }}
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              paymentMutation.mutate();
            }}
          >
            <span className="eyebrow">Record payment received</span>
            <div className="grid-2">
              <div className="field">
                <label htmlFor="pay-amt">Amount ({data.currency})</label>
                <input
                  id="pay-amt"
                  type="number"
                  step="0.01"
                  className="bento-input"
                  placeholder={String(remaining || data.total_amount)}
                  value={payAmount}
                  onChange={(e) => setPayAmount(e.target.value)}
                  required
                />
              </div>
              <div className="field">
                <label htmlFor="pay-date">Received date</label>
                <input id="pay-date" type="date" className="bento-input" value={payDate} onChange={(e) => setPayDate(e.target.value)} required />
              </div>
            </div>
            <div className="grid-2">
              <div className="field">
                <label htmlFor="pay-method">Method</label>
                <input id="pay-method" className="bento-input" value={payMethod} onChange={(e) => setPayMethod(e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="pay-note">Reference</label>
                <input id="pay-note" className="bento-input" value={payNotes} onChange={(e) => setPayNotes(e.target.value)} />
              </div>
            </div>
            <button type="submit" className="btn a" disabled={paymentMutation.isPending}>
              {paymentMutation.isPending ? "Recording..." : "Add payment"}
            </button>
          </form>
        </section>
      </div>

      {editOpen && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <form
            className="modal-card stack"
            onSubmit={(e) => {
              e.preventDefault();
              editDealMutation.mutate();
            }}
          >
            <div className="between">
              <h3 className="serif">Edit brand deal</h3>
              <button type="button" className="ghost" style={{ minHeight: 34 }} onClick={() => setEditOpen(false)}>
                <X size={15} />
              </button>
            </div>
            <div className="field">
              <label htmlFor="ed-title">Title</label>
              <input id="ed-title" className="bento-input" value={editTitle} onChange={(e) => setEditTitle(e.target.value)} required />
            </div>
            <div className="grid-2">
              <div className="field">
                <label htmlFor="ed-ag">Agency name</label>
                <input id="ed-ag" className="bento-input" value={editAgencyName} onChange={(e) => setEditAgencyName(e.target.value)} />
              </div>
              <div className="field">
                <label htmlFor="ed-agnum">Agency number</label>
                <input id="ed-agnum" className="bento-input" value={editAgencyNumber} onChange={(e) => setEditAgencyNumber(e.target.value)} />
              </div>
            </div>
            <div className="grid-3">
              <div className="field">
                <label htmlFor="ed-price">Price ({data.currency})</label>
                <input id="ed-price" type="number" className="bento-input" value={editPrice} onChange={(e) => setEditPrice(e.target.value)} required />
              </div>
              <div className="field">
                <label htmlFor="ed-gst">GST %</label>
                <input id="ed-gst" type="number" step="0.5" className="bento-input" value={editGst} onChange={(e) => setEditGst(e.target.value)} required />
              </div>
              <div className="field">
                <label htmlFor="ed-terms">Terms (days)</label>
                <input id="ed-terms" type="number" className="bento-input" value={editTerms} onChange={(e) => setEditTerms(e.target.value)} required />
              </div>
            </div>
            <div className="grid-2">
              <div className="field">
                <label htmlFor="ed-inv">Invoice date</label>
                <input id="ed-inv" type="date" className="bento-input" value={editInvoiceDate} onChange={(e) => setEditInvoiceDate(e.target.value)} required />
              </div>
              <div className="field">
                <label htmlFor="ed-due">Due date</label>
                <input id="ed-due" type="date" className="bento-input" value={editDueDate} onChange={(e) => setEditDueDate(e.target.value)} required />
              </div>
            </div>
            <div className="field">
              <label htmlFor="ed-notes">Notes</label>
              <input id="ed-notes" className="bento-input" value={editNotes} onChange={(e) => setEditNotes(e.target.value)} />
            </div>
            {editDealMutation.isError && (
              <ErrorState
                message={editDealMutation.error instanceof Error ? editDealMutation.error.message : "Failed to update deal"}
              />
            )}
            <div className="between">
              <button type="button" className="btn" onClick={() => setEditOpen(false)}>
                Cancel
              </button>
              <button type="submit" className="btn a" disabled={editDealMutation.isPending}>
                {editDealMutation.isPending ? "Saving..." : "Save changes"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
