# Relationship workspace · Work in progress

GraphCRM keeps a person's identity separate from their roles. A contact can be a prospective client and a referral partner at the same time. A sales conversation does not make someone a partner. Each track has its own ID, stage, note, next step and due date.

## Run a complete example

Use Python 3.11 or newer. From the repository root, run the in-memory board with `python3 -m graphcrm --relationships`. For a repeatable file-based example, stop the demo and run the following in a POSIX shell.

```sh
folder="$(mktemp -d)"
python3 -m graphcrm.sample > "$folder/crm.jsonl"
python3 -m graphcrm --jsonl "$folder" --check
python3 -m graphcrm --jsonl "$folder" --write-events
```

Open [the local workspace](http://127.0.0.1:8080). The sample has five people, four referral tracks and one person with sent activity to review.

1. Select **Referral partners** and **2nd**. Tess Kim has an explicit link to Rory Lane. The contact must have a recorded link for an introduction to appear.
2. Choose **Introduction requested**, enter a fictional note and save. The referral event appears in `partner-events.jsonl`. The sales track stays at **Unreviewed**.
3. Stop the server. Restart with `python3 -m graphcrm --jsonl "$folder"` to replay the update in read-only mode.
4. Use **Sent to review** to find Ari Reed. A person with a draft, a scheduled email or a public comment alone stays out of that queue.

Use one writer at a time. The file check detects changes to the loaded inputs before saving. If a different writer changes them, restart and compare the latest state. Back up the whole folder. No browser command can set a file path or upload a file.

## Data contract

This prototype accepts a **compact JSON-LD profile**. Every nonblank UTF-8 line carries one object with an `@id`, an `@type` string or array, and this exact inline `@context`. It does no general JSON-LD expansion, remote context resolution or inference. The following three lines show one contact with two independent roles.

```jsonl
{"@context":{"@vocab":"https://schema.org/","crm":"https://example.org/fractional-gtm/v1/"},"@type":["Person","crm:Contact"],"@id":"urn:demo:one","name":"Morgan Finch","crm:connection_degree":"2nd"}
{"@context":{"@vocab":"https://schema.org/","crm":"https://example.org/fractional-gtm/v1/"},"@type":"crm:ReferralPartner","@id":"urn:demo:r","crm:contact":{"@id":"urn:demo:one"},"crm:partnerType":"Fractional CRO","crm:stage":"Identified"}
{"@context":{"@vocab":"https://schema.org/","crm":"https://example.org/fractional-gtm/v1/"},"@type":"crm:Outreach","@id":"urn:demo:s","crm:contact":{"@id":"urn:demo:one"},"crm:stage":"Unreviewed"}
```

The importer reads these fixed files in order. Only `crm.jsonl` is required. It can also contain the linked records directly. Identical repeated nodes collapse by ID. Conflicting definitions, ambiguous profile matches and missing contact references stop the import. The view omits raw addresses, phone numbers, message bodies and provider payloads. Free-text notes and evidence may still contain sensitive information.

| Input | Record | Handling |
| --- | --- | --- |
| `crm.jsonl` | Person, Organization, Service, crm:Outreach, crm:ReferralPartner | Resolve references by ID. Only explicit `worksFor` links connect employers. A company name is display text. |
| `partners.jsonl` | crm:ReferralPartner | One referral track per contact. A standalone referral does not require a sales track. |
| `clay.jsonl` | crm:EmailReview, crm:PhoneReview | Follow `about`. A suppression on either channel blocks both tracks. A checked address grants no permission. |
| `gmail.jsonl` | crm:GmailMessage | Follow `recipient`. Check `about` against the sales track when supplied. Keep Sent, Draft and Scheduled distinct. |
| `linkedin.jsonl` | crm:LinkedInActivity | Use `crm:contact`. Sent direct messages and posted comments are separate observations. Ignore drafts. |
| `events.jsonl` | crm:StageUpdate | Replay sales updates in file order. |
| `partner-events.jsonl` | crm:ReferralUpdate | Replay referral updates in file order. |

Only records in the supported vocabulary contribute to the view. Unscreened search exports and HAR files are outside the input list. The workspace runs offline by default.

## Matching an existing board

Add `--pipeline /path/to/pipeline.json` to the file command to read a local snapshot with an `accounts` array. Only rows with `board` equal to `gtm` and `type` equal to `Network` participate. The importer checks `crm:crm_id` against `id`, comparing text and numeric IDs as text, and compares the LinkedIn path in `url` with `source`. An ID match stands alone when either side has no profile link. If both have links and they differ, the import stops. A unique normalized URL can match a contact without a board ID. A shared name alone cannot. Unmatched contacts stay in the workspace.

The external stage appears next to the match method. A confirmed sent message is a review candidate when the local sales stage is New or Unreviewed and a matched board record is still New. The operator decides whether to update the sales stage. No outbound requests go to a CRM or email provider. This version leaves the original board snapshot unchanged.

## Stage updates

`GET /api/state` returns `people`, supported `stages`, `backend`, `editable`, `revision` and optional `projection`. The new mode reuses the local server's revision check. For example, the first `POST /api/action` in a fresh sample workspace could contain this JSON.

```json
{"revision":0,"action":{"type":"stage","id":"urn:demo:a","lane":"referral","stage":"Introduction requested","note":"Requested a fictional introduction","next":"Review the response","due":"2030-01-15"}}
```

A successful save returns the complete updated state. A stale revision returns 409. A bad action or attempted write in read-only mode returns 400. A 503 from file I/O requires checking the files before retrying. A note is required. Omitting the task and date clears any previous follow-up. DoNotContact, Hold, suppression and archival block future updates across both tracks. The default account demo's simulated delivery is unavailable here.

A typical referral path runs through **Identified → Verified → Introduction requested → Connected → Partnership discussion → Active partner → Referral received → Revenue generated**. The [ontology](../graph/ontology.json) includes additional stages for existing logs. The workspace records the operator's judgment. A final stage alone cannot establish a monetary amount.

## Relationship queries

With a dedicated disposable local database configured as described in [the main guide](../README.md#use-neo4j), run `python3 -m graphcrm --relationships --neo4j`. Each projection replaces the reserved `GraphCRMNetwork` scope `graphcrm-network-v1` in one transaction. This is separate from the account scoring demo. Contact IDs, linked employer IDs, degrees, hold and review flags, explicit `knows` links and track IDs and stages enter the graph. The sample pairs Tess with Rory.

```cypher
MATCH (p:GraphCRMNetwork:Contact {scope:'graphcrm-network-v1', degree:'2nd'})
      -[:KNOWS]->(intro:GraphCRMNetwork:Contact {degree:'1st'})
MATCH (p)-[:HAS_TRACK]->(t:GraphCRMNetwork:Track {lane:'referral'})
WHERE NOT p.blocked AND NOT intro.blocked
RETURN p.id, intro.id, t.stage
```

The JSONL files remain authoritative. If a graph refresh fails after a save, the UI marks the projection stale. Restart to rebuild it. Never resubmit a saved event to repair the graph.

## Open work

- Add explicit, reviewable proposals for writing matched changes back to a board API. Resolve revision and identity conflicts before updating external records.
- Add opt-in source adapters and provenance for introductions, client referrals and attributed revenue.
- Add access control, stronger multi-writer storage and migration support before using this as a shared system.

The prototype has no authentication. Use fictional data on a trusted machine and keep private exports out of commits, issue reports, screenshots and container builds. See [security boundaries](../SECURITY.md).
