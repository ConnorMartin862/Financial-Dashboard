import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import type { MonthSummary } from "../api/types";
import { formatCurrency } from "../utils/format";

interface MonthlyTrendChartProps {
  monthly: MonthSummary[];
}

export default function MonthlyTrendChart({ monthly }: MonthlyTrendChartProps) {
  return (
    <ResponsiveContainer width="100%" height={220}>
      <LineChart data={monthly} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="#e2e0da" vertical={false} />
        <XAxis
          dataKey="month"
          tick={{ fontSize: 12, fill: "#6b7069" }}
          axisLine={{ stroke: "#e2e0da" }}
          tickLine={false}
        />
        <YAxis
          tick={{ fontSize: 12, fill: "#6b7069" }}
          axisLine={false}
          tickLine={false}
          tickFormatter={(value: number) => `$${value}`}
          width={56}
        />
        <Tooltip
          formatter={(value) => formatCurrency(Number(value))}
          contentStyle={{
            fontSize: "0.85rem",
            borderRadius: 8,
            border: "1px solid #e2e0da",
          }}
        />
        <Line
          type="monotone"
          dataKey="total"
          stroke="#0f6e5d"
          strokeWidth={2.5}
          dot={{ r: 3 }}
          activeDot={{ r: 5 }}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}