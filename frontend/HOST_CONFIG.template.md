# Frontend static host template

Publish the `dist/` directory produced by `npm run build`. Configure the build command as `npm ci && npm run build` and provide `SITE_URL` and `VITE_API_BASE_URL=/api` at build time. The supplied Netlify and Vercel proxy rules target the verified Render service at `https://smart-face-attendance-system-9uuj.onrender.com`. Its health endpoint currently reports MongoDB connected, but `/api/auth/csrf` returns 404; deploy the current backend before expecting login to work. Update both proxy targets if the backend host changes. Production builds require the same-origin `/api` proxy so browser cookie authentication is sent reliably. Direct API URLs are not supported in production builds.

These files describe equivalent `/api/*` proxy and SPA fallback rules. Replace template domains before deploy. The app needs no client-side secret; only public URLs belong in `VITE_*` values.
