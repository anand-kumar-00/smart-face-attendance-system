# Frontend static host template

Publish the `dist/` directory produced by `npm run build`. Configure the build command as `npm ci && npm run build` and provide `SITE_URL` and `VITE_API_BASE_URL` at build time. The supplied Netlify and Vercel proxy rules target the current Render backend. Keep `VITE_API_BASE_URL=/api` when using either proxy; for direct API access, set it to the backend's HTTPS `/api` URL.

These files describe equivalent `/api/*` proxy and SPA fallback rules. Replace template domains before deploy. The app needs no client-side secret; only public URLs belong in `VITE_*` values.
