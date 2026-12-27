"""Opt-in verification against a disposable local Neo4j database."""

import os
import re
import unittest
from pathlib import Path

from graphcrm import model, neo4j


@unittest.skipUnless(os.getenv("GRAPHCRM_TEST_NEO4J") == "1", "set GRAPHCRM_TEST_NEO4J=1")
class IntegrationTest(unittest.TestCase):
    def query(self, query):
        return neo4j._commit((query, {"scope": neo4j._SCOPE}))

    def test_projection_roundtrip(self):
        state = model.snapshot()
        initial = neo4j.sync(state)
        self.assertEqual(initial, neo4j.sync(state))
        self.assertEqual((initial["accounts"], initial["people"], initial["events"]), (8, 20, 33))
        self.assertEqual(neo4j.ranking(), [a["id"] for a in state["accounts"]])
        model.apply(state, {"type": "visit", "account_id": "northstar", "event_id": "integration"})
        model.apply(state, {"type": "withdraw", "person_id": "northstar-p1"})
        self.assertEqual(neo4j.sync(state)["events"], 34)
        self.assertEqual(self.query("""
            MATCH (p:GraphCRMDemo:Person {scope:$scope,id:'northstar-p1'})
            RETURN p.permission
        """), [["withdrawn"]])
        self.assertEqual(self.query("""
            MATCH (e:GraphCRMDemo:Event {scope:$scope,id:'integration'})
            RETURN COUNT { ()-[:PERFORMED]->(e) }
        """), [[0]])
        self.assertEqual(neo4j.sync(model.snapshot()), initial)
        guide = Path(__file__).resolve().parents[1] / "graph" / "README.md"
        for query in re.findall(r'```cypher\n(.*?)```', guide.read_text(), re.S):
            self.assertTrue(self.query(query))

    def test_separate_relationship_projection(self):
        from graphcrm.network import Network
        from graphcrm.ontology import SCHEMA

        neo4j.sync(model.snapshot())
        before = neo4j.ranking()
        people = Network(graph=True).read()["people"]
        neo4j.sync_network(people)
        rows = neo4j._commit(("""
            MATCH (p:GraphCRMNetwork:Contact {scope:$scope})-[:KNOWS]->(q:GraphCRMNetwork:Contact)
            MATCH (p)-[:HAS_TRACK]->(t:GraphCRMNetwork:Track {lane:'referral'})
            RETURN q.degree, t.stage
        """, {"scope": SCHEMA["network"]["scope"]}))
        self.assertEqual(rows, [["1st", "Verified"]])
        self.assertEqual(neo4j.ranking(), before)
