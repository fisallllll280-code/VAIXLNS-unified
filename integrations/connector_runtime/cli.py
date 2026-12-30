"""Inspection CLI. It validates metadata; it never probes remote systems."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .registry import ConnectorRegistry


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect the governed VAIXLNS connector registry.")
    parser.add_argument("--manifest", default="integrations/connector-registry.json")
    parser.add_argument("command", choices=("validate", "list"))
    args = parser.parse_args()
    registry = ConnectorRegistry.from_file(Path(args.manifest))
    if args.command == "validate":
        print(json.dumps({"valid": True, **registry.summary()}, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(registry.summary(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
