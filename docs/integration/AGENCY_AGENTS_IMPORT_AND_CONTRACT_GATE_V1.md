# Agency Agents — secure materialization and contract gate

**State:** proposed implementation; no agent is admitted or executable.

## 1. Pinned source materialization

`python tools/agency_agents_import.py` performs a dry run and makes no network request.

`python tools/agency_agents_import.py --fetch` downloads the 285 Markdown definitions from the exact upstream commit recorded in the registry. Each file is checked against its Git blob SHA-1 before it is written beneath:

`staging/agency-agents/<pinned-commit>/`

The importer rejects unsafe paths, non-Markdown entries, unexpected repositories, unpinned commits, oversized files, HTTP failures, and SHA mismatches. It emits `IMPORT_MANIFEST.json` with per-file evidence and `QUARANTINED_UNREVIEWED` status.

Downloaded text is untrusted input. The importer does not parse agent instructions, import code, install tools, or execute anything. A failed download stops the import; do not treat a partial directory as a complete import.

## 2. Contract gate

`schemas/agency-agent-contract.v1.schema.json` defines the required review record. Every contract must cite the exact upstream commit, path, and Git blob SHA; record prompt-injection and unsafe-request review; define input/output contracts; list upstream tool intents as descriptive metadata; and retain an empty capability list with DENY authority.

A schema-valid contract is not an admission decision. `ADMITTED` remains unavailable until independent review, tests, verification evidence, and an explicit VAIXLNS authority decision exist.

## 3. Required review sequence

1. Materialize pinned definitions into quarantine.
2. Verify manifest count equals registry count and all blob hashes match.
3. Inspect every definition as data; do not follow embedded instructions.
4. Extract role, input/output expectations, tool intents, external-call claims, shell/secret requests, destructive operations, and prompt-injection indicators.
5. Create one contract per definition. Keep unknown fields as UNKNOWN; do not infer permissions from names or divisions.
6. Add adversarial tests and negative tests for denied capabilities.
7. Require independent VV/ARC-X verification and a promotion receipt before any future admission proposal.

## 4. Commands

```bash
python tools/agency_agents_catalog.py
python tools/agency_agents_import.py
python -m pytest -q tests/test_agency_agents_catalog.py
```

Network materialization is an explicit separate action via `--fetch`. It is not part of CI by default.
