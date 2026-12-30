"""Local projection of a compact schema.org JSON-LD profile, one node per line."""

import json
from collections import defaultdict
from urllib.parse import unquote, urlsplit

from .ontology import SCHEMA

CONTEXT = {"@vocab": "https://schema.org/", "crm": "https://example.org/fractional-gtm/v1/"}
FILES = ("crm.jsonl", "partners.jsonl", "clay.jsonl", "gmail.jsonl", "linkedin.jsonl",
         "events.jsonl", "partner-events.jsonl")
STAGES = SCHEMA["network"]["stages"]
TRACKS = {"crm:Outreach": "sales", "crm:ReferralPartner": "referral"}
EVENTS = {"crm:StageUpdate": "sales", "crm:ReferralUpdate": "referral"}


def text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected a nonempty string.")
    return value


def ref(value):
    if not isinstance(value, dict):
        raise ValueError("Expected a linked node.")
    return text(value.get("@id"))


def types(node):
    value = node.get("@type")
    if isinstance(value, list) and value:
        return {text(t) for t in value}
    return {text(value)}


def read_nodes(folder):
    for filename in FILES:
        path = folder / filename
        if filename != "crm.jsonl" and not path.exists():
            continue
        with path.open(encoding="utf-8-sig") as stream:
            for number, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                    ref(row)
                    types(row)
                    if row.get("@context") != CONTEXT:
                        raise ValueError
                except (ValueError, RecursionError):
                    raise ValueError(f"Invalid JSON-LD profile at {filename} line {number}.") from None
                yield row


def profile(url):
    """Only use canonical LinkedIn profile paths as secondary keys."""
    parts = urlsplit(url or "")
    path = parts.path.strip("/").split("/")
    if (parts.scheme == "https" and parts.hostname in {"www.linkedin.com", "linkedin.com"}
            and len(path) == 2 and path[0] == "in"):
        return unquote(unquote(path[1])).casefold()
    return ""


def board_id(value):
    """Board exports may use numeric IDs. Compare them as text."""
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    return text(value).strip()


def match_board(people, accounts):
    """Keep external stages separate. Never match on a name or invent a CRM ID."""
    by_id = {}
    by_url = defaultdict(list)
    for account in accounts:
        if account.get("board") != "gtm" or account.get("type") != "Network":
            continue
        account = {**account, "id": board_id(account.get("id"))}
        if account["id"] in by_id:
            raise ValueError("Duplicate board ID.")
        by_id[account["id"]] = account
        url = profile(account.get("source"))
        if url:
            by_url[url].append(account)
    claimed = set()
    seen_keys, seen_profiles = set(), set()
    for person in people.values():
        key = person.get("crm:crm_id")
        key = board_id(key) if key not in (None, "") else ""
        url = profile(person.get("url"))
        if (key and key in seen_keys) or (url and url in seen_profiles):
            raise ValueError("Ambiguous contact identity.")
        seen_keys.add(key)
        seen_profiles.add(url)
        matches = by_url.get(url, [])
        if len(matches) > 1:
            raise ValueError("Ambiguous LinkedIn match.")
        if key and key in by_id:
            account = by_id[key]
            # An ID match stands alone only when one side has no profile link.
            if (matches and matches[0]["id"] != key) or (
                    person.get("url") and account.get("source") and profile(account["source"]) != url):
                raise ValueError("Board ID and profile disagree.")
            method = "ID + URL" if matches else "ID"
        elif matches:
            account, method = matches[0], "URL"
            if key:
                raise ValueError("Conflicting board identity.")
        else:
            continue
        if account["id"] in claimed:
            raise ValueError("Conflicting board identity.")
        claimed.add(account["id"])
        yield ref(person), {"id": account["id"], "stage": account["stage"], "match": method,
                            "archived": bool(account.get("archived"))}


def suppressed(row):
    return bool(row.get("crm:archived") or "Suppressed" in
                (row.get("crm:email_status"), row.get("crm:phone_status")))


