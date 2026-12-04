import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/auth': {
        target: process.env.NETPULSE_API_TARGET ?? 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/devices': {
        target: process.env.NETPULSE_API_TARGET ?? 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/analytics': {
        target: process.env.NETPULSE_API_TARGET ?? 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
});