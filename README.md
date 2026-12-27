# GraphCRM · Work in progress

[![CI](https://github.com/cajacobs198-lang/graphcrm/actions/workflows/ci.yml/badge.svg)](https://github.com/cajacobs198-lang/graphcrm/actions/workflows/ci.yml)
[Apache 2.0](LICENSE) · [Contributing](CONTRIBUTING.md) · [Releases](https://github.com/cajacobs198-lang/graphcrm/releases)

GraphCRM is a local experiment in managing accounts and relationships. Try the original account explorer or the new [JSON-LD relationship workspace](docs/relationships.md). Both demos use fictional records and run without API keys.

## Try the referral pipeline

```sh
python3 -m graphcrm --relationships
```

Open [127.0.0.1:8080](http://127.0.0.1:8080). Select **Tess Kim** to see a potential introduction through **Rory Lane**. Record an introduction request and compare Tess’s sales stage. Then open **Sent to review** to see why Ari appears there and a draft recipient does not. This demo resets on restart.

```mermaid
flowchart LR
    S[Local profile and activity exports] --> J[JSON-LD in JSON Lines]
    J --> W[GraphCRM workspace]
    B[Network board snapshot] -->|ID + profile match| W
    W --> R[Referral partners]
    W --> A[Sales]
    R -->|Optional updates| L[Local event logs]
    A -->|Optional updates| L
    L -->|Replay| W
    W -->|Optional projection| G[Neo4j]
```

**Implemented in this draft** · Offline JSONL loading, board matching, separate referral and sales stages, sent activity review, local event replay and a scoped Neo4j projection.

**Still planned** · Live source connectors, two-way board synchronization with conflict review, and revenue attribution. The [architecture guide](docs/relationships.md) covers the file contract, examples and boundaries.

## Account explorer

**Someone at Northstar Labs visited the pricing page. Should a rep email Sam Ortega?**

The visit raises Northstar’s intent score from 80 to 87. Sam is a contact suggested by a data provider. The visit was anonymous, so it adds no evidence that Sam visited or asked for a demo. His record stays in review.

[Try the two-minute walkthrough](#try-it-in-two-minutes) to add the visit and withdraw permission for a queued follow-up. GraphCRM runs locally in Python with fictional accounts and optional Neo4j. It never sends email.

![The GraphCRM account explorer with a synthetic buying team and an account intent score](docs/explorer.png)

## Run locally

Use Python 3.11 or newer from the repository root. The default demo only uses the standard library. No API keys, database, build or network downloads are needed.

```sh
python3 -m graphcrm
```

Open [127.0.0.1:8080](http://127.0.0.1:8080). Use `--port 8090` to select another port or `--accounts 500` for a larger fixture. Stop the server with Ctrl+C.

The default account workspace contains 8 accounts, 20 contacts and 33 events. The 500-account preset includes 1,988 fictional contacts. All tabs share one in-memory session. Restarting the app or choosing **Reset demo** restores the fixtures. Use only synthetic data.

## Try it in two minutes

1. Select **Northstar Labs**. Its intent score starts at 80. Select the center node to see the calculation.
2. Choose **Add pricing visit**. The score rises to 87. Select **Pricing** to see that the new event has no person attached. Compare the event timeline in **Activity**.
3. Select **Sam Ortega**. The dashed link comes from a mock provider. The account score cannot turn that suggestion into a verified person or authorize follow-up.
4. Select **Mira Patel**, then **Queue follow-up** and **Withdraw permission**. The queue is canceled. Reset the demo, queue the request again and choose **Simulate delivery**. No email is sent in either case.
5. Use the account filter to find buying teams with multiple engaged contacts, inferred contacts, anonymous pricing visits or queued follow-ups. The filter changes the list and keeps the current graph open for inspection.

## Use Neo4j

**Compose** starts an isolated Neo4j Community service and the app. Use a fresh disposable password for this demo. Keep it in the same shell through teardown.

```sh
export NEO4J_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
docker compose up --build -d
docker compose logs -f app
```

Open the same [local address](http://127.0.0.1:8080) after the app announces it is ready. Initial startup can take a minute. Press Ctrl+C to stop following logs. Both images are pinned by digest. Review new upstream patches when updating the pins. To remove the demo containers and their disposable volumes, run `docker compose down -v` from this repository.

**Existing local Neo4j** is also supported. Use a dedicated, disposable Neo4j 5.26 instance and its `neo4j` user. Supply its password via `NEO4J_PASSWORD`. Set `NEO4J_HTTP_URL` if it differs from `http://127.0.0.1:7474`.

```sh
python3 -m graphcrm --neo4j
```

Python owns the workspace. In Neo4j mode each accepted change projects the snapshot into a scoped graph and reads back the account ranking via Cypher. The app replaces the demo projection at startup. **Run one writer per database.** See the [graph guide](graph/README.md) for the reserved namespace, storage model and three working Cypher queries.

## Inside the project

| Path | Purpose |
| --- | --- |
| [graph/ontology.json](graph/ontology.json) | Node and edge definitions, evidence states and scoring weights |
| [graphcrm/model.py](graphcrm/model.py) | Seed generator, provider interface, deduplication, intent scores and permission checks |
| [graphcrm/workspace.py](graphcrm/workspace.py) | Revision checks and atomic replacement of the in-memory state |
| [graphcrm/neo4j.py](graphcrm/neo4j.py) | Optional authenticated local Neo4j adapter |
| [graphcrm/server.py](graphcrm/server.py) | Local JSON endpoints and static file allowlist |
| [graphcrm/static/](graphcrm/static/) | Accessible graph nodes, preset filters and activity inspector |
| [docs/api.md](docs/api.md) | Small action API and worked examples |

The intent model sums activity weights and adds eight points for each distinct verified participant, capped at 100. Change the weights in the ontology and restart to experiment. Provider suggestions enter the graph as inferred links with unknown permission. Duplicate display names never merge identities.

## Tests

```sh
python3 -m unittest discover -v
```

The live database test is opt-in. Stop the app, make sure the dedicated test instance is running, and set its connection variables as above. This test replaces the demo projection.

```sh
GRAPHCRM_TEST_NEO4J=1 python3 -m unittest discover -v
```

For optional UI checks, use a development environment with Node.js, the `playwright` module and Chromium. Start the eight-account demo and run `node tests/browser.cjs`. Set `PORT` or `CHROME_PATH` if needed. The script resets the workspace, checks desktop and mobile layouts and exercises both follow-up paths.

## Scope

This is a single-user local reference app with a mock identity provider and simulated delivery. The repository ships fictional records. There is no live tracking pixel, external AI provider, vendor connection or sending integration. It has no user authentication or tenant isolation. Keep it on loopback. Review the [security and publication notes](SECURITY.md) before sharing or adapting it.

See the [local audit](AUDIT.md) for verified checks, fixes and remaining limits.

## Contributing and licensing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development checks and guidance on submitting changes. CI runs offline tests on Python 3.11 and 3.14, checks JavaScript syntax and tests a disposable Neo4j instance with Docker Compose.

GraphCRM is licensed under the [Apache License, Version 2.0](LICENSE). See [NOTICE](NOTICE) for attribution. The optional Neo4j Community server is a separate dependency with [its own license](https://neo4j.com/faq/). This repository contains only synthetic fixtures and a mock provider.
