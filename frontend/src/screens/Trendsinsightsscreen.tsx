import { useEffect, useState } from "react";
import { getSummary, getInsights, ApiError } from "../api/client";
import type { SummaryResponse, InsightsResponse } from "../api/types";
import MonthlyTable from "./MonthlyTable.tsx";
import InsightsPanel from "./InsightsPanel.tsx";
import DrillDownModal from "./DrillDownModal";
import "./Trendsinsightsscreen.css";

export default function TrendsInsightsScreen() {
  const [summary, setSummary] = useState<SummaryResponse | null>(null);
  const [insights, setInsights] = useState<InsightsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [selectedMerchant, setSelectedMerchant] = useState<string | null>(null);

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
      <div className="trends-screen">
        <p className="trends-status">Loading trends and insights…</p>
      </div>
    );
  }

  if (error || !summary || !insights) {
    return (
      <div className="trends-screen">
        <p className="trends-status trends-status-error" role="alert">
          {error ?? "Something went wrong loading your data."}
        </p>
      </div>
    );
  }

  return (
    <div className="trends-screen">
      <h1 className="trends-title">Trends and Insights</h1>

      <div className="trends-grid">
        <div className="trends-card">
          <h2 className="trends-card-title">Month by month</h2>
          <MonthlyTable monthly={summary.monthly} />
        </div>

        <div className="trends-card">
          <h2 className="trends-card-title">Insights</h2>
          <InsightsPanel
            anomalies={insights.anomalies}
            subscriptions={insights.subscriptions}
            trends={insights.trends}
            onSubscriptionClick={setSelectedMerchant}
          />
        </div>
      </div>

      {selectedMerchant && (
        <DrillDownModal
          filterType="merchant"
          filterValue={selectedMerchant}
          onClose={() => setSelectedMerchant(null)}
        />
      )}
    </div>
  );
}