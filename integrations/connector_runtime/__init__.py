"""Governed connector runtime for VAIXLNS-unified."""
from .registry import ConnectorRegistry, ConnectorSpec, RegistryError
from .adapters import ReadOnlyHttpAdapter, ConnectorError

__all__ = ["ConnectorRegistry", "ConnectorSpec", "RegistryError", "ReadOnlyHttpAdapter", "ConnectorError"]
