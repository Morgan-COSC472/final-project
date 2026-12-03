// Status values from the API mapped to plain words. The raw status still drives the color.
const styles = {
  active: 'bg-green-100 text-green-700',
  registered: 'bg-blue-100 text-blue-700',
  'previously deployed': 'bg-slate-100 text-slate-600',
  succeeded: 'bg-green-100 text-green-700',
  failed: 'bg-red-100 text-red-700',
}

const labels = {
  active: 'Live now',
  registered: 'Never deployed',
  'previously deployed': 'Was live before',
  succeeded: 'Succeeded',
  failed: 'Failed',
}

export default function StatusBadge({ status }) {
  return (
    <span
      title={status}
      className={`whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ${styles[status] ?? 'bg-slate-100 text-slate-600'}`}
    >
      {labels[status] ?? status}
    </span>
  )
}
