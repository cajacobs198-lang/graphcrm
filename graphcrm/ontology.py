"""Shared graph vocabulary and the default intent weights."""

from json import loads
from pathlib import Path

GRAPH = Path(__file__).resolve().parents[1] / "graph"
SCHEMA = loads((GRAPH / "ontology.json").read_text(encoding="utf-8"))
INTENT = SCHEMA["intent"]
