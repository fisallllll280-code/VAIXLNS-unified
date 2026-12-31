"""Governed local-first knowledge vault for VAIXLNS."""
from .engine import (
    AccessDenied, KnowledgeVault, VaultConfig, VaultError, VaultEvent,
    VaultIndex, compile_skill_draft,
)
from .agent_gateway import AgentCapabilities, KnowledgeVaultAgentGateway

__all__ = [
    "AccessDenied", "KnowledgeVault", "VaultConfig", "VaultError",
    "VaultEvent", "VaultIndex", "compile_skill_draft",
    "AgentCapabilities", "KnowledgeVaultAgentGateway",
]
