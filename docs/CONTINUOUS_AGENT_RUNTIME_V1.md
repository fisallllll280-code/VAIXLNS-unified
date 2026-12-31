# VAIXLNS Continuous Agent Runtime V1

Status: feature implementation; automated CI and host-level always-on evidence pending.

## Runtime
- SQLite WAL/FULL durability; enqueue commits before HTTP acknowledgement.
- One in-process supervisor claims queued work and calls the existing bounded WorkspaceFabric.run_agent handler.
- Jobs left RUNNING after process termination are returned to QUEUED during queue initialization.
- Retries are bounded; exhausted jobs become FAILED.
- Existing handlers perform deterministic local workspace analysis only. No paid model/API calls or arbitrary agent code execution are enabled.
- Registry presence is not proof of a running worker; runtime status is reported separately.

## Limits
This is a single-process local worker, not a distributed queue or full external agent-framework runtime. Machine-level always-on operation still requires a host supervisor (systemd, Windows Service, or container restart policy), resource limits, backups, network isolation, and live deployment tests.
