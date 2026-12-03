import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'


const SERVICES = {
  registry: process.env.REGISTRY_URL || 'http://127.0.0.1:5001',
  monitoring: process.env.MONITORING_URL || 'http://127.0.0.1:5002',
  insights: process.env.INSIGHTS_URL || 'http://127.0.0.1:5003',
}


const proxy = Object.fromEntries(
  Object.entries(SERVICES).map(([name, target]) => [
    `/api/${name}`,
    { target, changeOrigin: true, rewrite: (path) => path.replace(`/api/${name}`, '') },
  ]),
)

export default defineConfig({
  base: process.env.VITE_BASE_PATH || '/',
  plugins: [react(), tailwindcss()],
  server: { port: 5173, proxy },
})
