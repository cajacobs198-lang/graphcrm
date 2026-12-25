# GraphCRM local audit

**25 December 2026 · Reviewed application revision `977e1f0`**

**Disposition** — Suitable for a local demonstration with synthetic data. The code has no authentication or tenant isolation. Keep the running service on loopback. The source is available under [Apache 2.0](LICENSE).

## Verification

| Area | Result | Evidence |
| --- | --- | --- |
| Git and publication boundary | Pass | Reviewed tracked source, screenshot, author metadata and local history. The initial review preceded remote setup. All demo records are synthetic. Gitleaks 8.24.3 reported no secrets. |
| Python | Pass | Python 3.14.4 ran 30 offline tests plus one live Neo4j test. All 31 passed. Production imports use the Python standard library and local modules. |
| Neo4j Community 5.26.34 | Pass | Verified schema creation, repeat import, account ranking, anonymous visits, opt-out, reset and all three example Cypher queries against a disposable local database on Java 21. |
| Larger graph | Pass | Projected 500 accounts, 1,988 people and 2,476 events. Database and Python account order matched. Replacing the projection with the small demo restored 33 events. |
| Browser | Pass | Playwright and headless Chrome checked 1440, 1180, 390 and 320 pixel widths in both modes. Inspected the synthetic graph, searched, filtered, queued, withdrew, simulated delivery, added a visit and reset. The browser test observed only local app requests. |
| Container configuration | Partial | Docker Compose 2.40.3 validated the file, required a password and exposed only the app on loopback. Both image digests were checked against Docker Hub. No Docker engine was available to build or run the containers. |

The original local review preceded publication. The three local commits were reattributed using a GitHub noreply address with identical file trees. Check [GitHub Actions](https://github.com/cajacobs198-lang/graphcrm/actions/workflows/ci.yml) for subsequent container runs.

## Findings addressed

| Priority | Finding | Resolution and verification |
| --- | --- | --- |
| Medium | The interface could silently ignore a second action during a slow save, including withdrawal. | Show saving status and disable all mutation controls until completion. A delayed-response browser test checks controls even after changing the selected node. |
| Medium | The initial HTTP implementation accepted repeated origin or content type headers and incomplete bodies. | Reject ambiguous or incomplete requests. Regression cases pass in `tests/test_server.py`. |
| Low | Broad container copy rules could bring unintended files into an image. | Restricted build inputs and copy paths. Pinned both base images by digest. Runtime verification is still outstanding. |
| Low | Small screens hid the simulation label. | Added a mobile label. Clarified the repeat-queue step in the walkthrough. |

## Limits and next checks

- The only provider is fictional. No commercial data, live identification, AI service or message transport was enabled. No production privacy or regulatory conclusion follows from these tests.
- Anyone with local access to the service can read and reset it. State is shared and intentionally ephemeral. Use a dedicated Neo4j database and one writer. A lost response after database commit can require a fresh sync.
- Secret scanning is a detection aid. Review future fixtures, screenshots, Git history, licensing and any external provider agreements before public release.
- On a Docker host, follow the [Compose instructions](README.md#use-neo4j), confirm the Neo4j indicator and run `node tests/browser.cjs` against the containerized app before distributing an image.

## Reproduce

From the repository root, run the following with a disposable Neo4j instance configured as in the [graph guide](graph/README.md). Stop the app before the database test. Run the optional browser checks in a separate shell while each app mode is running.

```sh
git fsck --full --strict
git log --all --format='%h %an <%ae> %s'
git remote -v
gitleaks git --redact --log-opts="--all" .
gitleaks dir --redact .
python3 -m unittest discover -v
GRAPHCRM_TEST_NEO4J=1 python3 -m unittest discover -v
node --check graphcrm/static/app.js
node tests/browser.cjs
docker compose config --quiet
```
