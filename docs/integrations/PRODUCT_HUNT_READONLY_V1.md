# Product Hunt read-only integration

## Security and authorization

This integration uses Product Hunt API v2 GraphQL and the OAuth client-credentials
grant. The application requests the public scope only. It issues read-only
GraphQL queries; it contains no Product Hunt mutations and does not write back
to Product Hunt.

The account owner has represented that Product Hunt granted business-use
approval. Keep the approval correspondence in the organization's compliance
records; do not commit it or credentials to this repository.

## GitHub Actions secrets

Configure these repository Actions secrets in
Settings -> Secrets and variables -> Actions -> New repository secret:

- `PRODUCT_HUNT_CLIENT_ID`: Product Hunt application client ID.
- `PRODUCT_HUNT_CLIENT_SECRET`: Product Hunt application client secret.

Never put either value in source files, workflow inputs, artifacts, logs, or chat.
The current GitHub connection cannot create Actions secrets through its available
write operations, so the repository workflow is prepared to consume them after
they are added in GitHub Settings.

## Workflow

Run **Product Hunt Read-only Discovery** from Actions -> Workflows -> Run workflow.
It calls the existing global research cycle with GitHub and Product Hunt providers.
The resulting JSON report is uploaded as a workflow artifact. Raw source bodies
are excluded by the existing report renderer; source IDs, URLs, revisions and
content hashes remain.

The adapter reads a bounded sample (up to 2 pages x 25 posts per run) and ranks
that sample locally against each research lane. This is not a complete historical
Product Hunt export. Pagination, request volume and timeout are bounded.

## Local execution

```bash
export PRODUCT_HUNT_CLIENT_ID="..."
export PRODUCT_HUNT_CLIENT_SECRET="..."
export VX_RESEARCH_NETWORK_ENABLED=1
python scripts/run_global_research.py --execute --product-hunt \
  --mission "Discover AI agent memory and engineering tools" \
  --repositories fisallllll280-code/VAIXLNS-unified
```
