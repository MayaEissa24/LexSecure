import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  // The backend accepts only http://localhost:5173, so never use another port.
  server: { port: 5173, strictPort: true },
})
