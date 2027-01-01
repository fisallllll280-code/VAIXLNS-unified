# Static Audit — Microsoft Store Installer Executable

- **Audit ID:** VAIXLNS-SEC-AUDIT-2027-001
- **Artifact filename:** `Adobe Acrobat Reader DC Adobe Photoshop (11 more) Installer.exe`
- **Artifact size:** approximately 1.1 MiB (1,114,656 bytes)
- **SHA-256:** `81acf5b0a56b697219b820f504638b5b41cc8fe90ee5339932893e2a62e78c7b`
- **Analysis mode:** static only; executable was not launched, installed, or networked.

## Findings

1. The file is a Windows PE32 GUI executable for Intel 386 and contains a Microsoft .NET assembly.
2. Embedded strings identify the application/assembly as **StoreInstaller**, including WPF resource names and StoreInstaller namespaces. The binary includes Microsoft Store acquisition components and references to the Windows Store product-detail protocol `ms-windows-store://pdp`.
3. Embedded strings reference Microsoft Store catalog/ratings services and package-management components. This is consistent with a Store installer/launcher, not evidence that Adobe application payloads are embedded in this 1.1 MiB file.
4. Static printable-string inspection did **not** identify Adobe Photoshop, Acrobat Reader, or a concrete list of the claimed 11 additional products. No reliable product IDs or complete payload manifest were recovered from the inspected strings.
5. The PE contains an Authenticode certificate table. The parsed signer certificate subject is `CN=Microsoft Corporation`, issued by `Microsoft Marketplace CA G 027`. The leaf certificate's validity interval in the embedded certificate is 2025-12-01 through 2025-12-04. This inspection did not perform full Authenticode digest/signature validation, timestamp validation, or a trusted-root chain validation. Therefore the signature must be recorded as **certificate present; cryptographic/trust validation pending**, not “verified”.
6. The binary contains code paths for downloading/acquiring and installing products, progress handling, cancellation, and multi-product installation. These are capabilities inferred from strings and symbols, not proof of what this specific invocation will download.

## VAIXLNS disposition

- **Artifact identity:** likely Microsoft Store Installer launcher, not an Adobe installer payload bundle.
- **Product inventory:** UNKNOWN. Do not count the filename's marketing claim as 13 verified tools.
- **Malware verdict:** NOT DETERMINED. Static string inspection is not a malware scan and cannot establish safety.
- **Execution status:** NOT RUN.
- **Integration status:** NOT APPROVED; do not add this executable to a runtime, agent, or deployment pipeline.
- **Required next evidence:** verify the original Microsoft Store listing and publisher, obtain the exact product IDs/manifest from the listing or a trusted source, validate the Authenticode signature and timestamp with a trusted Windows verification tool, and inspect each actual product/package separately.

## Reproducible evidence

- PE signature: `PE\0\0`
- Machine: `0x014c` (Intel 386)
- Optional-header magic: `0x010b` (PE32)
- Sections: 3
- Certificate table: present (offset 1,085,440; size 29,216 bytes)
- Key embedded identifiers: `StoreInstaller`, `Microsoft.Management.Deployment`, `ms-windows-store://pdp`, `displaycatalog.mp.microsoft.com`

## Limitations

This report is a bounded static triage record. It does not establish that the executable is benign, that its Microsoft signature is valid, that the filename accurately describes the offered products, or that any product is installed. No code was executed and no external service was contacted during analysis.


## CI evidence — PR #97

The GitHub Actions runs associated with the PR head reported:

- `VX Invention Engine`: success.
- `VAIXLNS Full Activation Matrix`: success.
- `VX System Readiness`: success.
- `VAIXLNS Unified Verification`: failure in the `test` job.

The failing step was the repository-wide pytest run: **404 passed, 1 failed**. The failing test was `tests/test_infrastructure_closure.py::test_server_config_is_secret_free`, which expects the key `token_env` in `config/server_endpoints.v1.json`; the current configuration contains `env_prefix` entries and no `token_env` key.

A comparison of the exact files on `main` and this audit branch found identical blob SHAs for both the configuration (`c9457c6818bcf8f91ce17949491a4b9757616720`) and the test (`807360688ff700faac48aa24c52b238da6134e57`). Therefore this failure is present in the base branch content and is not introduced by the audit report change. No unrelated configuration or test was modified as part of this audit.

**CI disposition:** three named workflows passed; unified verification remains failed due to the pre-existing test/config contract mismatch. Overall PR verification is **NOT GREEN**.
