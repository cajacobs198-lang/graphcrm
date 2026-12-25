"""No network or Neo4j instance is required for these adapter tests."""

import io
import json
import os
import unittest
from unittest.mock import patch
from urllib import request

from graphcrm import neo4j


def demo():
    return {"accounts": [{
        "id": "a1", "name": "Example", "industry": "Test", "stage": "Active",
        "owner": "Demo", "score": 80, "extra_field": "never project this",
        "people": [{
            "id": "p1", "name": "Casey", "title": "Analyst", "link": "inferred",
            "source": "fixture", "permission": "unknown", "confidence": 0.5,
            "requested": False,
        }],
        "events": [{
            "id": "e1", "at": "2026-01-01T00:00:00Z", "source": "fixture",
            "kind": "pricing", "person_id": None,
        }],
    }]}


def response(statements=1, rows=(), errors=()):
    results = [{"data": []} for _ in range(statements)]
    results[-1]["data"] = [{"row": row} for row in rows]
    return io.BytesIO(json.dumps({"results": results, "errors": errors}).encode())


class Neo4jAdapter(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {
            "NEO4J_HTTP_URL": "http://neo4j:7474/",
            "NEO4J_PASSWORD": "test-value",
        }))
        self.factory = self.enterContext(patch.object(request, "build_opener"))
        self.send = self.factory.return_value.open

    def test_project_is_parameterized_and_scoped(self):
        snapshot = demo()
        attack = "O'Connor' }) RETURN 'untrusted"
        snapshot["accounts"][0]["name"] = attack
        self.send.side_effect = [response(), response(4, [["a1", 1, 1]])]
        self.assertEqual(neo4j.sync(snapshot), {
            "accounts": 1, "people": 1, "events": 1, "ranking": ["a1"],
        })
        self.assertEqual(self.send.call_count, 2)
        req = self.send.call_args.args[0]
        self.assertEqual(req.full_url, "http://neo4j:7474/db/neo4j/tx/commit")
        self.assertTrue(req.get_header("Authorization").startswith("Basic "))
        self.assertNotIn(b"never project this", req.data)
        statements = json.loads(req.data)["statements"]
        for query in statements:
            self.assertNotIn(attack, query["statement"])
            self.assertIn("$scope", query["statement"])
            self.assertEqual(query["parameters"]["scope"], neo4j._SCOPE)
        self.assertEqual(statements[0]["parameters"]["accounts"][0]["name"], attack)

    def test_ranking_uses_graph_order(self):
        self.send.return_value = response(rows=[["b", 1, 2], ["a", 0, 0]])
        self.assertEqual(neo4j.ranking(), ["b", "a"])

    def test_invalid_records_block_writes(self):
        duplicate, detached, inferred = demo(), demo(), demo()
        duplicate["accounts"] *= 2
        detached["accounts"][0]["events"][0]["person_id"] = "unknown"
        inferred["accounts"][0]["events"][0]["person_id"] = "p1"
        for snapshot in (duplicate, detached, inferred, {"accounts": []}):
            with self.assertRaises(ValueError):
                neo4j.sync(snapshot)
        self.send.assert_not_called()

    def test_only_local_authenticated_destinations(self):
        for url in (
            "http://localhost.evil:7474", "http://neo4j@other", "http://neo4j/db",
            "http://localhost:99999",
        ):
            with patch.dict(os.environ, {"NEO4J_HTTP_URL": url}):
                with self.assertRaises(neo4j.Neo4jError):
                    neo4j.ranking()
        with patch.dict(os.environ, {"NEO4J_PASSWORD": ""}):
            with self.assertRaises(neo4j.Neo4jError):
                neo4j.ranking()
        self.factory.assert_not_called()

    def test_no_proxies_or_redirects(self):
        self.send.return_value = response()
        neo4j.ranking()
        proxy, redirects = self.factory.call_args.args
        self.assertEqual(proxy.proxies, {})
        self.assertIsNone(redirects.redirect_request(None, None, 302, "", {}, "http://other"))

    def test_failures_do_not_expose_request_data(self):
        self.send.side_effect = [
            response(errors=[{"message": "private"}]),
            response(rows=[["private"]]), OSError("private"), io.BytesIO(b"private"),
        ]
        for _ in range(4):
            with self.assertRaises(neo4j.Neo4jError) as exc:
                neo4j.ranking()
            self.assertNotIn("private", str(exc.exception))
