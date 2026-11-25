import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'


const SERVICES = {
  registry: 'http://localhost:5001',
  monitoring: 'http://localhost:5002',
  insights: 'http://localhost:5003',
}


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
