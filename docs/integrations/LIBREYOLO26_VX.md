# LibreYOLO26 ↔ VAIXLNS Vision Integration v1

## Status
PROPOSED; adapter contract implemented; local model runtime not yet verified.

## Capabilities
LibreYOLO26 documents five tasks and five sizes (25 combinations): detection, instance segmentation, pose estimation, oriented bounding boxes, and image classification. Sizes are n, s, m, l, xl. See https://www.libreyolo.com/docs/models/libreyolo26 and https://github.com/LibreYOLO/libreyolo26.

## Licensing boundary
The LibreYOLO26 model repository declares Apache-2.0 for its code and weights and includes a NOTICE file describing upstream components. The separate LibreYOLO library declares MIT for its own library code. These are distinct grants. Before redistribution or shipping a checkpoint, retain Apache-2.0 license and NOTICE attribution, inspect the exact Hugging Face checkpoint repository, and record its license. Do not infer a checkpoint license solely from the Python package license.

Apache-2.0 generally permits commercial and closed-source distribution subject to its conditions, including retaining required notices, supplying a copy of the license, marking modified files, and respecting patent/trademark provisions. This is engineering guidance, not legal advice.

## VAIXLNS adapter
vision.libreyolo26_adapter:LibreYOLO26Adapter accepts only the 25 documented model identifiers. It requires an image and checkpoint inside the configured workspace, plus a SHA-256 digest verified before loading. It enforces file-size bounds and path/symlink confinement.

The adapter calls the documented LibreYOLO Python API with save=False. It does not download weights, install packages, train models, access cameras, or write output files. Results are explicitly untrusted observations, never canonical state or execution authority.

## Optional installation
Install into a dedicated virtual environment on a machine selected for inference, after reviewing the upstream package and exact checkpoint terms:

    python -m venv .venv-vision
    # Activate the environment for your operating system.
    python -m pip install --upgrade pip
    python -m pip install libreyolo

Place a legally usable checkpoint in the workspace weights directory, calculate its SHA-256 digest, and call the adapter through the VAIXLNS runtime. The repository integration deliberately does not install dependencies or download large weights in GitHub Actions. CI uses a fake model factory to verify the adapter contract. Local acceptance still requires a real checkpoint smoke test and target-hardware memory/latency measurements.

## Deployment gates
1. Confirm package and checkpoint licenses and NOTICE.
2. Install in an isolated environment.
3. Verify checkpoint digest and model/task identity.
4. Run local inference on a permitted test image.
5. Measure CPU/GPU memory, latency, and throughput.
6. Validate on representative, appropriately sourced data.
7. Submit evidence for VAIXLNS policy review. No canonical promotion or external deployment is automatic.
