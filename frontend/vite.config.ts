import { defineConfig } from 'vite';

const sharedSecurityHeaders = {
  'X-Content-Type-Options': 'nosniff',
  'X-Frame-Options': 'DENY',
  'Referrer-Policy': 'strict-origin-when-cross-origin',
  'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
};

export default defineConfig({
  envPrefix: 'VITE_',
  server: {
    host: 'localhost',
    port: 5173,
    headers: {
      ...sharedSecurityHeaders,
      'Content-Security-Policy': "default-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; object-src 'none'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self' ws://localhost:5173" + (process.env.SCHOOL_DEMO_API_TARGET ? " ws://localhost:5181" : ""),
    },
    proxy: {
      '/api': {
        target: process.env.SCHOOL_DEMO_API_TARGET || 'http://127.0.0.1:8000',
      },
    },
  },
  preview: {
    headers: {
      ...sharedSecurityHeaders,
      'Content-Security-Policy': "default-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; object-src 'none'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'",
    },
  },
});
