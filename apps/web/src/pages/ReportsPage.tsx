import React, { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, Download } from "lucide-react";
import { EmptyState, ErrorState, LoadingState } from "../components/States";
import { SoftBarChart } from "../components/ui";
import { apiClient, formatCurrency } from "../lib/api";

export function ReportsPage() {
  const [period, setPeriod] = useState<"month" | "quarter" | "year">("month");
  const [exporting, setExporting] = useState(false);

  const repQuery = useQuery({
    queryKey: ["reports", "revenue", period],
    queryFn: () => apiClient.getRevenueReport(period),
  });

  const insQuery = useQuery({
    queryKey: ["reports", "insights"],
    queryFn: () => apiClient.getRevenueInsights(),
  });

  const handleExport = async () => {
    setExporting(true);
    try {
      const csv = await apiClient.downloadCsv("/api/v1/reports/export.csv");
      const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "brand_deals_revenue.csv";
      a.click();
      URL.revokeObjectURL(url);
    } finally {
      setExporting(false);
    }
  };

  const chartData = useMemo(() => {
    const buckets = repQuery.data?.buckets || [];
    return buckets.map((b) => ({
      label: b.label,
      primary: b.revenue_total,
      secondary: b.gst_total,
    }));
  }, [repQuery.data]);

  if (repQuery.isLoading || insQuery.isLoading) return <LoadingState label="Analyzing deal revenue..." />;
  if (repQuery.isError || !repQuery.data) {
    return (
      <ErrorState
        message={repQuery.error instanceof Error ? repQuery.error.message : "Failed to load revenue report"}
        onRetry={() => repQuery.refetch()}
      />
    );
  }

  const report = repQuery.data;
  const insights = insQuery.data;

  return (
    <div className="stack" style={{ gap: 22 }}>
      <div className="between">
        <div>
          <div className="eyebrow">Revenue planning</div>
          <h1>Best months, drivers, and dips.</h1>
        </div>
        <div className="actions">
          <Link to="/deals" className="ghost">
            <ArrowLeft size={14} /> Cash &amp; deals
          </Link>
          <button type="button" className="btn a" onClick={handleExport} disabled={exporting}>
            <Download size={14} /> {exporting ? "Exporting..." : "Export CSV"}
          </button>
        </div>
      </div>

      <div className="proofrow">
        <div>
          <div className="num">{formatCurrency(report.total_revenue, report.currency)}</div>
          <div className="mute">total billed (incl. GST)</div>
        </div>
        <div>
          <div className="num">{formatCurrency(report.collected_revenue, report.currency)}</div>
          <div className="mute">cash received</div>
        </div>
        <div>
          <div className="num">{formatCurrency(report.outstanding_revenue, report.currency)}</div>
          <div className="mute">open receivables</div>
        </div>
      </div>

      <div className="chips" style={{ margin: 0 }}>
        {(["month", "quarter", "year"] as const).map((p) => (
          <button
            key={p}
            type="button"
            className="chip"
            aria-pressed={period === p}
            onClick={() => setPeriod(p)}
            style={{ textTransform: "capitalize" }}
          >
            By {p}
          </button>
        ))}
      </div>

      {report.buckets.length === 0 ? (
        <EmptyState
          title="No deal revenue data yet"
          description="Add brand deals with invoice dates to generate monthly, quarterly, and year-ahead planning insights."
        />
      ) : (
        <section className="bento-card stack">
          <h2>Revenue by {period}</h2>
          <SoftBarChart data={chartData} primaryLabel="Total revenue (incl. GST)" height={180} />
        </section>
      )}

      {insights && (
        <div className="grid-2">
          <section className="bento-card stack">
            <h2>Best periods &amp; drivers</h2>
            <div className="proofrow" style={{ margin: "6px 0" }}>
              <div>
                <div className="num" style={{ fontSize: 26 }}>
                  {insights.best_month ? insights.best_month.label : "—"}
                </div>
                <div className="mute">
                  Best month{" "}
                  {insights.best_month ? `(${formatCurrency(insights.best_month.revenue_total, report.currency)})` : ""}
                </div>
              </div>
              <div>
                <div className="num" style={{ fontSize: 26 }}>
                  {insights.best_quarter ? insights.best_quarter.label : "—"}
                </div>
                <div className="mute">
                  Best quarter{" "}
                  {insights.best_quarter
                    ? `(${formatCurrency(insights.best_quarter.revenue_total, report.currency)})`
                    : ""}
                </div>
              </div>
            </div>

            {insights.top_drivers.length > 0 && (
              <div className="cols">
                <table className="ed-table" style={{ minWidth: 380 }}>
                  <thead>
                    <tr>
                      <th>Brand</th>
                      <th>Category</th>
                      <th>Deals</th>
                      <th>Revenue</th>
                    </tr>
                  </thead>
                  <tbody>
                    {insights.top_drivers.map((drv) => (
                      <tr key={drv.brand}>
                        <td style={{ fontWeight: 500 }}>{drv.brand}</td>
                        <td className="mute">{drv.category}</td>
                        <td>{drv.deals}</td>
                        <td>{formatCurrency(drv.revenue, report.currency)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="bento-card stack">
            <h2>Dips &amp; next-year planning</h2>
            <p style={{ margin: 0 }}>{insights.outlook_summary}</p>
            <ul style={{ margin: 0, paddingLeft: 18 }} className="stack">
              {insights.dips_and_planning.map((note, idx) => (
                <li key={idx} className="mute">
                  {note}
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </div>
  );
}
