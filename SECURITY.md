# Local demo boundaries

- Run on a trusted machine. The server binds to loopback by default. The Compose app listens inside its container and publishes only port 8080 on IPv4 loopback. Keep the database on the private Compose network.
- Any local process that can reach the app can read and reset the shared session. The browser origin check is a safeguard against cross-site requests. It does not authenticate users. Do not put the app behind a public tunnel.
- Use a dedicated synthetic database. GraphCRM replaces records in its own scope. The optional local database connection uses HTTP and basic authentication. Never use production credentials.
- No live message leaves the demo. The follow-up rules illustrate state transitions. A real integration would need its own lawful data source, consent records, retention and deletion policies, access controls and delivery safeguards.
- Keep private records, identifiers, request captures, licensed exports, vendor code and secrets outside the repository. Generate fixtures from scratch. Review screenshots and Git history before sharing.
- For a defect report, use synthetic reproduction steps and remove any actual credentials or visitor information. Report sensitive issues privately to the repository owner.

## Maintainer checklist

1. Review the tracked tree and full history, including test fixtures, screenshots and author metadata. If a credential ever entered history, revoke it and clean the history before publication.
2. Run the offline tests and the opt-in Neo4j test on a dedicated local instance. Confirm that the browser simulation emits no third-party requests.
3. Preserve the [Apache 2.0 license](LICENSE) and [attribution](NOTICE) when redistributing GraphCRM. Check the separate terms for any added provider, dataset or dependency.

## Experimental relationship mode

Use fictional data. A local JSONL workspace exposes selected profile, activity
and free-text fields to every process that can reach its port. Keep input
directories outside version control. Do not share browser archives or local
exports in issues. No remote JSON-LD context is resolved. The server never
accepts uploads or file paths from a client. Use only trusted local files
and a single writer. Keep `--write-events` off during review. The optional
Neo4j projection contains identifiers and relationships and should be
treated as sensitive even though it omits names and notes.
