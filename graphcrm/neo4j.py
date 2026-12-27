"""Optional local Neo4j 5.26 projection of the synthetic workspace."""

import base64
import json
import os
import re
from http.client import HTTPException
from urllib import request
from uuid import uuid4

from .ontology import GRAPH, SCHEMA

_SCHEMA = (GRAPH / "schema.cypher").read_text(encoding="utf-8")
_PROJECT = (GRAPH / "project.cypher").read_text(encoding="utf-8")
_RANKING = (GRAPH / "ranking.cypher").read_text(encoding="utf-8")
_SCOPE = SCHEMA["scope"]

# Drop only stale projection records. Plain DELETE protects unrelated edges.
_PRUNE_EDGES = """
MATCH (:GraphCRMDemo {scope: $scope})-[r:ASSOCIATED_WITH|OBSERVED_AT|PERFORMED]->
      (:GraphCRMDemo {scope: $scope})
WHERE r.scope = $scope AND r.revision <> $revision DELETE r
"""
_PRUNE_NODES = """
MATCH (n:GraphCRMDemo {scope: $scope}) WHERE n.revision <> $revision DELETE n
"""


class Neo4jError(RuntimeError):
    """Local configuration or transaction failure safe to report to the UI."""


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _commit(*queries):
    url = os.getenv("NEO4J_HTTP_URL", "http://127.0.0.1:7474")
    password = os.getenv("NEO4J_PASSWORD")
    match = re.fullmatch(
        r"http://(?:localhost|127\.0\.0\.1|\[::1\]|neo4j)(?::([0-9]{1,5}))?/?", url
    )
    if not password or not match or not 1 <= int(match[1] or 80) <= 65535:
        raise Neo4jError("Set a Neo4j password and a local Neo4j HTTP URL.")
    auth = base64.b64encode(f"neo4j:{password}".encode()).decode("ascii")
    statements = [{"statement": q, "parameters": p} for q, p in queries]
    req = request.Request(
        url.rstrip("/") + "/db/neo4j/tx/commit",
        data=json.dumps({"statements": statements}, allow_nan=False).encode(),
        headers={"Authorization": "Basic " + auth, "Content-Type": "application/json"},
    )
    # Neither a proxy nor a redirect should receive credentials or fixture data.
    opener = request.build_opener(request.ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(req, timeout=30) as response:
            body = json.load(response)
        if body["errors"]:
            raise Neo4jError("Neo4j rejected the graph transaction.")
        if len(body["results"]) != len(queries):
            raise Neo4jError("Incomplete Neo4j transaction response.")
        return [item["row"] for item in body["results"][-1]["data"]]
    except (OSError, HTTPException, ValueError, KeyError, IndexError, TypeError):
        raise Neo4jError("Check the local Neo4j service and credentials.") from None


def _records(snapshot):
    """Send only the demo projection fields, with no implicit entity merging."""
    seen = {"account": set(), "person": set(), "event": set()}

    def select(row, entity, fields):
        key = row["id"]
        if not isinstance(key, str) or not key or key in seen[entity]:
            raise ValueError(f"Missing or duplicate {entity} ID.")
        seen[entity].add(key)
        return {field: row[field] for field in fields.split()}

    records = []
    for item in snapshot["accounts"]:
        account = select(item, "account", "id name industry score stage owner")
        account["people"] = [
            select(p, "person", "id name title link permission source confidence requested")
            for p in item["people"]
        ]
        actors = {p["id"] for p in account["people"] if p["link"] == "verified"}
        account["events"] = []
        for event in item["events"]:
            if event["person_id"] is not None and event["person_id"] not in actors:
                raise ValueError("Event contact must be verified for its account.")
            account["events"].append(select(event, "event", "id kind person_id at source"))
        records.append(account)
    if not records:
        raise ValueError("Refusing to replace the demo graph with an empty snapshot.")
    return records


def _ranked_rows(*writes):
    rows = _commit(*writes, (_RANKING, {"scope": _SCOPE}))
    for row in rows:
        if (
            not isinstance(row, list) or len(row) != 3 or not isinstance(row[0], str)
            or any(type(count) is not int or count < 0 for count in row[1:])
        ):
            raise Neo4jError("Unexpected Neo4j ranking response.")
    return rows


def ranking() -> list[str]:
    """Read the latest score ordering directly from the local projection."""
    return [row[0] for row in _ranked_rows()]


def sync(snapshot: dict) -> dict:
    """Upsert a complete demo snapshot and read back its ranked account IDs."""
    accounts = _records(snapshot)
    stamp = {"scope": _SCOPE, "revision": uuid4().hex}
    # Neo4j runs schema changes separately from data writes.
    _commit((_SCHEMA, {}))
    rows = _ranked_rows(
        (_PROJECT, {**stamp, "accounts": accounts}),
        (_PRUNE_EDGES, stamp),
        (_PRUNE_NODES, stamp),
    )
    return {
        "accounts": len(rows),
        "people": sum(row[1] for row in rows),
        "events": sum(row[2] for row in rows),
        "ranking": [row[0] for row in rows],
    }


def sync_network(people):
    """Atomically replace only the separate relationship projection."""
    if not people:
        raise ValueError("Cannot project an empty network.")
    scope = SCHEMA["network"]["scope"]
    rows = []
    for person in people:
        row = {k: person[k] for k in ("id", "degree", "blocked", "review", "knows")}
        row["employers"] = [person["org"]] if person["org"] else []
        row["tracks"] = [{"kind": lane, "id": person[lane]["id"], "stage": person[lane]["stage"]}
                         for lane in SCHEMA["network"]["stages"] if person[lane]]
        rows.append(row)
    # Never detach unrelated edges. A foreign relationship aborts the transaction.
    result = _commit(
        ("""MATCH (:GraphCRMNetwork {scope:$scope})-[r:KNOWS|WORKS_FOR|HAS_TRACK]->
            (:GraphCRMNetwork {scope:$scope}) WHERE r.scope=$scope DELETE r""", {"scope": scope}),
        ("MATCH (n:GraphCRMNetwork {scope:$scope}) DELETE n", {"scope": scope}),
        ((GRAPH / "network.cypher").read_text(encoding="utf-8"), {"scope": scope, "people": rows}),
    )
    if result != [[len(rows)]]:
        raise Neo4jError("Unexpected relationship count.")
