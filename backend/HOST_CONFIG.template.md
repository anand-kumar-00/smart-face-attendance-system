# Backend Python host template

This is a provider-neutral start configuration. Select a Python host with persistent private volume support, configure the environment values listed in `.env.example`, and set the start command to:

```text
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Set the health check path to `/api/health`. Face templates are stored in the configured MongoDB database; use a MongoDB deployment with private access, TLS, backups, and an approved retention policy. Do not deploy this template until the host supplies TLS and the database URI and URL have been set to real values.
