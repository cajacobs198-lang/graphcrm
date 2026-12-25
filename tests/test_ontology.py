import unittest
from unittest.mock import patch

from graphcrm import model, neo4j
from graphcrm.ontology import SCHEMA


class OntologyTest(unittest.TestCase):
    def test_graph_contract(self):
        nodes = SCHEMA["nodes"]
        links = SCHEMA["relationships"]
        self.assertEqual(neo4j._SCOPE, SCHEMA["scope"])
        for label in (*nodes, *links):
            self.assertIn(":" + label, neo4j._PROJECT)
        for account in neo4j._records(model.snapshot()):
            self.assertTrue(set(nodes["Account"]) <= account.keys())
            for person in account["people"]:
                self.assertTrue(set(nodes["Person"]) <= person.keys())
                self.assertIn(person["permission"], SCHEMA["permission"])
                self.assertIn(person["link"], links["ASSOCIATED_WITH"]["status"])
                self.assertTrue(0 <= person["confidence"] <= 1)
            for event in account["events"]:
                self.assertTrue(set(nodes["Event"]) <= event.keys())
                self.assertIn(event["kind"], SCHEMA["intent"]["activity"])

    def test_scoring_changes_only_the_priority(self):
        seed = model.snapshot()["accounts"][0]
        with patch.dict(SCHEMA["intent"]["activity"], {"pricing": 100}):
            account = next(a for a in model.snapshot()["accounts"] if a["id"] == seed["id"])
            self.assertEqual(account["score"], 100)
            self.assertEqual(account["people"], seed["people"])

    def test_bound_history_and_keep_retries_idempotent(self):
        state = model.snapshot()
        action = {"type": "visit", "account_id": "northstar"}
        for i in range(94):
            model.apply(state, {**action, "event_id": f"added-{i}"})
        model.apply(state, {**action, "event_id": "added-93"})
        with self.assertRaises(ValueError):
            model.apply(state, action)
        self.assertEqual(len(state["accounts"][0]["events"]), 100)
