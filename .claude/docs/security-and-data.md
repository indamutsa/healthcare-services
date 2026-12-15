# Security and data handling

## Synthetic data

- Use synthetic clinical records in generators, fixtures, requests, stored objects and examples. The Kafka producer assigns synthetic patient IDs such as `PT00042`. Use these anonymized identifiers in examples.
- The gateway's audit trail uses application logs with message and processing IDs, route and outcome. Level 9 returns Langfuse trace IDs when tracing is configured. Keep identifiers synthetic and avoid logging payloads, headers and credentials. These are HIPAA-style practices. This platform has no compliance certification.
- Never commit real records, PHI, patient exports, private keys, live credentials, environment files with values, or unredacted logs and traces. Keep only variable names and safe defaults in `.env.template`.

## Level 9 access

- `db/clinical-db/init/01-bootstrap.sh` grants the configured reader `SELECT` in the `trial` and `rag` schemas, a read-only transaction default and a five-second statement timeout. The ingest writer and the agent's checkpoint owner are separate roles.
- `app/sql_guard.py` parses PostgreSQL SQL, requires a single SELECT, validates allowed tables and functions, and caps returned rows. `app/sql_tool.py` also sets the transaction to read-only. Keep these checks in both the generated and direct MCP SQL paths.
- `clinical-rag-mcp` binds to loopback on host port 8011. It requires the `MCP_AUTH_TOKEN` bearer header on MCP calls and rejects browser `Origin` headers. The `/health` endpoint checks connectivity without a token.
- Inject the shared token through the process environment. Keep the root `.mcp.json` header as an environment variable reference. Use the [runbook](runbooks.md) to start and check the service.
