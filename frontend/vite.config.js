import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Local ports for the three Flask services. PLACEHOLDERS: agree on real ports with the team
// (docs/team-workflow.md step 1) and change them here.
const SERVICES = {
  registry: 'http://localhost:5001',
  monitoring: 'http://localhost:5002',
  insights: 'http://localhost:5003',
}

// /api/registry/models/... -> http://localhost:5001/models/...
// The proxy lets the browser call one origin during development, so there are no CORS issues.
const proxy = Object.fromEntries(
  Object.entries(SERVICES).map(([name, target]) => [
    `/api/${name}`,
    { target, changeOrigin: true, rewrite: (path) => path.replace(`/api/${name}`, '') },
  ]),
)

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { port: 5173, proxy },
})
