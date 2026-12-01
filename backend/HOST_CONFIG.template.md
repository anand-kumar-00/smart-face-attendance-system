# Backend Python host template

This is a provider-neutral start configuration. Select a Python host with persistent private volume support, configure the environment values listed in `.env.example`, and set the start command to:

```text
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Set the health check path to `/api/health`. Mount a private persistent volume at the configured `FACE_TEMPLATE_DIR`. Do not deploy this template until the host supplies TLS and the database URI, URL, and storage path have been set to real values.
