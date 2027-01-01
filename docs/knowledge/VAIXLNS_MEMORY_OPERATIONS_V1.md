# VAIXLNS Memory Operations V1

## Capture
Store a source or event as a Markdown note with a stable ID, timestamp, origin reference, and explicit status. Preserve original source text separately from generated summaries.

## Link
Use Obsidian wikilinks (`[[Note Title]]`) or relative Markdown links. Run `build_index()` to derive forward links, backlinks, and unresolved targets. The index is a projection, not the source of truth.

## Retrieve
Search/indexing can be added as a derived projection. Vector search must never become the canonical store and must return source references and exact note IDs. Retrieval results do not grant authority.

## Promote
Candidate → reviewed → verified → canonical is a governance workflow, not a field an LLM may set unilaterally. Promotion requires source evidence, review, and tests appropriate to the knowledge type.

## Skills
A repeated workflow may be captured as a skill draft. A draft is inert documentation. Before approval, review input boundaries, tool permissions, side effects, rollback, and adversarial cases. Execution is a separate service and is outside this V1 module.

## Retention and recovery
Back up the vault and audit ledger together. Periodically verify the hash chain and test restoration. A hash chain detects many edits but does not replace immutable remote backups or signed checkpoints.


## Initialize and open in Obsidian

Run:

```python
from integrations.knowledge_vault import initialize_vault

result = initialize_vault("./VAIXLNS-Vault")
print(result)
```

Then open the created `VAIXLNS-Vault` folder in Obsidian. Initialization creates `notes/`, `sources/`, `skills/drafts/`, `.vaixlns/`, and starter index notes. Existing starter notes are preserved by default; use overwrite only when you explicitly intend to replace them. The initializer writes starter notes through the same event-ledger path as ordinary notes.

The vault is ordinary Markdown and does not require Obsidian to run. Obsidian plugin settings and synchronization remain user-controlled.
