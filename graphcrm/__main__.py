"""Run with python3 -m graphcrm [--neo4j] [--port 8080]."""

import argparse
import os
import sys
import time
from pathlib import Path

from .neo4j import Neo4jError
from .network import Network
from .server import make_server
from .workspace import Conflict, Workspace


def main():
    parser = argparse.ArgumentParser(description="GraphCRM local workspace")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--neo4j", action="store_true", help="project the selected workspace to local Neo4j")
    parser.add_argument("--accounts", type=int, default=8, help="seed 8 to 500 accounts")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--relationships", action="store_true", help="try the synthetic referral board")
    mode.add_argument("--jsonl", type=Path, metavar="DIR", help="open local compact JSON-LD files")
    parser.add_argument("--pipeline", type=Path, help="match a local Network board snapshot by ID and URL")
    parser.add_argument("--write-events", action="store_true", help="append stage updates to local event logs")
    parser.add_argument("--check", action="store_true", help="validate relationships offline and exit")
    args = parser.parse_args()
    if (args.pipeline or args.write_events) and not args.jsonl:
        parser.error("--pipeline and --write-events require --jsonl DIR.")
    if args.check and (not (args.jsonl or args.relationships) or args.neo4j or args.write_events):
        parser.error("--check requires a relationship input and no writes or projections.")
    if not 8 <= args.accounts <= 500:
        parser.error("Use between 8 and 500 accounts.")
    if not 1 <= args.port <= 65535:
        parser.error("Use a port between 1 and 65535.")
    container = os.getenv("GRAPHCRM_CONTAINER") == "1"
    deadline = time.monotonic() + (90 if container else 0)
    while True:
        try:
            if args.relationships or args.jsonl:
                if container and args.jsonl and not args.check:
                    parser.error("Use local files only in loopback mode outside Compose.")
                workspace = Network(args.jsonl, args.pipeline, write=args.write_events, graph=args.neo4j)
                if args.check:
                    people = workspace.state["people"]
                    review = sum(p["review"] for p in people)
                    print(f"{len(people)} contacts, {sum(bool(p['board']) for p in people)} board matches, "
                          f"{sum(bool(p['referral']) for p in people)} referrals, "
                          f"{review} to review for sent activity")
                    return
            else:
                workspace = Workspace(graph=args.neo4j, size=args.accounts)
            break
        except (Conflict, ValueError, OSError, KeyError, TypeError, AttributeError) as error:
            sys.exit(str(error) if isinstance(error, (Conflict, ValueError)) else "Invalid or unreadable workspace.")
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
