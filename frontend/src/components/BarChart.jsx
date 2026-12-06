// Bar chart for tool results that include chart data
// (analyze_data with group_by, top_risk_employees)
// Plain divs, no chart library, so nothing new to install
// Props: chart = { title, unit, data: [{ label, value }] }
export default function BarChart({ chart }) {
  const data = chart?.data || [];
  if (data.length === 0) return null;

  // Longest bar = largest value
  const max = Math.max(...data.map((d) => d.value), 0) || 1;
  // Same number of decimals on every bar: 1 for %, 2 for USD, none for counts
  const digits = chart.unit === "%" ? 1 : chart.unit === "USD" ? 2 : 0;
  const format = (v) => {
    const text = v.toLocaleString(undefined, {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
    // "%" sits next to the number, other units after a space
    return chart.unit === "%" ? `${text}%` : `${text}${chart.unit ? ` ${chart.unit}` : ""}`;
  };

  return (
    <figure className="not-prose my-3 rounded-xl border border-gray-200 p-4">
      <figcaption className="text-sm font-medium text-gray-700 mb-3">{chart.title}</figcaption>

      <div className="space-y-2">
        {data.map((d) => (
          <div key={d.label} className="flex items-center gap-3 text-sm">
            {/* Label column: fixed width so the bars line up */}
            <div className="w-56 shrink-0 truncate text-gray-600" title={d.label}>
              {d.label}
            </div>
            {/* Bar, then its value */}
            <div className="flex-1 flex items-center gap-2 min-w-0">
              <div
                className="h-4 rounded bg-gray-800"
                style={{ width: `${(Math.max(d.value, 0) / max) * 100}%`, minWidth: "2px" }}
              />
              <span className="shrink-0 text-xs text-gray-500">{format(d.value)}</span>
            </div>
          </div>
        ))}
      </div>
    </figure>
  );
}
