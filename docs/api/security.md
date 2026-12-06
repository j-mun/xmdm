# Security and deployment

The HTTP API has no authentication for reads/evaluation and binds to
`127.0.0.1` by default. Do not expose it directly to an untrusted network. For
remote deployments, use TLS and an appropriate network boundary; use bearer
tokens for writes and token administration. Restrict database file permissions
and protect token output at creation. SQLite uses foreign-key enforcement,
WAL, bounded busy timeouts, transactions, and SQLite's online backup API.

Asynchronous fitting/job management, user accounts, token rotation policies,
Lumerical export, and multi-record comparison are not part of this release.
