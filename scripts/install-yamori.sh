#!/usr/bin/env bash
set -euo pipefail

INSTALL_VSCODE=false
CONNECT_CODEX=false
for arg in "$@"; do
  case "$arg" in
    --vscode) INSTALL_VSCODE=true ;;
    --codex) CONNECT_CODEX=true ;;
    *)
      echo "Unknown option: $arg" >&2
      echo "Usage: bash scripts/install-yamori.sh [--vscode] [--codex]" >&2
      exit 2
      ;;
  esac
done

if ! command -v node >/dev/null 2>&1; then
  echo "Node.js 22.13.0 or later is required." >&2
  exit 1
fi
node -e 'const [major, minor] = process.versions.node.split(".").map(Number); if (major < 22 || (major === 22 && minor < 13)) process.exit(1)' || {
  echo "Node.js 22.13.0 or later is required; found $(node --version)." >&2
  exit 1
}

if ! command -v npm >/dev/null 2>&1; then
  echo "npm was not found in PATH." >&2
  exit 1
fi

npm install --global yamori@0.6.0
yamori --version
if ! yamori doctor; then
  echo "Yamori doctor reported an incomplete local setup; review its output." >&2
fi

if "$INSTALL_VSCODE"; then
  command -v code >/dev/null 2>&1 || {
    echo "VS Code CLI 'code' was not found." >&2
    exit 1
  }
  code --install-extension cowana-ai.yamori
fi

if "$CONNECT_CODEX"; then
  command -v codex >/dev/null 2>&1 || {
    echo "Codex CLI was not found. Install/sign in to Codex first." >&2
    exit 1
  }
  yamori mcp install codex --no-hooks
fi

echo "Yamori 0.6.0 is installed. No global agent hooks were added."
echo "Claude Code uses this repository's project-scoped .mcp.json after workspace trust."
