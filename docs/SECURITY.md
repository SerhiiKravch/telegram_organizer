# Security and privacy

## Trust boundaries

- Pilot accepts only the configured Telegram numeric user ID in its private chat. Reject groups, missing principals and unapproved accounts before creating records. A username, callback payload or chat ID alone is insufficient authority.
- Resolve internal owner from the authenticated update. Scope every query, cache entry, draft, callback and job. Check composite ownership in PostgreSQL. Deny foreign IDs without revealing existence. Use expiring opaque callback references and replay-safe writes.
- Keep bot token, database credentials and backup keys in deployment secrets or a restricted local environment file outside version control. Use distinct test and production bots, least-privilege app and migration roles, private networking and encrypted off-host backups. Rotate exposed credentials, restart consumers and audit logs.
- Avoid raw update logging. Redact token-bearing URLs, SQL parameters, messages, titles, usernames and payloads from logs, traces and error reporting. Use internal correlation IDs. Escape Telegram formatting, bound input lengths and throttle commands per owner.
- Long polling has no inbound app endpoint. Before switching, configure HTTPS and verify the [Telegram webhook secret header](https://core.telegram.org/bots/api#setwebhook) before parsing application data. Reject oversized requests and repeats. Disable polling during cutover.
- Future Mini App clients must verify [Telegram init data](https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app) on the server and reject stale launch credentials. AI receives only approved minimal fields. Treat its output as untrusted.

## Pilot release checks

Test two owners even in a single-owner deployment. Attempt a foreign task read, move, callback, export and job delivery in isolated fixtures. Verify no data or side effects leak. Inspect sanitized failure logs. Exercise backup restore with delivery disabled. Before onboarding other users define export, deletion, history retention, backup expiry and incident communication. Recheck access after every deployment.
