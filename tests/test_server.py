"""Exercise the HTTP parser and workspace together without binding a socket."""

import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPResponse
from io import BytesIO
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import Mock, patch

from graphcrm import neo4j, server
from graphcrm.workspace import Conflict, Workspace

HOST = "127.0.0.1:8080"
VISIT = {"type": "visit", "account_id": "northstar", "event_id": "visit-1"}


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.app = SimpleNamespace(server_port=8080, workspace=Workspace())

    def request(self, path="/api/state", *, method="GET", host=HOST, headers=(), body=b""):
        lines = [f"{method} {path} HTTP/1.1"]
        if host is not None:
            lines.append(f"Host: {host}")
        lines.extend(headers)
        wire = ("\r\n".join(lines) + "\r\n\r\n").encode() + body
        conn, output = Mock(), BytesIO()
        conn.makefile.return_value = BytesIO(wire)
        conn.sendall.side_effect = output.write
        server.Handler(conn, ("127.0.0.1", 12345), self.app)

        output.seek(0)
        conn.makefile.return_value = output
        response = HTTPResponse(conn)
        response.begin()
        self.addCleanup(response.close)
        return response

    def post(self, payload, *, headers=(), path="/api/action"):
        body = json.dumps(payload).encode()
        return self.request(path, method="POST", body=body, headers=(
            "Content-Type: application/json", f"Content-Length: {len(body)}", *headers,
        ))

    def test_loopback_is_default_binding(self):
        with patch.object(server, "ThreadingHTTPServer") as create:
            server.make_server(self.app.workspace, 8080)
            create.assert_called_once_with(("127.0.0.1", 8080), server.Handler)

    def test_state_and_response_headers(self):
        response = self.request(host="localhost:8080")
        self.assertEqual(response.status, 200)
        self.assertEqual(response.headers.get_content_type(), "application/json")
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["Cross-Origin-Resource-Policy"], "same-origin")
        self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])
        self.assertEqual(json.load(response), self.app.workspace.read())

    def test_static_assets_and_route_allowlist(self):
        for path, mime in (("/", "text/html"), ("/app.js", "text/javascript"),
                           ("/style.css", "text/css")):
            with self.subTest(path=path):
                response = self.request(path)
                self.assertEqual(response.status, 200)
                self.assertEqual(response.headers.get_content_type(), mime)
                self.assertTrue(response.read())
        for path in ("/.git/config", "/../graphcrm/model.py", "/api/action", "/api/state?q=1"):
            self.assertEqual(self.request(path).status, 404)
        self.assertEqual(self.post({}, path="/api/state").status, 404)

    def test_disallow_other_hosts_and_origins(self):
        for host in (None, "localhost", "localhost:9000", "example.org:8080"):
            self.assertEqual(self.request(host=host).status, 403)
        for header in (
            f"Host: {HOST}", "Origin: null", "Origin: https://example.org",
            "Origin: http://127.0.0.1:8081", "Sec-Fetch-Site: cross-site",
            "Sec-Fetch-Site: same-site",
        ):
            with self.subTest(header=header):
                self.assertEqual(self.request(headers=(header,)).status, 403)
                response = self.post({"revision": 0, "action": VISIT}, headers=(header,))
                self.assertEqual(response.status, 403)
        duplicate = (f"Origin: http://{HOST}", "Origin: https://example.org")
        self.assertEqual(self.post({"revision": 0, "action": VISIT}, headers=duplicate).status, 403)
        self.assertEqual(self.app.workspace.read()["revision"], 0)

    def test_reject_invalid_body_framing_or_encoding(self):
        content = "Content-Type: application/json"
        length = "Content-Length: 2"
        valid = json.dumps({"revision": 0, "action": VISIT}).encode()
        for headers, data, status in (
            ((length,), b"{}", 415),
            (("Content-Type: text/plain", length), b"{}", 415),
            ((content, "Content-Type: text/plain", f"Content-Length: {len(valid)}"), valid, 415),
            ((content, f"Content-Length: {len(valid) + 1}"), valid, 400),
            ((content,), b"", 400),
            ((content, "Content-Length: -1"), b"", 400),
            ((content, "Content-Length: NaN"), b"", 400),
            ((content, length, length), b"{}", 400),
            ((content, length, "Transfer-Encoding: chunked"), b"{}", 400),
            ((content, f"Content-Length: {server.MAX_BODY + 1}"), b"", 413),
            ((content, length), b"{{", 400),
            ((content, length), b"\xff\xfe", 400),
        ):
            with self.subTest(headers=headers, data=data):
                self.app.workspace = Workspace()
                response = self.request("/api/action", method="POST", headers=headers, body=data)
                self.assertEqual(response.status, status)
                self.assertEqual(self.app.workspace.read()["revision"], 0)

    def test_invalid_actions_never_change_state(self):
        original = self.app.workspace.read()
        for payload in (
            [], {}, {"revision": 0}, {"action": VISIT}, {"revision": False, "action": VISIT},
            {"revision": 0, "action": VISIT, "extra": True},
            {"revision": 0, "action": None}, {"revision": 0, "action": {"type": "send"}},
            {"revision": 0, "action": {"type": "reset", "unexpected": True}},
        ):
            with self.subTest(payload=payload):
                self.assertEqual(self.post(payload).status, 400)
        self.assertEqual(self.app.workspace.read(), original)

    def test_successful_action_and_stale_revision(self):
        message = {"revision": 0, "action": VISIT}
        response = self.post(message, headers=(f"Origin: http://{HOST}",))
        self.assertEqual(response.status, 200)
        state = json.load(response)
        self.assertEqual(state["revision"], 1)
        self.assertEqual(state["accounts"][0]["score"], 87)
        self.assertIsNone(state["accounts"][0]["events"][0]["person_id"])
        self.assertEqual(self.post(message).status, 409)
        self.assertEqual(json.load(self.request()), state)

    def test_only_one_client_can_apply_the_same_revision(self):
        start = Barrier(2, timeout=5)

        def attempt(event_id):
            start.wait()
            try:
                self.app.workspace.change(0, {**VISIT, "event_id": event_id})
            except Conflict:
                return False
            return True

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(attempt, ("first", "second"))), 1)
        state = self.app.workspace.read()
        self.assertEqual(state["revision"], 1)
        self.assertEqual(state["accounts"][0]["score"], 87)

    def test_withdrawal_blocks_both_stale_and_fresh_simulation(self):
        def action(revision, kind):
            return self.post({
                "revision": revision,
                "action": {"type": kind, "person_id": "northstar-p1"},
            })

        self.assertEqual(action(0, "queue").status, 200)
        self.assertEqual(action(1, "withdraw").status, 200)
        self.assertEqual(action(1, "simulate").status, 409)
        self.assertEqual(action(2, "simulate").status, 400)
        state = json.load(self.request())
        self.assertEqual(state["revision"], 2)
        self.assertEqual(state["accounts"][0]["people"][0]["decision"], "blocked")

    def test_read_and_change_return_copies_and_reset_preserves_size(self):
        workspace = Workspace(size=10)
        before = workspace.read()
        workspace.read()["accounts"].clear()
        after = workspace.change(0, VISIT)
        after["accounts"].clear()
        self.assertEqual(len(workspace.read()["accounts"]), 10)
        self.assertEqual(workspace.change(1, {"type": "reset"}), {**before, "revision": 2})

    @patch.object(neo4j, "sync")
    def test_graph_order_and_failed_projection_rollback(self, sync):
        ids = [item["id"] for item in self.app.workspace.read()["accounts"]]
        sync.side_effect = [
            {"ranking": ids[::-1]}, neo4j.Neo4jError("private"),
            {"ranking": ids[:-1]}, {"ranking": [ids[0]] * len(ids)},
        ]
        self.app.workspace = Workspace(graph=True)
        before = self.app.workspace.read()
        self.assertEqual(before["backend"], "Neo4j")
        self.assertEqual([a["id"] for a in before["accounts"]], ids[::-1])
        for _ in range(3):
            response = self.post({"revision": 0, "action": VISIT})
            self.assertEqual(response.status, 503)
            self.assertNotIn(b"private", response.read())
            self.assertEqual(self.app.workspace.read(), before)
