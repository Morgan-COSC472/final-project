export default function PageHeader({ title, subtitle, children }) {
  return (
    <div className="mb-6 flex flex-col items-start justify-between gap-4 lg:flex-row">
      <div>
        <h2 className="text-2xl font-semibold">{title}</h2>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {children}
    </div>
  )
}
