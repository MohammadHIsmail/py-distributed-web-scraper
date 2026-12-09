import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  // In dev, /api goes to the FastAPI server with the prefix removed, as nginx does in production.
  server: {
    proxy: {
      '/api': { target: 'http://localhost:8000', rewrite: (p) => p.replace(/^[/]api/, '') },
    },
  },
  test: {
    // jsdom gives the tests a fake browser DOM, so components can render without a real browser.
    environment: 'jsdom',
    setupFiles: './src/test/setup.ts',
    include: ['src/**/*.test.{ts,tsx}'],
    // Tests call this fake base URL; msw intercepts it, so no real server is needed.
    env: { VITE_API_BASE: 'http://localhost/api' },
  },
})
