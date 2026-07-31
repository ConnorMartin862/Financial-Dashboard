import { PieChart, Pie, Cell, Tooltip, Legend, ResponsiveContainer } from "recharts";
import type { CategoryTotal } from "../api/types";
import { formatCurrency } from "../utils/format";
import { colorForIndex } from "../utils/colors";

interface CategoryBreakdownChartProps {
  categoryBreakdown: CategoryTotal[];
  onSliceClick?: (category: string) => void;
}

export default function CategoryBreakdownChart({
  categoryBreakdown,
  onSliceClick,
}: CategoryBreakdownChartProps) {
  return (
    <ResponsiveContainer width="100%" height={260}>
      <PieChart>
        <Pie
          data={categoryBreakdown}
          dataKey="total"
          nameKey="category"
          innerRadius={55}
          outerRadius={90}
          paddingAngle={2}
          onClick={
            onSliceClick
              ? (entry) => onSliceClick((entry as unknown as CategoryTotal).category)
              : undefined
          }
          style={onSliceClick ? { cursor: "pointer" } : undefined}
        >
          {categoryBreakdown.map((entry, index) => (
            <Cell key={entry.category} fill={colorForIndex(index)} />
          ))}
        </Pie>
        <Tooltip formatter={(value) => formatCurrency(Number(value))} />
        <Legend
          layout="vertical"
          align="right"
          verticalAlign="middle"
          wrapperStyle={{ fontSize: "0.8rem" }}
        />
      </PieChart>
    </ResponsiveContainer>
  );
}