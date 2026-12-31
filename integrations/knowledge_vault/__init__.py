"""Governed local-first knowledge vault for VAIXLNS."""
from .engine import (
    AccessDenied,
    KnowledgeVault,
    VaultConfig,
    VaultError,
    VaultEvent,
    VaultIndex,
    compile_skill_draft,
)

__all__ = [
    "AccessDenied", "KnowledgeVault", "VaultConfig", "VaultError",
    "VaultEvent", "VaultIndex", "compile_skill_draft",
]
