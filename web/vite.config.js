// Settings for Vite, the tool that runs the React app on your computer.
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      // The page asks for /api/chat, and Vite passes it on to FastAPI as /chat.
      // The browser sees only one address, so we need no CORS settings.
      '/api': {
        target: 'http://127.0.0.1:8000',
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