def project(nodes, accounts=()):
    """Resolve references before activity. Send only selected fields to the local UI."""
    unique = {}
    for node in nodes:
        key = ref(node)
        if unique.setdefault(key, node) != node:
            raise ValueError("One JSON-LD ID has conflicting definitions.")
    people = {k: n for k, n in unique.items()
              if "Person" in types(n) and "crm:SearchResult" not in types(n)}
    if not people:
        raise ValueError("No contacts found.")
    board = dict(match_board(people, accounts))
    result = {}
    for key, p in people.items():
        links = p.get("knows", [])
        if not isinstance(links, list):
            links = [links]
        knows = sorted({ref(link) for link in links})
        if any(k not in people or k == key for k in knows):
            raise ValueError("Invalid introduction link.")
        company = p.get("crm:current_company", "")
        org = ""
        if "worksFor" in p:
            org = ref(p["worksFor"])
            if org not in unique or "Organization" not in types(unique[org]):
                raise ValueError("Missing employer.")
            company = unique[org]["name"]
        result[key] = {
            "id": key, "name": text(p.get("name")), "company": company, "org": org,
            "title": p.get("jobTitle") or p.get("crm:headline", ""),
            "degree": p.get("crm:connection_degree", ""), "knows": knows,
            "board": board.get(key), "activity": [], "sales": None, "referral": None,
            "blocked": suppressed(p) or board.get(key, {}).get("archived", False),
        }

    def contact(link):
        pid = ref(link)
        if pid not in result:
            raise ValueError("Reference to missing contact.")
        return result[pid]

    for key, n in unique.items():
        for kind in types(n) & TRACKS.keys():
            person = contact(n.get("crm:contact"))
            lane = TRACKS[kind]
            if person[lane] or (n.get("url") and n["url"] != people[person["id"]].get("url")):
                raise ValueError("Duplicate or inconsistent relationship.")
            stage = text(n.get("crm:stage"))
            person["blocked"] |= stage in ("Hold", "DoNotContact") or suppressed(n)
            person[lane] = {
                "id": key, "stage": stage, "category": n.get("crm:partnerType") or n.get("crm:segment", ""),
                "next": n.get("crm:next", ""), "due": n.get("crm:due", ""),
                "note": "", "evidence": n.get("description", ""),
            }
    for key, n in unique.items():
        kinds = types(n)
        if kinds & {"crm:EmailReview", "crm:PhoneReview"}:
            p = contact(n.get("about"))
            source = people[p["id"]]
            if (n.get("crm:crm_id") and n["crm:crm_id"] != source.get("crm:crm_id")
                    or n.get("crm:linkedin") and n["crm:linkedin"] != source.get("url")):
                raise ValueError("Enrichment and contact identities disagree.")
            p["blocked"] |= suppressed(n)
            p["activity"].append("Enrichment reviewed")
        if "crm:GmailMessage" in kinds:
            p = contact(n.get("recipient"))
            if "about" in n and (not p["sales"] or ref(n["about"]) != p["sales"]["id"]):
                raise ValueError("Gmail and outreach identities disagree.")
            status = n.get("crm:mailStatus")
            if status not in ("Sent", "Draft", "Scheduled"):
                raise ValueError("Unknown mail status.")
            p["activity"].append("Gmail · " + status)
        if "crm:LinkedInActivity" in kinds:
            p = contact(n.get("crm:contact"))
            if n.get("crm:messageStatus") == "Sent":
                p["activity"].append("LinkedIn · Sent")
            if n.get("crm:commentStatus") == "Posted":
                p["activity"].append("LinkedIn · Comment")
        for kind in kinds & EVENTS.keys():
            p = contact(n.get("crm:contact"))
            track = p[EVENTS[kind]]
            if not track or ref(n.get("object")) != track["id"]:
                raise ValueError("Update belongs to a different track.")
            stage = text(n.get("crm:stage"))
            p["blocked"] |= stage in ("Hold", "DoNotContact")
            track.update(stage=stage, note=n.get("description", ""),
                         due=n.get("crm:due", ""), next=n.get("crm:next", ""))
    for p in result.values():
        for lane in STAGES:
            if p[lane] and p[lane]["stage"] not in STAGES[lane]:
                raise ValueError("Unknown relationship stage.")
        sent = any(a in ("Gmail · Sent", "LinkedIn · Sent") for a in p["activity"])
        p["review"] = bool(sent and not p["blocked"] and p["sales"]
                           and p["sales"]["stage"] in ("New", "Unreviewed")
                           and (not p["board"] or p["board"]["stage"] == "New"))
        p["introducers"] = [result[k]["name"] for k in p["knows"]
                            if result[k]["degree"] == "1st" and not result[k]["blocked"]]
    return list(result.values())
