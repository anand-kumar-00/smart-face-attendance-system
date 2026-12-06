import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import { readFile, writeFile } from 'node:fs/promises'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const backendTarget = env.BACKEND_PROXY_TARGET || 'http://127.0.0.1:8000'
  const liveApiUrl = 'http://localhost:8000/api'
  const apiBaseUrl = env.VITE_API_BASE_URL || (mode === 'live' ? liveApiUrl : '/api')
  const siteUrl = env.SITE_URL || ''

  if (
    mode === 'production' &&
    apiBaseUrl !== '/api'
  ) {
    throw new Error('Production builds must use the same-origin /api proxy for cookie authentication')
  }

  if (mode === 'live' && !/^https?:\/\//.test(apiBaseUrl)) {
    throw new Error('Live Server builds require an absolute VITE_API_BASE_URL so API calls reach FastAPI')
  }

  const siteMetadata = {
    name: 'site-metadata',
    async closeBundle() {
      if (mode !== 'production') return
      if (!/^https:\/\/[^/*?#]+$/.test(siteUrl)) {
        throw new Error('Production builds require SITE_URL as an HTTPS origin without a trailing slash')
      }
      for (const file of ['dist/sitemap.xml', 'dist/robots.txt']) {
        const current = await readFile(file, 'utf8')
        const replaced = current.replaceAll('__SITE_URL__', siteUrl)
        if (replaced.includes('__SITE_URL__') || replaced.includes('YOUR-PRODUCTION-DOMAIN.example')) {
          throw new Error(`Production metadata still contains a placeholder: ${file}`)
        }
        await writeFile(file, replaced)
      }
    },
  }

  return {
    plugins: [react(), siteMetadata],
    define: {
      'import.meta.env.VITE_API_BASE_URL': JSON.stringify(apiBaseUrl),
    },
    base: './',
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
