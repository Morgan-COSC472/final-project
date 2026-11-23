import { Routes, Route, Navigate } from 'react-router-dom'
import Layout from './components/Layout.jsx'
import WorkflowBoard from './pages/WorkflowBoard.jsx'
import Registry from './pages/Registry.jsx'
import Deployments from './pages/Deployments.jsx'
import Monitoring from './pages/Monitoring.jsx'

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Navigate to="/board" replace />} />
        <Route path="/board" element={<WorkflowBoard />} />
        <Route path="/registry" element={<Registry />} />
        <Route path="/deployments" element={<Deployments />} />
        {/* Owned by #4 (Monitoring & AI insights) */}
        <Route path="/monitoring" element={<Monitoring />} />
      </Route>
    </Routes>
  )
}
