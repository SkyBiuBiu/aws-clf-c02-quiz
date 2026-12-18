import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  build: {
    outDir: 'dist', assetsDir: 'assets',
    chunkSizeWarningLimit: 900,
    // 拆分第三方库：Arco 体积大且很少变动，单独分包利于浏览器长缓存
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('node_modules/@arco-design')) return 'arco'
          if (id.includes('node_modules/vue') || id.includes('node_modules/vue-router')) return 'vue'
        },
      },
    },
  },
  // 仅本地 dev 联调用；生产由 nginx 反代 /api → api:8000
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8099',
      '/health': 'http://127.0.0.1:8099',
    },
  },
})
