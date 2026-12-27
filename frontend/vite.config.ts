import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  // The backend accepts only http://localhost:5173, so never use another port.
  server: {
    port: 5173,
    strictPort: true,
    // Read a changed file only when its size has been stable for 300 ms. Without
    // this, Vite can keep a half-written file, and the page stays blank.
    watch: { awaitWriteFinish: { stabilityThreshold: 300, pollInterval: 50 } },
  },
})
