import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '.', '')
  return {
    plugins: [react()],
    server: {
      port: 5173,
      strictPort: true,
      // The browser talks to one origin, and Vite forwards API calls to FastAPI.
      proxy: { '/api': env.BACKEND_URL || 'http://127.0.0.1:8000' },
    },
  }
})
