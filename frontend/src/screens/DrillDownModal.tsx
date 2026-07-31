import { useEffect, useState } from "react";
import {
  getTransactionsByCategory,
  getTransactionsByMerchant,
  ApiError,
} from "../api/client";
import type { Transaction } from "../api/types";
import { formatCurrency } from "../utils/format";
import "./DrillDownModal.css";

interface DrillDownModalProps {
  filterType: "category" | "merchant";
  filterValue: string;
  onClose: () => void;
}

export default function DrillDownModal({
  filterType,
  filterValue,
  onClose,
}: DrillDownModalProps) {
  const [transactions, setTransactions] = useState<Transaction[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const result =
          filterType === "category"
            ? await getTransactionsByCategory(filterValue)
            : await getTransactionsByMerchant(filterValue);
        if (!cancelled) setTransactions(result.transactions);
      } catch (err) {
        if (cancelled) return;
        setError(
          err instanceof ApiError
            ? err.message
            : "Couldn't reach the server. Check your connection and try again."
        );
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, [filterType, filterValue]);

  return (
    <div className="drilldown-overlay" onClick={onClose}>
      <div
        className="drilldown-modal"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-label={`Transactions for ${filterValue}`}
      >
        <div className="drilldown-header">
          <h2 className="drilldown-title">{filterValue}</h2>
          <button className="drilldown-close" onClick={onClose} aria-label="Close">
            ×
          </button>
        </div>

        {error && (
          <p className="drilldown-error" role="alert">
            {error}
          </p>
        )}

        {!error && !transactions && (
          <p className="drilldown-status">Loading transactions…</p>
        )}

        {!error && transactions && transactions.length === 0 && (
          <p className="drilldown-status">No transactions found.</p>
        )}

        {!error && transactions && transactions.length > 0 && (
          <ul className="drilldown-list">
            {transactions
              .slice()
              .sort((a, b) => b.date.localeCompare(a.date))
              .map((t) => (
                <li key={t.id} className="drilldown-item">
                  <div>
                    <p className="drilldown-item-title">{t.title}</p>
                    <p className="drilldown-item-sub">
                      {t.merchant} · {t.date}
                      {t.isAnomaly && (
                        <span className="drilldown-flag"> · Flagged</span>
                      )}
                    </p>
                  </div>
                  <p className="drilldown-item-amount">
                    {formatCurrency(t.amount)}
                  </p>
                </li>
              ))}
          </ul>
        )}
      </div>
    </div>
  );
}