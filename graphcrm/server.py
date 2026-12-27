"""Small loopback HTTP app. No directory listing, arbitrary Cypher or email transport."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .neo4j import Neo4jError
from .network import Network
from .workspace import Conflict

STATIC = Path(__file__).with_name("static")
ROUTES = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}
NETWORK_ROUTES = {
    "/": ("network.html", "text/html"),
    "/network.js": ("network.js", "text/javascript"),
    "/network.css": ("network.css", "text/css"),
}
MAX_BODY = 1024


class Handler(BaseHTTPRequestHandler):
    server_version = "GraphCRM"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, *args):
        # Never record request bodies, query strings or client identifiers.
        pass

    def _respond(self, status, data, kind="application/json"):
        if kind == "application/json":
            data = json.dumps(data, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
                         "object-src 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)

    def _allowed(self):
        hosts = {f"{name}:{self.server.server_port}" for name in ("127.0.0.1", "localhost")}
        host = self.headers.get("Host")
        origin = self.headers.get("Origin")
        if (host not in hosts or len(self.headers.get_all("Host", [])) != 1
                or len(self.headers.get_all("Origin", [])) > 1
                or (origin is not None and origin != "http://" + host)
                or self.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site")):
            self._respond(403, {"error": "Local requests only."})
            return False
        return True

    def do_GET(self):
        if not self._allowed():
            return
        routes = NETWORK_ROUTES if isinstance(self.server.workspace, Network) else ROUTES
        if self.path in routes:
            filename, mime = routes[self.path]
            self._respond(200, (STATIC / filename).read_bytes(), mime)
        elif self.path == "/api/state":
            self._respond(200, self.server.workspace.read())
        else:
            self._respond(404, {"error": "Unknown resource."})

    def do_POST(self):
        if not self._allowed():
            return
        if self.path != "/api/action":
            return self._respond(404, {"error": "Unknown action path."})
        if (self.headers.get_content_type() != "application/json"
                or len(self.headers.get_all("Content-Type", [])) != 1):
            return self._respond(415, {"error": "Expected application/json."})
        sizes = self.headers.get_all("Content-Length", [])
        if (self.headers.get("Transfer-Encoding") or len(sizes) != 1
                or not sizes[0].isascii() or not sizes[0].isdigit() or len(sizes[0]) > 5):
            return self._respond(400, {"error": "Invalid request length."})
        size = int(sizes[0])
        if size > (8192 if isinstance(self.server.workspace, Network) else MAX_BODY):
            return self._respond(413, {"error": "Action too large."})
        try:
            payload = self.rfile.read(size)
            if len(payload) != size:
                raise ValueError
            body = json.loads(payload.decode("utf-8"))
            if not isinstance(body, dict) or body.keys() != {"revision", "action"}:
                raise ValueError
            state = self.server.workspace.change(body["revision"], body["action"])
        except (ValueError, RecursionError):
            return self._respond(400, {"error": "Invalid action for the current state."})
        except Conflict as error:
            return self._respond(409, {"error": str(error)})
        except OSError:
            return self._respond(503, {"error": "Check local files and restart before retrying."})
        except Neo4jError:
            return self._respond(503, {"error": "Graph sync failed. Check Neo4j and retry."})
        self._respond(200, state)


def make_server(workspace, port, *, container=False):
    host = "0.0.0.0" if container else "127.0.0.1"
    server = ThreadingHTTPServer((host, port), Handler)
    server.workspace = workspace
    return server
