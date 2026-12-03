// A short plain-language note at the top of a page: what you're looking at and what to do.
export default function Explainer({ children }) {
  return (
    <div className="mb-6 rounded-lg border border-indigo-100 bg-indigo-50 p-4 text-sm text-indigo-900">
      {children}
    </div>
  )
}
