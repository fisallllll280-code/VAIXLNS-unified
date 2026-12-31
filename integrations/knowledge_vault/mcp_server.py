"""Local stdio MCP server for Hermes and other MCP hosts.

The vault root and capabilities are supplied by the process environment/config,
never by tool arguments. stdout is reserved for the MCP transport.
"""
from __future__ import annotations

import os
from pathlib import Path

from mcp.server import MCPServer

from .agent_gateway import AgentCapabilities, KnowledgeVaultAgentGateway
from .engine import KnowledgeVault, VaultConfig
from .scaffold import initialize_vault


def create_server(root: str | Path) -> MCPServer:
    base = Path(root).expanduser().resolve()
    initialize_vault(base)
    vault = KnowledgeVault(VaultConfig(root=base))
    capabilities = AgentCapabilities(
        read_paths=("notes", "sources", "skills/drafts"),
        write_paths=("notes", "skills/drafts"),
    )
    gateway = KnowledgeVaultAgentGateway(vault, capabilities)
    server = MCPServer("VAIXLNS Knowledge Vault", log_level="WARNING")

    def visible_notes(include_sources: bool = True, include_skills: bool = True) -> list[str]:
        return [
            path for path in vault.list_notes(
                include_sources=include_sources, include_skills=include_skills
            )
            if gateway._in_scope(path, capabilities.read_paths)
        ]

    @server.tool()
    def list_notes(include_sources: bool = True, include_skills: bool = True) -> list[str]:
        """List Markdown notes visible to this agent capability."""
        return visible_notes(include_sources, include_skills)

    @server.tool()
    def search_notes(query: str, max_results: int = 20) -> list[dict[str, str]]:
        """Search visible Markdown notes and return source paths with short excerpts."""
        if not isinstance(query, str) or not query.strip() or len(query) > 200:
            raise ValueError("INVALID_SEARCH_QUERY")
        if not 1 <= max_results <= 100:
            raise ValueError("INVALID_MAX_RESULTS")
        needle = query.casefold()
        matches: list[dict[str, str]] = []
        for path in visible_notes():
            body = vault.read_note(path)
            position = body.casefold().find(needle)
            if position >= 0:
                start = max(0, position - 160)
                end = min(len(body), position + len(query) + 240)
                matches.append({"path": path, "excerpt": body[start:end]})
                if len(matches) >= max_results:
                    break
        return matches

    @server.tool()
    def read_note(path: str) -> str:
        """Read one Markdown note within the configured read allowlist."""
        return gateway.dispatch({"operation": "read_note", "path": path})["content"]

    @server.tool()
    def write_note(path: str, content: str) -> dict[str, object]:
        """Write one Markdown note within the configured write allowlist."""
        return gateway.dispatch({
            "operation": "write_note", "path": path, "content": content
        })

    @server.tool()
    def create_skill_draft(
        name: str, purpose: str, steps: list[str], source_refs: list[str] | None = None
    ) -> dict[str, object]:
        """Create an inert skill draft; this server cannot execute skills."""
        return gateway.dispatch({
            "operation": "create_skill_draft", "name": name, "purpose": purpose,
            "steps": steps, "source_refs": source_refs or [],
        })

    @server.tool()
    def verify_integrity() -> dict[str, bool]:
        """Verify the event hash chain and current note contents."""
        return {
            "ledger_chain_valid": vault.verify_ledger(),
            "current_notes_valid": vault.verify_current_notes(),
        }

    return server


def main() -> None:
    root = os.environ.get("VAIXLNS_VAULT_ROOT")
    if not root:
        raise SystemExit("VAIXLNS_VAULT_ROOT must point to the intended local vault")
    create_server(root).run()


if __name__ == "__main__":
    main()
