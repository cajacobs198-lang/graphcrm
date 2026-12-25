import json
import unittest
from copy import deepcopy

from graphcrm.model import Candidate, apply, snapshot


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.state = snapshot()
        self.northstar = self.state["accounts"][0]
        self.contact = self.northstar["people"][0]

    def assert_rejected(self, action):
        before = deepcopy(self.state)
        with self.assertRaises(ValueError):
            apply(self.state, action)
        self.assertEqual(before, self.state)

    def test_fixture_is_reproducible_and_json_serializable(self):
        fresh = snapshot()
        self.assertEqual(fresh, json.loads(json.dumps(self.state, allow_nan=False)))
        self.contact["permission"] = "withdrawn"
        self.assertNotEqual(fresh, self.state)
        self.assertEqual(fresh, snapshot())

    def test_fixture_graph_integrity(self):
        self.assertEqual(8, len(self.state["accounts"]))
        self.assertEqual(80, self.northstar["score"])
        ids = set()
        for account in self.state["accounts"]:
            verified = {p["id"] for p in account["people"] if p["link"] == "verified"}
            for record in [account, *account["people"], *account["events"]]:
                self.assertNotIn(record["id"], ids)
                ids.add(record["id"])
            times = [e["at"] for e in account["events"]]
            self.assertEqual(sorted(times, reverse=True), times)
            for event in account["events"]:
                self.assertIn(event["person_id"], verified | {None})

    def test_larger_fixture_is_stable_and_bounded(self):
        accounts = snapshot(size=500)["accounts"]
        self.assertEqual(self.northstar, accounts[0])
        self.assertEqual(accounts, snapshot(size=500)["accounts"])
        self.assertEqual(500, len({a["id"] for a in accounts}))
        self.assertEqual(500, len({a["name"] for a in accounts}))
        people = [p for a in accounts for p in a["people"]]
        self.assertEqual(1988, len({p["id"] for p in people}))
        self.assertEqual(1988, len({p["name"] for p in people}))
        for invalid in (7, 501, 8.0, "8", None):
            with self.assertRaises(ValueError):
                snapshot(size=invalid)

    def test_provider_cannot_verify_or_grant_permission(self):
        class Provider:
            def suggest(self, account_id):
                if account_id == "northstar":
                    return Candidate("Mira Patel", "VP of Engineering", "Test", 1.0)
                return None

        state = snapshot(Provider())
        account = state["accounts"][0]
        person = account["people"][1]
        self.assertEqual("inferred", person["link"])
        self.assertEqual("unknown", person["permission"])
        self.assertEqual("review", person["decision"])
        self.assertEqual(80, account["score"])
        with self.assertRaises(ValueError):
            apply(state, {"type": "queue", "person_id": person["id"]})

    def test_anonymous_visit_updates_account_only_and_retry_does_nothing(self):
        action = {"type": "visit", "account_id": "northstar", "event_id": "evt-41"}
        people = deepcopy(self.northstar["people"])
        apply(self.state, action)
        self.assertEqual(87, self.northstar["score"])
        self.assertEqual(people, self.northstar["people"])
        newest, prior = self.northstar["events"][:2]
        self.assertGreater(newest["at"], prior["at"])
        self.assertIsNone(newest["person_id"])
        after = deepcopy(self.state)
        apply(self.state, action)
        self.assertEqual(after, self.state)
        self.assert_rejected({**action, "account_id": "kiln"})
        self.assert_rejected({**action, "event_id": "northstar-e2"})

    def test_visit_reorders_accounts_and_caps_score(self):
        for _ in range(5):
            apply(self.state, {"type": "visit", "account_id": "cinder"})
        first = self.state["accounts"][0]
        self.assertEqual("cinder", first["id"])
        self.assertEqual(100, first["score"])
        self.assertEqual(10, len(first["events"]))

    def test_queue_then_simulate_only_once(self):
        queue = {"type": "queue", "person_id": self.contact["id"]}
        simulate = {**queue, "type": "simulate"}
        self.assert_rejected(simulate)
        apply(self.state, queue)
        self.assertEqual("queued", self.contact["decision"])
        self.assert_rejected(queue)
        apply(self.state, simulate)
        self.assertEqual("simulated", self.contact["decision"])
        self.assert_rejected(simulate)
        self.assert_rejected(queue)

    def test_withdraw_cancels_queue(self):
        queue = {"type": "queue", "person_id": self.contact["id"]}
        apply(self.state, queue)
        apply(self.state, {**queue, "type": "withdraw"})
        self.assertEqual("withdrawn", self.contact["permission"])
        self.assertEqual("blocked", self.contact["decision"])
        self.assert_rejected({**queue, "type": "simulate"})
        self.assert_rejected(queue)

    def test_rechecks_current_evidence_at_execution(self):
        apply(self.state, {"type": "queue", "person_id": self.contact["id"]})
        for field, value in [("permission", "unknown"), ("permission", "withdrawn"),
                             ("link", "inferred"), ("requested", False)]:
            with self.subTest(field=field, value=value):
                old = self.contact[field]
                self.contact[field] = value
                self.assert_rejected({"type": "simulate", "person_id": self.contact["id"]})
                self.contact[field] = old

    def test_strict_action_validation(self):
        visit = {"type": "visit", "account_id": "northstar"}
        for action in (
            None, [], {}, {"type": []}, {"type": "send", "person_id": "northstar-p1"},
            {**visit, "person_id": "northstar-p1"}, {**visit, "account_id": "nope"},
            {**visit, "event_id": "a" * 65}, {**visit, "event_id": []},
            {**visit, "event_id": "bad\nvalue"}, {"type": "queue"},
            {"type": "queue", "person_id": "northstar-p3"},
            {"type": "queue", "person_id": "northstar-p2", "permission": "granted"},
            {"type": "withdraw", "person_id": "nope"},
        ):
            with self.subTest(action=action):
                self.assert_rejected(action)


if __name__ == "__main__":
    unittest.main()
