"""In-memory, synthetic CRM. Actions only modify the supplied snapshot."""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Protocol
from uuid import uuid4

from .ontology import INTENT


@dataclass(frozen=True)
class Candidate:
    """An unverified suggestion. Providers cannot assert identity or permission."""

    name: str
    title: str
    source: str
    confidence: float


class IdentityProvider(Protocol):
    def suggest(self, account_id: str) -> Candidate | None: ...


class MockProvider:
    """Fictional suggestions for the seeded accounts."""

    _suggestions = {
        "northstar": Candidate("Sam Ortega", "Security Lead", "Demo provider", 0.73),
        "cinder": Candidate("Evan Booth", "Data Lead", "Demo provider", 0.82),
        "orbit": Candidate("Jo Bell", "Product Director", "Demo provider", 0.64),
        "willow": Candidate("Ari Keene", "CTO", "Demo provider", 0.67),
        "juniper": Candidate("Devin Frost", "VP of Sales", "Demo provider", 0.79),
        "kiln": Candidate("Lena Cole", "Operations Lead", "Demo provider", 0.58),
    }

    def suggest(self, account_id: str) -> Candidate | None:
        return self._suggestions.get(account_id)


EVENT_LIMIT = 100
_START = datetime(2026, 12, 18, 16, tzinfo=timezone.utc)


def _score(account: dict) -> None:
    visitors = {event["person_id"] for event in account["events"]}
    verified = sum(
        p["link"] == "verified" and p["id"] in visitors for p in account["people"]
    )
    activity = sum(INTENT["activity"][e["kind"]] for e in account["events"])
    bonus = INTENT["distinct_verified_actor"] * verified
    cap = INTENT["cap"]
    account["score"] = min(cap, activity + bonus)
    account["score_detail"] = (
        f"{activity} activity points + {bonus} verified engagement points"
        + (f" (capped at {cap})" if activity + bonus > cap else "")
    )


def _policy(person: dict) -> tuple[str, str]:
    if person["permission"] == "withdrawn":
        return "blocked", "Email permission withdrawn."
    if person["link"] != "verified":
        return "review", "Identity inferred. Verify before follow-up."
    if person["permission"] != "granted":
        return "review", "No confirmed email permission."
    if person["requested"] is not True:
        return "review", "No demo request on record."
    return "eligible", "Verified request with email permission."


# Each activity points to a one-based contact slot or None for anonymous traffic.
# A None contact slot is reserved for a provider suggestion, never an event actor.
_SEEDS = (
    (
        "northstar", "Northstar Labs", "Biotechnology", "Evaluating", "Alex Rivera",
        [("Mira Patel", "VP of Engineering", "granted"), None,
         ("Robin Park", "Head of Operations", "withdrawn")],
        [("pricing", None), ("demo", 1), ("security", 1), ("webinar", 3),
         ("docs", 1), ("pricing", None)],
    ),
    (
        "cinder", "Cinder Works", "Manufacturing", "Evaluating", "Lee Chen",
        [("Owen Vale", "CTO", "granted"), None,
         ("Ivy Ramos", "Finance Director", "unknown")],
        [("demo", 1), ("webinar", 3), ("security", 3), ("docs", 1), ("pricing", None)],
    ),
    (
        "meridian", "Meridian Field", "Logistics", "Customer", "Jamie Ford",
        [("Jules Grant", "Product Manager", "granted"),
         ("Zoe Li", "VP of Product", "granted"),
         ("Max Wilder", "Staff Engineer", "unknown"),
         ("Kai Diaz", "IT Director", "withdrawn")],
        [("security", 1), ("webinar", 2), ("pricing", None), ("docs", 3), ("docs", 2)],
    ),
    (
        "orbit", "Orbit Grove", "Software", "Evaluating", "Alex Rivera",
        [("Noah Ross", "Founder", "granted"), None],
        [("demo", 1), ("docs", 1), ("pricing", None), ("docs", 1)],
    ),
    (
        "willow", "Willow Forge", "Energy", "Exploring", "Lee Chen",
        [("Maya Singh", "Program Lead", "unknown"), None],
        [("webinar", 1), ("docs", 1), ("security", 1), ("pricing", None)],
    ),
    (
        "calico", "Calico Harbor", "Education", "Customer", "Jamie Ford",
        [("Taylor Ward", "Data Engineer", "withdrawn"),
         ("Ada Reyes", "Design Lead", "granted")],
        [("security", 1), ("docs", 1), ("docs", 1)],
    ),
    (
        "juniper", "Juniper Tide", "Retail", "Exploring", "Lee Chen",
        [("Emil Lane", "VP of Operations", "granted"), None],
        [("webinar", 1), ("docs", 1), ("pricing", None)],
    ),
    (
        "kiln", "Kiln Ledger", "Financial services", "Exploring", "Jamie Ford",
        [("Avery Reed", "CFO", "unknown"), None],
        [("pricing", None), ("docs", None), ("security", None)],
    ),
)


