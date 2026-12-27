# Explore the demo graph

The optional Neo4j 5.26 Community connection mirrors one synthetic workspace.
Python owns the snapshot and computes intent scores. Neo4j stores the relationships
and orders accounts by score, breaking ties by name and ID.

```text
(Person) ── ASSOCIATED_WITH ──▶ (Account)
    │                               ▲
    └── PERFORMED ──▶ (Event) ── OBSERVED_AT
```

- `ASSOCIATED_WITH` carries the source, confidence and status of an account link.
- `PERFORMED` requires a verified contact in the same account. Anonymous visits
  have only an `OBSERVED_AT` edge.
- The person record holds the demo's email permission and request flag.
  Intent scores have no effect on either.

## Run a standalone check

Use a dedicated local database and stop other writers first. This example
replaces the demo projection with the seed snapshot. The client reads
`NEO4J_PASSWORD` from the environment and uses the default `neo4j` user and
database. `NEO4J_HTTP_URL` defaults to `http://127.0.0.1:7474` and accepts only
loopback hosts and the Compose service `neo4j`. Use this HTTP client only for
isolated local demos.

Run from the repository root after starting Neo4j and setting the password.

```sh
python3 - <<'PY'
from graphcrm.model import snapshot
from graphcrm.neo4j import ranking, sync

seed = snapshot()
first = sync(seed)
assert sync(seed) == first
assert ranking() == [account["id"] for account in seed["accounts"]]
print(first)
PY
```

The [uniqueness constraint](schema.cypher) uses a separate schema transaction.
Each sync then runs the [upsert](project.cypher), stale-record cleanup and
[ranking](ranking.cypher) in one data transaction. The reserved namespace is
`:GraphCRMDemo` with `scope = 'graphcrm-local-v1'`. Each node has a unique key
within this scope and a revision marker. Cleanup only removes previously marked
records within that namespace. An unrelated relationship on a stale demo node
will cause the transaction to fail. Keep the projection isolated.

## Read-only queries

### Where have multiple verified contacts engaged?

```cypher
MATCH (p:GraphCRMDemo:Person)-[:ASSOCIATED_WITH {status: 'verified'}]->
      (a:GraphCRMDemo:Account {scope: 'graphcrm-local-v1'})
MATCH (p)-[:PERFORMED]->(:GraphCRMDemo:Event)-[:OBSERVED_AT]->(a)
WITH a, count(DISTINCT p) AS engaged
WHERE engaged >= 2
RETURN a.name AS account, engaged, a.score AS score
ORDER BY engaged DESC, score DESC
```

### Which pricing visits have no known actor?

```cypher
MATCH (e:GraphCRMDemo:Event {kind: 'pricing'})-[:OBSERVED_AT]->
      (a:GraphCRMDemo:Account {scope: 'graphcrm-local-v1'})
WHERE NOT EXISTS { (:GraphCRMDemo:Person)-[:PERFORMED]->(e) }
RETURN a.name AS account, e.at AS observed
ORDER BY observed DESC
```

### Which links still need review?

```cypher
MATCH (p:GraphCRMDemo:Person)-[link:ASSOCIATED_WITH {status: 'inferred'}]->
      (a:GraphCRMDemo:Account {scope: 'graphcrm-local-v1'})
RETURN a.name AS account, p.name AS candidate, link.source AS source,
       link.confidence AS confidence
ORDER BY confidence DESC
```

## Relationship workspace (work in progress)

The separate [network projection](network.cypher) uses the `GraphCRMNetwork`
label and the scope defined under `network` in [the ontology](ontology.json).
It leaves the account demo alone. See the [relationship guide](../docs/relationships.md)
for a query that follows an explicit introduction path.
