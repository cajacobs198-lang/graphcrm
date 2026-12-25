# Contributing to GraphCRM

## Run the demo

From the repository root, use Python 3.11 or newer. The default demo and
offline tests use only the standard library.

```sh
python3 -m unittest discover -v
python3 -m graphcrm
```

Open [the local explorer](http://127.0.0.1:8080). All tabs share the same
workspace. **Reset demo** restores the original fixtures.

Build repeatable fixtures from scratch in [the model](graphcrm/model.py) or
in tests. Use fictional names and opaque IDs. Keep credentials, customer
records, tracking logs and vendor exports out of commits, screenshots and
issue reports. Report security concerns privately as described in
[SECURITY.md](SECURITY.md).

## Optional checks

- **Browser** — With Node.js, Playwright and Chromium installed, run
  `node tests/browser.cjs` in a second terminal against the default
  eight-account demo. This resets the shared workspace.
- **Neo4j** — Stop the app and other writers. Configure a disposable local
  Neo4j 5.26 instance using the [connection instructions](README.md#use-neo4j).
  Run `GRAPHCRM_TEST_NEO4J=1 python3 -m unittest discover -v`. The test
  replaces the demo graph.

## Open a pull request

Describe the behavior change, how to reproduce it with synthetic data and
which checks you ran. For a bug fix, a regression test helps reviewers
verify the behavior.

For graph changes, explain how the affected nodes, relationships or scores
change. Update the [ontology](graph/ontology.json), Python model, Cypher
queries, [graph guide](graph/README.md) and tests where relevant. Preserve
the demo namespace. Anonymous visits have no `PERFORMED` edge. An inferred
link or a high account score cannot grant email permission.

Contributions submitted for inclusion in GraphCRM are covered by the
[Apache License 2.0](LICENSE) unless explicitly stated otherwise.
