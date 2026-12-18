import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Summary } from "../types";

interface StatusChartProps {
  summary: Summary;
}

export function StatusChart({ summary }: StatusChartProps) {
  const data = [
    { name: "通過", value: summary.passed, fill: "#16a34a" },
    { name: "失敗", value: summary.failed, fill: "#dc2626" },
    { name: "未測", value: summary.notRun, fill: "#d97706" },
  ];

  return (
    <div className="chart-wrap" data-testid="status-chart">
      <ResponsiveContainer width="100%" height={240}>
        <BarChart data={data} margin={{ top: 12, right: 12, left: -12, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e2e8f0" />
          <XAxis dataKey="name" tickLine={false} axisLine={false} tick={{ fill: "#475569", fontSize: 12 }} />
          <YAxis allowDecimals={false} tickLine={false} axisLine={false} tick={{ fill: "#64748b", fontSize: 12 }} />
          <Tooltip
            cursor={{ fill: "rgba(148,163,184,0.12)" }}
            contentStyle={{ borderRadius: 10, border: "1px solid #e2e8f0", fontSize: 12 }}
            formatter={(value: number) => [`${value} 件`, "測案數"]}
          />
          <Bar dataKey="value" radius={[8, 8, 0, 0]} maxBarSize={64}>
            {data.map((entry) => (
              <Cell key={entry.name} fill={entry.fill} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
