"""Revision-checked relationship workspace with optional append-only JSON-LD updates."""

import json
import os
from copy import deepcopy
from datetime import date, datetime, timezone
from threading import Lock
from uuid import uuid4

from . import neo4j
from .relationships import CONTEXT, FILES, STAGES, project, read_nodes, text
from .sample import example
from .workspace import Conflict

LOGS = {"sales": ("events.jsonl", "crm:StageUpdate"),
        "referral": ("partner-events.jsonl", "crm:ReferralUpdate")}


def stamp(folder, pipeline):
    paths = [folder / name for name in FILES] if folder else []
    if pipeline:
        paths.append(pipeline)
    version = []
    for path in paths:
        try:
            stat = path.stat()
            version.append((stat.st_ino, stat.st_size, stat.st_mtime_ns))
        except FileNotFoundError:
            version.append(None)
    return version


def append_event(path, event):
    # One local writer. The inputs are never rewritten.
    line = json.dumps(event, ensure_ascii=False, allow_nan=False).encode() + b"\n"
    flags = os.O_APPEND | os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags, 0o600), "a+b") as stream:
        if stream.seek(0, os.SEEK_END):
            stream.seek(-1, os.SEEK_END)
            if stream.read(1) != b"\n":
                line = b"\n" + line
        stream.write(line)
        stream.flush()
        os.fsync(stream.fileno())


def update(person, action):
    if set(action) - {"type", "id", "lane", "stage", "note", "next", "due"}:
        raise ValueError
    lane = text(action.get("lane"))
    if action.get("type") != "stage" or lane not in LOGS or not person[lane] or person["blocked"]:
        raise ValueError
    stage = text(action.get("stage"))
    if stage not in STAGES[lane] or stage == "Hold":
        raise ValueError
    note = text(action.get("note")).strip()
    due, task = action.get("due", ""), action.get("next", "")
    if not isinstance(due, str) or not isinstance(task, str) or len(note) > 300 or len(task) > 200:
        raise ValueError
    if due and (date.fromisoformat(due).isoformat() != due or not task.strip()):
        raise ValueError
    if stage in ("Closed", "Lost", "Won", "DoNotContact") and (task or due):
        raise ValueError
    event = {"@context": CONTEXT, "@type": ["Action", LOGS[lane][1]],
             "@id": "urn:uuid:" + str(uuid4()), "object": {"@id": person[lane]["id"]},
             "crm:contact": {"@id": person["id"]}, "crm:stage": stage,
             "description": note, "endTime": datetime.now(timezone.utc).isoformat()}
    if task.strip():
        event["crm:next"] = task.strip()
    if due:
        event["crm:due"] = due
    return event


class Network:
    def __init__(self, folder=None, pipeline=None, *, write=False, graph=False):
        if folder is None and (pipeline or write):
            raise ValueError("A local directory is required for event logs or board matching.")
        self.lock = Lock()
        self.folder, self.pipeline = folder, pipeline
        self.write, self.graph = write, graph
        self.version = stamp(folder, pipeline)
        self.nodes = list(read_nodes(folder) if folder else example())
        self.accounts = json.loads(pipeline.read_text(encoding="utf-8"))["accounts"] if pipeline else []
        self.state = {"revision": 0, "people": project(self.nodes, self.accounts),
                      "stages": STAGES, "editable": not folder or write,
                      "backend": "JSONL · event log" if write else "JSONL · read only" if folder else "Synthetic demo"}
        self._check_files()
        if graph:
            neo4j.sync_network(self.state["people"])
            self.state["projection"] = "Neo4j"

    def _check_files(self):
        if stamp(self.folder, self.pipeline) != self.version:
            raise Conflict("Source files changed. Restart to reload before saving.")

    def read(self):
        with self.lock:
            return deepcopy(self.state)

    def change(self, revision, action):
        with self.lock:
            if type(revision) is not int or not isinstance(action, dict) or not self.state["editable"]:
                raise ValueError
            if revision != self.state["revision"]:
                raise Conflict("Another tab saved first. Review the latest state and try again.")
            person = next((p for p in self.state["people"] if p["id"] == action.get("id")), None)
            if person is None:
                raise ValueError
            event = update(person, action)
            people = project([*self.nodes, event], self.accounts)
            if self.write:
                self._check_files()
                append_event(self.folder / LOGS[action["lane"]][0], event)
                self.version = stamp(self.folder, self.pipeline)
            self.nodes.append(event)
            self.state.update(people=people, revision=revision + 1)
            if self.graph:
                # The event log is authoritative. Never tell a client to resubmit a saved event.
                try:
                    neo4j.sync_network(people)
                    self.state["projection"] = "Neo4j"
                except neo4j.Neo4jError:
                    self.state["projection"] = "Neo4j stale · restart to rebuild"
            return deepcopy(self.state)
