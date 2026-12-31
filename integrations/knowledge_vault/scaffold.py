"""Create a safe, Obsidian-openable VAIXLNS vault skeleton."""
from __future__ import annotations

from pathlib import Path

from .engine import KnowledgeVault, VaultConfig, VaultError


_LAYOUT = ("notes", "sources", "skills/drafts", ".vaixlns")

_HOME_NOTE = """---
id: vaixlns-home
kind: index
status: candidate
---

# VAIXLNS Knowledge Vault

This folder is a standard Markdown vault and can be opened directly in Obsidian.

## Areas

- [[Knowledge Index]] — curated knowledge notes
- [[Sources Index]] — source records and provenance
- [[Skills Index]] — reviewed skill drafts (not executable)

## Operating rules

- Keep original source material separate from generated summaries.
- Add source references to claims and generated notes.
- Treat links and search indexes as projections, not canonical truth.
- Review skill drafts before any separate approval or execution process.
"""

_INDEX_NOTES = """---
id: knowledge-index
kind: index
status: candidate
---

# Knowledge Index

Add durable notes under notes/ and link them here with Obsidian wikilinks.
"""

_INDEX_SOURCES = """---
id: sources-index
kind: index
status: candidate
---

# Sources Index

Store source records under sources/. Preserve original source references separately from summaries.
"""

_INDEX_SKILLS = """---
id: skills-index
kind: index
status: candidate
---

# Skills Index

Generated skills are drafts only. They are not executable and require independent review.
"""


def initialize_vault(root: str | Path, *, overwrite: bool = False) -> dict[str, object]:
    """Initialize the folder layout and starter notes without replacing user data."""
    base = Path(root).expanduser().resolve()
    base.mkdir(parents=True, exist_ok=True)
    for folder in _LAYOUT:
        target = base / folder
        if target.is_symlink():
            raise VaultError("VAULT_LAYOUT_SYMLINK_REJECTED")
        target.mkdir(parents=True, exist_ok=True)

    vault = KnowledgeVault(VaultConfig(root=base))
    starter = {
        "notes/VAIXLNS_HOME.md": _HOME_NOTE,
        "notes/Knowledge Index.md": _INDEX_NOTES,
        "sources/Sources Index.md": _INDEX_SOURCES,
        "skills/Skills Index.md": _INDEX_SKILLS,
    }
    created: list[str] = []
    preserved: list[str] = []
    for relative, content in starter.items():
        target = base / relative
        if target.exists() and not overwrite:
            preserved.append(relative)
            continue
        if target.is_symlink():
            raise VaultError("VAULT_LAYOUT_SYMLINK_REJECTED")
        vault.write_note(relative, content)
        created.append(relative)
    return {"root": str(base), "created": created, "preserved": preserved,
            "vault_format": "markdown", "obsidian_compatible": True}
