import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const backendTarget = env.BACKEND_PROXY_TARGET || 'http://127.0.0.1:8000'
  const apiBaseUrl = env.VITE_API_BASE_URL || '/api'

  if (
    mode === 'production' &&
    apiBaseUrl.startsWith('http://')
  ) {
    throw new Error('Production API URLs must use HTTPS')
  }

  return {
    plugins: [react()],
    server: {
      host: true,
      port: 5173,
      strictPort: true,
      proxy: {
        '/api': {
          target: backendTarget,
          changeOrigin: true,
        },
      },
    },
  }
})
