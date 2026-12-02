import { NavLink, Outlet } from 'react-router-dom'
import { usingMocks, MODEL_ID } from '../api/client.js'

const links = [
  { to: '/board', label: 'Workflow Board', id: 'board' },
  { to: '/registry', label: 'Model Registry', id: 'registry' },
  { to: '/deployments', label: 'Deployments', id: 'deployments' },
  { to: '/monitoring', label: 'Monitoring & Insights', id: 'monitoring' },
]

export default function Layout() {
  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <aside className="shrink-0 border-b border-slate-200 bg-white p-4 md:w-60 md:border-b-0 md:border-r">
        <h1 className="text-lg font-bold">MLAA</h1>
        <p className="mb-4 text-xs text-slate-500">Model: <span className="font-mono">{MODEL_ID}</span></p>
        <nav className="flex gap-1 overflow-x-auto md:flex-col">
          {links.map((l) => (
            <NavLink
              key={l.to}
              to={l.to}
              data-testid={`nav-${l.id}`}
              className={({ isActive }) =>
                `whitespace-nowrap rounded-md px-3 py-2 text-sm ${isActive ? 'bg-indigo-50 font-medium text-indigo-700' : 'text-slate-600 hover:bg-slate-100'}`
              }
            >
              {l.label}
            </NavLink>
          ))}
        </nav>
        {import.meta.env.VITE_DEMO_MODE === 'true' && (
          <p data-testid="demo-mode" className="mt-4 rounded bg-amber-50 p-2 text-xs text-amber-800">Demo: synthetic models and metrics. Assistant uses a local summary.</p>
        )}
        {usingMocks && (
          <p data-testid="mock-mode" className="mt-4 rounded bg-amber-50 px-2 py-1 text-xs text-amber-700">Mock data mode</p>
        )}
      </aside>
      <main className="min-w-0 flex-1 p-4 md:p-6">
        <Outlet />
      </main>
    </div>
  )
}
