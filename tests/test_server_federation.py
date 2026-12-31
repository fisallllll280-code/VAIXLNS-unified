from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest.mock import patch

from infra.server_federation import FederationRegistryError, ServerFederation


class ServerFederationTests(unittest.TestCase):
    def _manifest(self, rows):
        temp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".json", delete=False)
        json.dump({"schema_version": "1.0", "servers": rows}, temp)
        temp.close()
        self.addCleanup(lambda: os.path.exists(temp.name) and os.unlink(temp.name))
        return temp.name

    def test_inventory_never_exposes_tokens_or_urls(self):
        path = self._manifest([{"id": "core-node", "env_prefix": "CORE_NODE"}])
        with patch.dict(os.environ, {
            "CORE_NODE_ENABLED": "true",
            "CORE_NODE_URL": "https://node.example.invalid",
            "CORE_NODE_TOKEN": "do-not-return-this",
        }):
            inventory = ServerFederation.from_file(path).inventory()
        rendered = json.dumps(inventory)
        self.assertNotIn("do-not-return-this", rendered)
        self.assertNotIn("https://node.example.invalid", rendered)
        self.assertEqual(inventory["servers"][0]["state"], "configured_not_probed")
        self.assertFalse(inventory["servers"][0]["writes_enabled"])

    def test_unconfigured_servers_are_visible_but_not_probed_as_connected(self):
        path = self._manifest([{"id": "model-node", "env_prefix": "MODEL_NODE"}])
        with patch.dict(os.environ, {}, clear=True):
            inventory = ServerFederation.from_file(path).inventory()
        self.assertEqual(inventory["servers"][0]["state"], "disabled")

    def test_duplicate_ids_are_rejected(self):
        with self.assertRaises(FederationRegistryError):
            ServerFederation([
                ServerFederation.from_file(self._manifest([
                    {"id": "core-node", "env_prefix": "CORE_NODE"}
                ])).configs[0],
                ServerFederation.from_file(self._manifest([
                    {"id": "core-node", "env_prefix": "CORE_NODE"}
                ])).configs[0],
            ])

    def test_invalid_prefix_is_rejected(self):
        path = self._manifest([{"id": "core-node", "env_prefix": "BAD-PREFIX"}])
        with self.assertRaises(FederationRegistryError):
            ServerFederation.from_file(path)


if __name__ == "__main__":
    unittest.main()
