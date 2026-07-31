import { useEffect, useState } from "react";
import { getSummary, getInsights, ApiError } from "../api/client";
import type { SummaryResponse, InsightsResponse } from "../api/types";
import { formatCurrency, formatPercent } from "../utils/format";
import MonthlyTrendChart from "./MonthlyTrendChart";
import CategoryBreakdownChart from "./CategoryBreakdownChart";
import DrillDownModal from "./DrillDownModal";
import "./OverviewScreen.css";

export default function OverviewScreen() {
  const [summary, setSummary] = useState<SummaryResponse | null>(null);
  const [insights, setInsights] = useState<InsightsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const [summaryData, insightsData] = await Promise.all([
          getSummary(),
          getInsights(),
        ]);
        if (!cancelled) {
          setSummary(summaryData);
          setInsights(insightsData);
        }
      } catch (err) {
        if (cancelled) return;
        if (err instanceof ApiError) {
          setError(err.message);
        } else {
          setError("Couldn't reach the server. Check your connection and try again.");
        }
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, []);

  if (isLoading) {
    return (
      <div className="overview-screen">
        <p className="overview-status">Loading your overview…</p>
      </div>
    );
  }

  if (error || !summary || !insights) {
    return (
      <div className="overview-screen">
        <p className="overview-status overview-status-error" role="alert">
          {error ?? "Something went wrong loading your data."}
        </p>
      </div>
    );
  }

  const { fixed, flexible } = summary.elasticityBreakdown;
  const total = fixed + flexible;
  const fixedPercent = total > 0 ? (fixed / total) * 100 : 0;
  const flexiblePercent = total > 0 ? (flexible / total) * 100 : 0;

  const changeIsIncrease = (summary.percentChange ?? 0) > 0;

  return (
    <div className="overview-screen">
      <h1 className="overview-title">Overview</h1>

      <div className="overview-grid">
        <div className="overview-card">
          <p className="overview-card-label">Last 30 days</p>
          <p className="overview-card-value">
            {formatCurrency(summary.last30Days.total)}
          </p>
          <p className="overview-card-sub">
            {summary.last30Days.count} transaction
            {summary.last30Days.count === 1 ? "" : "s"}
          </p>
        </div>

        <div className="overview-card">
          <p className="overview-card-label">Vs. prior 30 days</p>
          {summary.percentChange === null ? (
            <p className="overview-card-value overview-card-value-muted">
              No prior data
            </p>
          ) : (
            <p
              className={
                "overview-card-value " +
                (changeIsIncrease ? "overview-value-warning" : "overview-value-accent")
              }
            >
              {formatPercent(summary.percentChange)}
            </p>
          )}
          <p className="overview-card-sub">
            {formatCurrency(summary.prior30Days.total)} prior period
          </p>
        </div>

        <div className="overview-card overview-card-anomaly">
          <p className="overview-card-label">Anomalies</p>
          <p className="overview-card-value overview-value-warning">
            {insights.anomalyCount}
          </p>
          <p className="overview-card-sub">
            {insights.anomalyCount === 0
              ? "Nothing unusual detected"
              : "Flagged for review"}
          </p>
        </div>

        <div className="overview-card">
          <p className="overview-card-label">Fixed vs. flexible</p>
          <div className="elasticity-bar" role="img" aria-label={`${fixedPercent.toFixed(0)}% fixed, ${flexiblePercent.toFixed(0)}% flexible`}>
            <div className="elasticity-bar-fixed" style={{ width: `${fixedPercent}%` }} />
            <div className="elasticity-bar-flexible" style={{ width: `${flexiblePercent}%` }} />
          </div>
          <p className="overview-card-sub">
            <span className="legend-dot legend-dot-fixed" /> Fixed{" "}
            {formatCurrency(fixed)} &nbsp;
            <span className="legend-dot legend-dot-flexible" /> Flexible{" "}
            {formatCurrency(flexible)}
          </p>
        </div>
      </div>

      <div className="overview-charts">
        <div className="chart-section">
          <h2 className="chart-section-title">Spending trend</h2>
          <MonthlyTrendChart monthly={summary.monthly} />
        </div>

        <div className="chart-section">
          <h2 className="chart-section-title">By category</h2>
          <CategoryBreakdownChart
            categoryBreakdown={summary.categoryBreakdown}
            onSliceClick={setSelectedCategory}
          />
        </div>
      </div>

      {selectedCategory && (
        <DrillDownModal
          filterType="category"
          filterValue={selectedCategory}
          onClose={() => setSelectedCategory(null)}
        />
      )}
    </div>
  );
}