#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
ENV_FILE="$SCRIPT_DIR/.env"
COMPOSE_FILE="$SCRIPT_DIR/docker-compose.yml"

command -v docker >/dev/null 2>&1 || { echo "Docker Engine / Docker Desktop is required." >&2; exit 1; }
docker info >/dev/null 2>&1 || { echo "Docker Engine is not running." >&2; exit 1; }

if [[ ! -f "$ENV_FILE" ]]; then
  cp "$SCRIPT_DIR/.env.example" "$ENV_FILE"
  chmod 600 "$ENV_FILE"
fi

if ! grep -q '^VAIXLNS_API_TOKEN=.' "$ENV_FILE"; then
  TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
  if grep -q '^VAIXLNS_API_TOKEN=' "$ENV_FILE"; then
    sed -i.bak "s|^VAIXLNS_API_TOKEN=.*|VAIXLNS_API_TOKEN=$TOKEN|" "$ENV_FILE"
    rm -f "$ENV_FILE.bak"
  else
    printf '\nVAIXLNS_API_TOKEN=%s\n' "$TOKEN" >> "$ENV_FILE"
  fi
  chmod 600 "$ENV_FILE"
else
  TOKEN="$(sed -n 's/^VAIXLNS_API_TOKEN=//p' "$ENV_FILE" | head -n1)"
fi

ARGS=(compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE")
if [[ "${1:-}" == "--with-local-ai" ]]; then
  MODEL="${2:-}"
  set_env() {
    local key="$1" value="$2"
    if grep -q "^$key=" "$ENV_FILE"; then
      sed -i.bak "s|^$key=.*|$key=$value|" "$ENV_FILE"
      rm -f "$ENV_FILE.bak"
    else
      printf '%s=%s\n' "$key" "$value" >> "$ENV_FILE"
    fi
  }
  set_env VAIXLNS_LOCAL_LLM_BASE_URL "http://ollama:11434"
  set_env VAIXLNS_LOCAL_LLM_ALLOWED_HOSTS "ollama"
  [[ -z "$MODEL" ]] || set_env VAIXLNS_LOCAL_LLM_MODEL "$MODEL"
  ARGS+=(--profile local-ai)
fi

docker "${ARGS[@]}" up -d --build
if [[ "${1:-}" == "--with-local-ai" && -n "${2:-}" ]]; then
  docker "${ARGS[@]}" exec -T ollama ollama pull "$2"
fi

echo
echo "VAIXLNS dashboard: http://127.0.0.1:8000/dashboard"
echo "Health endpoint:    http://127.0.0.1:8000/health"
echo "API token (store securely; enter in dashboard):"
echo "$TOKEN"
