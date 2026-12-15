import { defineConfig } from 'vite'

const apiPort = process.env.CPLANT_API_PORT || '3000'

// https://vite.dev/config/
export default defineConfig({
  server: {
    host: '0.0.0.0',
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': { target: `http://127.0.0.1:${apiPort}`, changeOrigin: true, timeout: 660000, proxyTimeout: 660000 },
    },
  },
})
