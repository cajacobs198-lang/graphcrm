"""Atomic in-process demo actions with optional graph projection."""

from copy import deepcopy
from threading import Lock

from . import model, neo4j


class Conflict(Exception):
    """A different client has already advanced the demo."""


class Workspace:
    def __init__(self, graph=False, size=8):
        self.lock = Lock()
        self.graph = graph
        self.size = size
        self.state = self._prepare(model.snapshot(size=self.size), 0)

    def _prepare(self, state, rev):
        if self.graph:
            ranking = neo4j.sync(state)["ranking"]
            by_id = {a["id"]: a for a in state["accounts"]}
            if len(ranking) != len(by_id) or set(ranking) != set(by_id):
                raise neo4j.Neo4jError("Graph and workspace disagree.")
            state["accounts"] = [by_id[uid] for uid in ranking]
        state["backend"] = "Neo4j" if self.graph else "In memory"
        state["revision"] = rev
        return state

    def read(self):
        with self.lock:
            return deepcopy(self.state)

    def change(self, revision, action):
        with self.lock:
            if type(revision) is not int or not isinstance(action, dict):
                raise ValueError("Invalid revision or action.")
            if self.state["revision"] != revision:
                raise Conflict("The demo changed. Reloaded the latest view.")
            if action == {"type": "reset"}:
                draft = model.snapshot(size=self.size)
            else:
                draft = deepcopy(self.state)
                model.apply(draft, action)
            self.state = self._prepare(draft, revision + 1)
            return deepcopy(self.state)
