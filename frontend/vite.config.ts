import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Electron loads the production build from file://, so every asset URL must be relative.
export default defineConfig({
  base: './',
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
  },
  preview: {
    host: '127.0.0.1',
    port: 4173,
    strictPort: true,
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
    target: 'chrome110',
  },
});
