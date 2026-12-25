"""Run with python3 -m graphcrm [--neo4j] [--port 8080]."""

import argparse
import os
import sys
import time

from .neo4j import Neo4jError
from .server import make_server
from .workspace import Workspace


def main():
    parser = argparse.ArgumentParser(description="GraphCRM synthetic local workspace")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--neo4j", action="store_true", help="project the demo to local Neo4j")
    parser.add_argument("--accounts", type=int, default=8, help="seed 8 to 500 accounts")
    args = parser.parse_args()
    if not 8 <= args.accounts <= 500:
        parser.error("Use between 8 and 500 accounts.")
    if not 1 <= args.port <= 65535:
        parser.error("Use a port between 1 and 65535.")
    container = os.getenv("GRAPHCRM_CONTAINER") == "1"
    deadline = time.monotonic() + (90 if container else 0)
    while True:
        try:
            workspace = Workspace(graph=args.neo4j, size=args.accounts)
            break
        except Neo4jError as error:
            if time.monotonic() >= deadline:
                sys.exit(str(error))
            time.sleep(2)

    with make_server(workspace, args.port, container=container) as server:
        print(f"GraphCRM at http://127.0.0.1:{args.port}  [{workspace.state['backend']}]", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
