# Agency Agents reference catalog for VAIXLNS

**Status:** proposed / reference-only / not admitted for execution.

This integration pins the upstream `msitarzewski/agency-agents` catalog and indexes all 285 Markdown agent definitions across 18 upstream divisions.

## What this commit does

- Adds a complete path-and-blob-SHA inventory pinned to upstream commit `451864666a036cbb0cbddc6bdce9ae81dbae5ec0`.
- Preserves MIT attribution in `third_party/agency-agents/LICENSE`.
- Adds an offline validator and tests for inventory integrity and deny-by-default flags.
- Keeps upstream source Markdown remote; no agent prompt body is copied or executed by this commit.

## What it does not do

- Does not run or install agents.
- Does not grant shell, network, repository-write, secret, deployment, or production permissions.
- Does not add an autonomous model worker or scheduler.
- Does not change `config/vx_agents.v1.json`, `config/multi_mind.json`, or existing tool admission policy.
- Does not fetch live upstream content. Source pointers are pinned to a commit and each entry includes the Git blob SHA for later integrity verification.

## Integration boundary

`Agency Agents catalog → reference inventory → future reviewed import adapter → VAIXLNS agent contracts → VX policy gate → VV/ARC-X verification`

Any future prompt materialization must be explicit, hash-verified, parsed as untrusted instructions, reviewed for unsafe tool claims/prompt injection, mapped to a VAIXLNS capability contract, and separately admitted. Upstream frontmatter/tool declarations are descriptive metadata, never authorization.

## Source and license

- Upstream: https://github.com/msitarzewski/agency-agents
- Pinned commit: 451864666a036cbb0cbddc6bdce9ae81dbae5ec0
- License: MIT; attribution retained in `third_party/agency-agents/LICENSE`.
- Upstream security guidance: https://github.com/msitarzewski/agency-agents/blob/451864666a036cbb0cbddc6bdce9ae81dbae5ec0/SECURITY.md

## Validation

Run:

```bash
python tools/agency_agents_catalog.py
python -m pytest -q tests/test_agency_agents_catalog.py
```

Expected validator status: `VALIDATED_REFERENCE_CATALOG_ONLY`. This is catalog integrity validation, not agent runtime verification.
