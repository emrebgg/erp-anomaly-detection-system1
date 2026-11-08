import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const target = env.API_TARGET || 'http://127.0.0.1:8780'
  return {
    base: '/',
    plugins: [react(), tailwindcss()],
    resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
    server: {
      host: '127.0.0.1',
      port: 5173,
      proxy: { '/api': { target, changeOrigin: false } },
    },
    build: {
      outDir: 'dist',
      emptyOutDir: true,
      assetsDir: 'assets',
      sourcemap: false,
      chunkSizeWarningLimit: 1600,
      assetsInlineLimit: (file: string) => (/mark\.svg$|\.webmanifest$/.test(file) ? false : undefined),
      rollupOptions: {
        output: {
          assetFileNames: (info: { names?: string[] }) => {
            const name = info.names?.[0] ?? ''
            return /^(mark\.svg|app\.webmanifest)$/.test(name) ? 'assets/[name][extname]' : 'assets/[name]-[hash][extname]'
          },
        },
      },
    },
    test: { environment: 'node', include: ['src/**/*.test.ts'] },
  }
})
