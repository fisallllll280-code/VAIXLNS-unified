# OpenHands Agent Server read-only adapter

**Implementation state:** implemented locally in the integration branch; service connection remains unverified.  
**Lifecycle:** DISCOVERED.  
**Authority:** none.

## Scope

`intelligence.openhands_agent_server_adapter.OpenHandsAgentServerAdapter` performs only two bounded HTTP GET requests:

- `GET /health`
- `GET /server_info`

It does not create conversations, dispatch ACP agents, read/write workspaces, invoke terminals, or trigger automations. It cannot grant capabilities or change VAIXLNS policy.

## Configuration

Set these variables in the runtime environment or inject them through the deployment's secret manager:

- `VX_OPENHANDS_AGENT_SERVER_URL`: Agent Server base URL.
- `VX_OPENHANDS_SESSION_API_KEY`: optional session API key; never put the value in Git.

Remote endpoints require HTTPS. Plain HTTP is accepted only for loopback development addresses. Redirects are rejected so a session credential cannot be forwarded to another host. Requests have a configurable timeout (maximum 30 seconds), responses are capped at 256 KiB, and error output omits URLs, response bodies and credentials.

## Use

```python
from intelligence.openhands_agent_server_adapter import OpenHandsAgentServerAdapter

result = OpenHandsAgentServerAdapter().probe()
# health_check_passed means only that the two read-only probes succeeded.
# It does not promote the provider beyond DISCOVERED.
print(result)
```

## Verification

Run:

```bash
python -m unittest tests.test_openhands_agent_server_adapter -v
```

The tests use a fake HTTP opener and do not contact an OpenHands service. A live connection, authentication, deployment hardening, sandbox isolation and agent execution are not claimed.

## Next admission gates

1. Run the tests and repository CI.
2. Connect only to a user-controlled, isolated Agent Server.
3. Verify TLS, identity, network isolation, response contract and secret handling.
4. Keep conversation creation, workspace access and command execution disabled until separate capability contracts and approvals exist.
5. Attach live health evidence before changing the registry lifecycle state.
