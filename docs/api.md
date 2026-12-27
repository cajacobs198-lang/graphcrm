# Local action API

Start `python3 -m graphcrm` on the default port. Open a second shell in the project root. This example records one fictional pricing visit using the current revision.

```sh
python3 - <<'PY'
import json
from urllib.request import urlopen

base = "http://127.0.0.1:8080/api"
state = json.load(urlopen(base + "/state"))
payload = {
    "revision": state["revision"],
    "action": {"type": "visit", "account_id": "northstar", "event_id": "walkthrough-1"},
}
from urllib.request import Request
request = Request(base + "/action", data=json.dumps(payload).encode(),
                  headers={"Content-Type": "application/json"})
updated = json.load(urlopen(request))
print(updated["revision"], updated["accounts"][0]["score"])
PY
```

`GET /api/state` returns the current snapshot. `POST /api/action` accepts exactly `revision` and `action`. It returns the new snapshot, including the next revision. Always use the latest revision.

| Action type | Other action fields | Result |
| --- | --- | --- |
| `visit` | `account_id`, optional `event_id` | Appends an anonymous pricing visit. Replaying an existing anonymous pricing ID on that account leaves the score unchanged. |
| `queue` | `person_id` | Queues only a verified contact with a demo request and granted email permission. |
| `withdraw` | `person_id` | Immediately blocks the contact and cancels any queued follow-up. |
| `simulate` | `person_id` | Rechecks the queued contact and updates its simulation status. There is no transport. |
| `reset` | None | Restores the original seed size for every tab. |

Use opaque synthetic IDs only. A visit ID must begin with an ASCII letter or digit and contain at most 64 ASCII letters, digits, hyphens or underscores. The demo allows up to 100 events per account.

The server rejects invalid actions with HTTP 400, foreign origins with 403, stale revisions with 409, oversized requests with 413 and non-JSON bodies with 415. A failed graph projection returns 503 and leaves the previous in-memory state visible. If the database committed a write but its response was lost, the projection may differ until the next successful sync.

## Extending the demo

Implement `IdentityProvider.suggest(account_id)` in Python and pass your provider to `model.snapshot(provider)` in a test. Return a fictional `Candidate` or `None`. The provider supplies a name, title, source and confidence only. The model assigns the inferred status. Permission and actor links remain separate. See [the provider test](../tests/test_model.py).

## Relationship mode

With `--relationships` or `--jsonl DIR`, the same two endpoints expose the
[relationship state and stage action](relationships.md#stage-updates).
The account demo actions above belong only to the default mode.
