import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// API (FastAPI, default :8000) and local images are proxied in dev.
// Point to another API with MEMEGRAPH_API=http://127.0.0.1:8001 npm run dev
const api = process.env.MEMEGRAPH_API || 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': api, '/images': api } },
})
