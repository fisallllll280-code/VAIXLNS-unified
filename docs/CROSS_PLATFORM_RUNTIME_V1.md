# VAIXLNS Cross-Platform Runtime

VAIXLNS is packaged as one OCI container image. This is the common runtime across Windows, macOS, Linux, cloud VMs, and Kubernetes/container platforms. Native service wrappers are provided for OS lifecycle integration; the application code is not forked per OS.

## Supported deployment targets

| Target | Runtime path | Lifecycle |
|---|---|---|
| Windows 10/11 and Windows Server | Docker Desktop / Docker Engine + Compose | restart: unless-stopped |
| macOS Intel / Apple Silicon | Docker Desktop + Compose | Docker Desktop manages container lifecycle |
| Linux x86_64 / ARM64 | Docker Engine + Compose | optional systemd unit |
| Kubernetes distributions | deploy/k8s/base | Deployment + Service + PVC |
| Cloud VM / hosted container service | OCI image | platform restart and persistent volume required |
| Other OCI-compatible platforms | OCI image | platform-specific scheduler |

The host must support the published CPU architecture and container runtime. ARM64 images require a matching build/publish pipeline; do not assume the current image has multi-architecture manifests until CI publishes and inspects them.

## Windows
```powershell
.\deploy\start-windows.ps1
```

## macOS and Linux
```sh
chmod +x deploy/start-unix.sh
./deploy/start-unix.sh
```

Optional local model service:
```sh
./deploy/start-unix.sh --with-local-ai qwen2.5:3b
```

## Linux systemd (optional)
1. Clone/copy the repository to `/opt/vaixlns`.
2. Run `sudo mkdir -p /opt/vaixlns/deploy` and create `/opt/vaixlns/deploy/.env` from `.env.example`, with a strong unique `VAIXLNS_API_TOKEN`; restrict it to owner read/write.
3. Install `deploy/vaixlns.service` into `/etc/systemd/system/vaixlns.service`.
4. Run `sudo systemctl daemon-reload && sudo systemctl enable --now vaixlns`.

## macOS launchd (optional)
1. Keep Docker Desktop installed and running; allow it to start at login.
2. Copy `deploy/com.vaixlns.runtime.plist` to `~/Library/LaunchAgents/`.
3. Replace `__VAIXLNS_REPO__` with the absolute repository path.
4. Run `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.vaixlns.runtime.plist`.

Docker Desktop must be running before the launch agent invokes Compose. This is a startup integration, not a native macOS daemon.

## Kubernetes
See [deploy/k8s/base/README.md](../deploy/k8s/base/README.md). The baseline intentionally uses one replica because the current runtime uses SQLite. Horizontal scaling requires a shared database and distributed queue redesign.

## Important boundaries
- The current persistent task supervisor is a single-process worker. It is not yet a distributed multi-node scheduler.
- A working host/container runtime, persistent storage, network access for image/model downloads, and a valid API token are required.
- Paid cloud inference remains disabled by default. Local model serving is optional.
- No deployment to a user's devices or cloud accounts occurs merely because manifests were committed.
