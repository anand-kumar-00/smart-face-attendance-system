# Frontend static host template

Publish the `dist/` directory produced by `npm run build`. Configure the build command as `npm ci && npm run build` and provide `SITE_URL` and `VITE_API_BASE_URL` at build time. The supplied Netlify and Vercel proxy rules target `https://smart-face-attendance-system-nn4c.onrender.com`. Keep `VITE_API_BASE_URL=/api` when using either proxy; for direct API access, set it to `https://smart-face-attendance-system-nn4c.onrender.com/api`.

These files describe equivalent `/api/*` proxy and SPA fallback rules. Replace template domains before deploy. The app needs no client-side secret; only public URLs belong in `VITE_*` values.
