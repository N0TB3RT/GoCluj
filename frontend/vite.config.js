import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '.', '')
  const proxy = {
    '/api': {
      target: env.API_PROXY_TARGET || 'http://localhost:8000',
      changeOrigin: true,
    },
  }
  return {
    plugins: [react(), tailwindcss()],
    server: {
      host: true,
      port: 3000,
      proxy,
      // Polling (the bind mount sends no file events) stats every watched file in a loop; check
      // folders full of throwaway files would keep Node's thread pool busy and slow the /api proxy.
      watch: { usePolling: true, ignored: ['**/.taste-skill/**', '**/shots/**', '**/dist/**'] },
    },
    preview: { proxy },
  }
})
