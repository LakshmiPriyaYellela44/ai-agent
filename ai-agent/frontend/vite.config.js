import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Get backend and frontend ports from environment variables
const backendPort = process.env.BACKEND_PORT || '8000'
const frontendPort = parseInt(process.env.FRONTEND_PORT) || 3000
const backendHost = process.env.BACKEND_URL || `http://127.0.0.1:${backendPort}`

// Log for debugging
console.log(`Frontend port: ${frontendPort}, Backend: ${backendHost}`)

export default defineConfig({
  plugins: [react()],
  server: {
    port: frontendPort,
    host: '127.0.0.1',
    proxy: {
      '/api': {
        target: backendHost,
        changeOrigin: true,
        secure: false,
        rewrite: (path) => path.replace(/^\/api/, '')
      }
    }
  }
})
