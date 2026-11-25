
export default function MetricsChart({ buckets, metric }) {
  if (!buckets?.length) {
    return <p data-testid="metrics-empty" className="text-sm text-slate-500">No {metric} data for this version yet.</p>
  }

  return (
    <div data-testid="metrics-chart" className="rounded-lg border border-dashed border-slate-300 bg-white p-4">
      <p className="mb-3 text-sm text-slate-500">
        Placeholder: D3 chart of <span className="font-mono">{metric}</span> goes here ({buckets.length} buckets).
      </p>
      <div className="max-h-64 overflow-auto">
        <table className="w-full text-left text-xs">
          <thead className="text-slate-500"><tr><th>Time</th><th>Mean</th><th>Count</th></tr></thead>
          <tbody>
            {buckets.map((b) => (
              <tr key={b.timestamp} className="border-t border-slate-100">
                <td>{new Date(b.timestamp).toLocaleTimeString()}</td>
                <td>{b.mean}</td>
                <td>{b.count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
