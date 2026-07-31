import type { Anomaly, SubscriptionCreep, CategoryTrend } from "../api/types";
import { formatCurrency } from "../utils/format";

interface InsightsPanelProps {
  anomalies: Anomaly[];
  subscriptions: SubscriptionCreep[];
  trends: CategoryTrend[];
  onSubscriptionClick?: (merchant: string) => void;
}

export default function InsightsPanel({
  anomalies,
  subscriptions,
  trends,
  onSubscriptionClick,
}: InsightsPanelProps) {
  return (
    <div className="insights-panel">
      <section className="insights-section">
        <h3 className="insights-section-title">Anomalies</h3>
        {anomalies.length === 0 ? (
          <p className="insights-empty">Nothing unusual detected.</p>
        ) : (
          <ul className="insights-list">
            {anomalies.map((a) => (
              <li key={a.transactionId} className="insights-item insights-item-warning">
                <div>
                  <p className="insights-item-title">{a.merchant}</p>
                  <p className="insights-item-sub">
                    {a.category} · {a.date}
                  </p>
                </div>
                <p className="insights-item-amount">{formatCurrency(a.amount)}</p>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="insights-section">
        <h3 className="insights-section-title">Subscriptions on the rise</h3>
        {subscriptions.length === 0 ? (
          <p className="insights-empty">No subscription price increases found.</p>
        ) : (
          <ul className="insights-list">
            {subscriptions.map((s) => (
              <li
                key={s.merchant}
                className={
                  "insights-item" + (onSubscriptionClick ? " insights-item-clickable" : "")
                }
                onClick={onSubscriptionClick ? () => onSubscriptionClick(s.merchant) : undefined}
              >
                <div>
                  <p className="insights-item-title">{s.merchant}</p>
                  <p className="insights-item-sub">
                    {formatCurrency(s.firstAmount)} ({s.firstDate}) →{" "}
                    {formatCurrency(s.latestAmount)} ({s.latestDate})
                  </p>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="insights-section">
        <h3 className="insights-section-title">Rising trends</h3>
        {trends.length === 0 ? (
          <p className="insights-empty">No categories rising 3+ months in a row.</p>
        ) : (
          <ul className="insights-list">
            {trends.map((t) => (
              <li key={t.category} className="insights-item">
                <p className="insights-item-title">{t.category}</p>
                <span
                  className={
                    t.actionability === "actionable"
                      ? "insights-badge insights-badge-actionable"
                      : "insights-badge insights-badge-informational"
                  }
                >
                  {t.actionability === "actionable" ? "Flexible" : "Fixed"}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}