def _seeds(size: int):
    """Extend the hand-built examples with repeatable, fictional fixtures."""
    yield from _SEEDS
    prefixes = "Alder Birch Cedar Dale Ember Fern Grove Haven Iris Jade Kite Lark Maple".split()
    suffixes = (
        "Bend Cove Drift Echo Field Glen Hill Isle Lake Moor Park Reef Ridge Vale Well".split()
    )
    units = ("Studio", "Labs", "Group")
    first = "Nia Vera Leon Moe Finn Amy Grace Luca Toby Mia".split()
    last = "Levy Lu Vale Mills Dean Walsh Yu Shaw Dunn Noor".split()
    roles = ("Director", "Engineer", "Product Lead", "Analyst")
    statuses = ("granted", "unknown", "granted", "withdrawn")
    for i in range(size - len(_SEEDS)):
        unit, place = divmod(i, len(prefixes) * len(suffixes))
        left, right = divmod(place, len(suffixes))
        name = f"{prefixes[left]} {suffixes[right]} {units[unit]}"
        _, _, industry, stage, owner, _, _ = _SEEDS[i % len(_SEEDS)]
        contacts = []
        for j, role in enumerate(roles):
            # Permute the 2,000 possible full names to keep each team varied.
            n = ((4 * i + j) * 37) % 2000
            person = f"{first[n % 10]} {chr(65 + n // 100)}. {last[n // 10 % 10]}"
            contacts.append((person, role, statuses[(i // 4 + j) % 4]))
        events = [("demo" if i % 4 == 0 else "webinar", 1), ("docs", 1), ("pricing", None)]
        if i % 2:
            events.append(("security", 2))
        if i % 3:
            events.append(("pricing", None))
        if i % 5:
            events.append(("docs", 3))
        yield f"example-{i + 1}", name, industry, stage, owner, contacts, events


def _event(event_id: str, kind: str, actor: str | None, at: datetime) -> dict:
    return {
        "id": event_id, "kind": kind, "person_id": actor, "at": at.isoformat(),
        "source": {"demo": "Demo request", "webinar": "Webinar"}.get(kind, "Website"),
    }


def _rank(accounts: list[dict]) -> None:
    accounts.sort(key=lambda account: (-account["score"], account["name"], account["id"]))


def snapshot(provider: IdentityProvider | None = None, *, size: int = 8) -> dict:
    """Build a fresh graph. No seed records reference actual visitor data."""
    if not isinstance(size, int) or not 8 <= size <= 500:
        raise ValueError("Expected 8 to 500 accounts")
    if provider is None:
        provider = MockProvider()
    accounts = []
    for index, seed in enumerate(_seeds(size)):
        key, name, industry, stage, owner, contacts, activity = seed
        people = []
        for slot, contact in enumerate(contacts, start=1):
            if contact is None:
                suggestion = provider.suggest(key)
                if suggestion is None:
                    continue
                if not 0 <= suggestion.confidence <= 1:
                    raise ValueError("Invalid provider confidence")
                person = {
                    "name": suggestion.name, "title": suggestion.title,
                    "source": suggestion.source, "confidence": suggestion.confidence,
                    "link": "inferred", "permission": "unknown", "requested": False,
                }
            else:
                full_name, title, permission = contact
                requested = ("demo", slot) in activity
                person = {
                    "name": full_name, "title": title, "permission": permission,
                    "source": "Demo request" if requested else "CRM record",
                    "confidence": 1.0, "link": "verified", "requested": requested,
                }
            person["id"] = f"{key}-p{slot}"
            person["decision"], person["reason"] = _policy(person)
            people.append(person)
        events = [
            _event(f"{key}-e{i + 1}", kind, f"{key}-p{slot}" if slot else None,
                   _START - timedelta(hours=3 * index + 13 * i))
            for i, (kind, slot) in enumerate(activity)
        ]
        account = {
            "id": key, "name": name, "industry": industry, "stage": stage,
            "owner": owner, "people": people, "events": events,
        }
        _score(account)
        accounts.append(account)
    _rank(accounts)
    return {"accounts": accounts, "score_cap": INTENT["cap"], "event_limit": EVENT_LIMIT}


def _visit(accounts: list[dict], action: dict) -> None:
    if set(action) not in ({"type", "account_id"}, {"type", "account_id", "event_id"}):
        raise ValueError("Expected account_id and optional event_id")
    account = next((a for a in accounts if a["id"] == action["account_id"]), None)
    if account is None:
        raise ValueError("Unknown account")
    event_id = action.get("event_id", uuid4().hex)
    if not isinstance(event_id, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", event_id
    ):
        raise ValueError("Invalid event_id")
    latest = _START
    for owner in accounts:
        for event in owner["events"]:
            if event_id == event["id"]:
                anonymous = event["person_id"] is None
                if owner is account and event["kind"] == "pricing" and anonymous:
                    return  # Retry of the same anonymous visit.
                raise ValueError("Conflicting event_id")
            latest = max(latest, datetime.fromisoformat(event["at"]))
    if len(account["events"]) >= EVENT_LIMIT:
        raise ValueError("Event limit reached. Reset the demo.")
    visit = _event(event_id, "pricing", None, latest + timedelta(minutes=1))
    account["events"].insert(0, visit)
    _score(account)
    _rank(accounts)


def apply(state: dict, action: dict) -> None:
    """Apply one local action. No message is ever sent, even by simulate."""
    if not isinstance(action, dict):
        raise ValueError("Expected an action object")
    kind = action.get("type")
    if kind == "visit":
        _visit(state["accounts"], action)
        return
    if kind not in ("withdraw", "queue", "simulate") or set(action) != {"type", "person_id"}:
        raise ValueError("Expected a contact action and person_id")
    person = next(
        (p for a in state["accounts"] for p in a["people"] if p["id"] == action["person_id"]),
        None,
    )
    if person is None:
        raise ValueError("Unknown person")
    if kind == "withdraw":
        person["permission"] = "withdrawn"
        person["decision"], person["reason"] = _policy(person)
        return

    # Re-check the underlying evidence at both queue time and execution time.
    eligibility, reason = _policy(person)
    if eligibility != "eligible":
        raise ValueError(reason)
    if kind == "queue" and person["decision"] == "eligible":
        person.update(decision="queued", reason="Queued for local simulation.")
    elif kind == "simulate" and person["decision"] == "queued":
        person.update(decision="simulated", reason="Simulated locally. No email sent.")
    else:
        raise ValueError("Invalid follow-up transition")
