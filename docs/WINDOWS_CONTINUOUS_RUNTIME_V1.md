# Windows Continuous Runtime — Docker Compose

## What this installs
- VAIXLNS FastAPI control plane and local task supervisor.
- SQLite event, workspace, and task databases on a persistent Docker volume.
- Container restart policy: unless-stopped.
- Health checks and non-root application process.
- Localhost-only API binding at 127.0.0.1:8000.
- Optional Ollama service under the local-ai Compose profile.

## Start on Windows
From PowerShell in the repository:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\deploy\start-windows.ps1
```

The script checks Docker Desktop, creates deploy/.env if needed, generates a strong internal API token, builds the runtime image, and starts the service. It prints the token once so it can be entered into the dashboard. deploy/.env is ignored by Git.

Open http://127.0.0.1:8000/dashboard.

## Optional local inference
To start the Ollama service:

```powershell
.\deploy\start-windows.ps1 -WithLocalAI
```

To download a local model as part of setup:

```powershell
.\deploy\start-windows.ps1 -WithLocalAI -LocalModel "qwen2.5:3b"
```

The model download requires network access and disk space. Local inference remains unavailable until a model is configured. The VAIXLNS adapter permits the explicit Docker service hostname ollama only when VAIXLNS_LOCAL_LLM_ALLOWED_HOSTS contains that exact host. It does not permit arbitrary LAN or public endpoints.

## Operations
- Status: `docker compose --env-file .env -f docker-compose.yml ps`
- Logs: `docker compose --env-file .env -f docker-compose.yml logs -f vaixlns`
- Stop: `docker compose --env-file .env -f docker-compose.yml down`
- Restart: `docker compose --env-file .env -f docker-compose.yml restart vaixlns`

Do not use `down -v` unless intentionally deleting persistent runtime data.

This is a local development/runtime profile, not a production deployment. Public hosting requires TLS, reverse-proxy policy, backups, monitoring, rate limits, secret rotation, and independent deployment review.
