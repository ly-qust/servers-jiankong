import { fileURLToPath, URL } from 'node:url'
import vue from '@vitejs/plugin-vue'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const configuredPort = Number(env.VITE_DEV_PORT || 5173)

  return {
    plugins: [vue()],
    resolve: {
      alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
    },
    server: {
      host: env.VITE_DEV_HOST || '0.0.0.0',
      port: Number.isInteger(configuredPort) && configuredPort > 0 ? configuredPort : 5173,
      strictPort: true,
      proxy: {
        '/api': {
          target: env.VITE_PROXY_TARGET || 'http://127.0.0.1:8000',
          changeOrigin: true,
          ws: true,
        },
      },
    },
    build: {
      target: 'es2020',
      sourcemap: false,
      chunkSizeWarningLimit: 900,
      rolldownOptions: {
        output: {
          manualChunks(id) {
            if (id.includes('/node_modules/element-plus/')) return 'element'
            if (/[\\/]node_modules[\\/](vue|pinia|vue-router)[\\/]/.test(id)) return 'framework'
            return undefined
          },
        },
      },
    },
  }
})
