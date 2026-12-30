"""All inputs in this suite are generated, including the local event logs."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from graphcrm import neo4j
from graphcrm.network import Network
from graphcrm.relationships import project, read_nodes
from graphcrm.sample import example
from graphcrm.workspace import Conflict


def change(**fields):
    action = dict(type="stage", lane="referral", id="urn:demo:a",
                  stage="Introduction requested", note="Requested a fictional introduction")
    return {**action, **fields}


class NetworkTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.source = self.folder / "crm.jsonl"
        self.nodes = list(example())
        self.source.write_text("\n".join(map(json.dumps, self.nodes)), encoding="utf-8")

    def test_replay_references_and_redaction(self):
        person = self.nodes[1]
        person.update(email="example@example.invalid", telephone="private")
        rows = project([*reversed(self.nodes), *self.nodes])
        self.assertEqual(len(rows), 5)
        self.assertEqual([p["name"] for p in rows if p["review"]], ["Ari Reed"])
        self.assertNotIn("example.invalid", json.dumps(rows))
        self.assertNotIn("private", json.dumps(rows))
        case = next(p for p in rows if p["id"] == person["@id"])
        self.assertEqual(case["introducers"], ["Rory Lane"])
        self.assertFalse(case["review"])
        self.assertTrue(next(p for p in rows if p["name"] == "Kai Lake")["blocked"])
        with self.assertRaises(ValueError):
            project(self.nodes + [{**person, "name": "Conflict"}])
        with self.assertRaises(ValueError):
            project(self.nodes[1:])

    def test_remote_context_rejected_without_fetch(self):
        self.source.write_text(json.dumps({**self.nodes[0], "@context": "https://example.invalid"}))
        with self.assertRaisesRegex(ValueError, "line 1"):
            Network(self.folder)

    def test_network_matching_rejects_conflicts_and_ignores_names(self):
        source = "https://www.linkedin.com/in/fictional-example/"
        account = dict(board="gtm", type="Network", id="x", source=source, stage="New", name="Tess Kim")
        self.assertIsNone(project(self.nodes, [account])[0]["board"])
        self.nodes[1]["url"] = source.upper().replace("/IN/", "/in/") + "?test=1"
        self.assertEqual(project(self.nodes, [account])[0]["board"]["match"], "URL")
        self.nodes[1]["crm:crm_id"] = "x"
        self.assertTrue(project(self.nodes, [dict(account, archived=True)])[0]["blocked"])
        with self.assertRaises(ValueError):
            project(self.nodes, [dict(account, source=source + "other")])
        with self.assertRaises(ValueError):
            project(self.nodes, [account, dict(account, id="y")])

    def test_board_id_matches_without_profile_and_accepts_numbers(self):
        account = dict(board="gtm", type="Network", id=7, stage="Contacted")
        self.nodes[1]["crm:crm_id"] = "7"
        board = project(self.nodes, [account])[0]["board"]
        self.assertEqual((board["id"], board["match"], board["stage"]), ("7", "ID", "Contacted"))
        self.nodes[1]["url"] = "https://www.linkedin.com/in/fictional-example/"
        self.assertEqual(project(self.nodes, [account])[0]["board"]["match"], "ID")
        with self.assertRaisesRegex(ValueError, "disagree"):
            project(self.nodes, [dict(account, source="https://www.linkedin.com/in/someone-else/")])
        for bad in (True, None, " ", 1.5):
            with self.assertRaises(ValueError):
                project(self.nodes, [dict(account, id=bad)])

    def test_checked_mail_review_and_suppressions(self):
        msg = next(n for n in self.nodes if n.get("crm:mailStatus") == "Sent")
        msg["crm:mailStatus"] = "Scheduled"
        self.assertFalse(any(p["review"] for p in project(self.nodes)))
        msg["recipient"] = {"@id": "urn:demo:a"}
        with self.assertRaises(ValueError):
            project(self.nodes)
        review = {"@id": "urn:demo:review", "@type": ["crm:EmailReview", "crm:PhoneReview"],
                  "about": {"@id": "urn:demo:b"}, "crm:phone_status": "Suppressed"}
        contacts = project([*example(), review])
        self.assertTrue(contacts[1]["blocked"])
        self.assertFalse(contacts[0]["introducers"])

    def test_read_only_by_default_and_durable_opt_in(self):
        readonly = Network(self.folder)
        with self.assertRaises(ValueError):
            readonly.change(0, change())
        previous = self.source.read_bytes()
        app = Network(self.folder, write=True)
        app.change(0, change(**{"next": "Follow up", "due": "2030-01-01"}))
        with self.assertRaises(Conflict):
            app.change(0, change())
        self.assertEqual(self.source.read_bytes(), previous)
        self.assertEqual(app.read()["people"], Network(self.folder).read()["people"])
        a = app.read()["people"][0]
        self.assertEqual(a["referral"]["due"], "2030-01-01")
        self.assertEqual(a["sales"]["stage"], "Unreviewed")
        app.change(1, change(lane="sales", stage="DoNotContact"))
        with self.assertRaises(ValueError):
            app.change(2, change())
        self.assertTrue(Network(self.folder).read()["people"][0]["blocked"])
        self.assertEqual(len(list(read_nodes(self.folder))), len(self.nodes) + 2)

    def test_single_writer_and_invalid_actions(self):
        app = Network(self.folder, write=True)
        for params in (dict(due="2030-01-02"), dict(stage="Won"), dict(note=""),
                       dict(lane="none"), dict(id="urn:demo:e"), dict(extra=True)):
            with self.assertRaises(ValueError):
                app.change(0, change(**params))
        self.assertEqual(app.read()["revision"], 0)
        with patch("graphcrm.network.append_event", side_effect=OSError):
            with self.assertRaises(OSError):
                app.change(0, change())
        self.assertEqual(app.read()["revision"], 0)
        (self.folder / "events.jsonl").touch()
        with self.assertRaises(Conflict):
            app.change(0, change())

    def test_projection_is_scoped_and_omits_notes(self):
        with patch("graphcrm.neo4j._commit", return_value=[[5]]) as commit:
            app = Network(graph=True)
            statements = commit.call_args.args
            self.assertNotEqual(statements[-1][1]["scope"], neo4j._SCOPE)
            self.assertNotIn("Tess Kim", json.dumps(statements))
            self.assertNotIn("DETACH", json.dumps(statements))
            commit.side_effect = neo4j.Neo4jError()
            result = app.change(0, change())
            self.assertEqual(result["revision"], 1)
            self.assertIn("stale", result["projection"])
