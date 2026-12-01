# Frontend static host template

Publish the `dist/` directory produced by `npm run build`. Configure the build command as `npm ci && npm run build` and provide `SITE_URL` and `VITE_API_BASE_URL` at build time. If using a same-origin API proxy, replace `YOUR-BACKEND-HOST.example` in both `netlify.toml` and `vercel.json`; otherwise set `VITE_API_BASE_URL` to the backend's HTTPS `/api` URL.

These files describe equivalent `/api/*` proxy and SPA fallback rules. Replace template domains before deploy. The app needs no client-side secret; only public URLs belong in `VITE_*` values.
