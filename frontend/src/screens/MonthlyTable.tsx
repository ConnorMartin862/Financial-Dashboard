import type { MonthSummary } from "../api/types";
import { formatCurrency, formatPercent } from "../utils/format";

interface MonthlyTableProps {
  monthly: MonthSummary[];
}

export default function MonthlyTable({ monthly }: MonthlyTableProps) {
  return (
    <table className="monthly-table">
      <thead>
        <tr>
          <th>Month</th>
          <th className="monthly-table-num">Total</th>
          <th className="monthly-table-num">Vs. prior</th>
        </tr>
      </thead>
      <tbody>
        {monthly.map((row) => (
          <tr key={row.month}>
            <td>{row.month}</td>
            <td className="monthly-table-num">{formatCurrency(row.total)}</td>
            <td className="monthly-table-num">
              {row.deltaFromPrior === null ? (
                <span className="monthly-table-muted">—</span>
              ) : (
                <span
                  className={
                    row.deltaFromPrior > 0
                      ? "monthly-table-increase"
                      : "monthly-table-decrease"
                  }
                >
                  {formatPercent(row.deltaFromPrior)}
                </span>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}