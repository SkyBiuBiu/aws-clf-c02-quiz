import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  build: { outDir: 'dist', assetsDir: 'assets' },
  // 仅本地 dev 联调用；生产由 nginx 反代 /api → api:8000
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8099',
      '/health': 'http://127.0.0.1:8099',
    },
  },
})
