# Clinical RAG service

The service answers clinical trial questions from PostgreSQL trial tables, indexed protocol sections, and patient visit records. It returns the route, any executed SQL, document sources, a conversation thread ID, and a trace ID when tracing is enabled.

```text
POST /ask -> route
  sql  -> generate and validate SQL -> query trial tables -> answer
  docs -> retrieve from pgvector -> answer
  both -> query trial tables -> retrieve from pgvector -> answer
```

PydanticAI routes questions and generates SQL. The service validates each query before the read-only connection executes it. All chat model calls use the configured LiteLLM alias. LangGraph stores thread checkpoints in the `agent_state` database and supplies the last eight completed turns as context.

## Authentication and conversation threads

`POST /ask` requires `Authorization: Bearer <RAG_API_TOKEN>`. The token comes from the environment and has no default; the API refuses to start without it. `GET /health`, `GET /ready`, and `GET /metrics` do not require a token.

Checkpoint keys are scoped to the caller. The API derives a principal from the validated token and the optional `X-User` header (1-128 characters from `A-Z a-z 0-9 . _ @ : -`), and stores each conversation under `<principal>:<thread_id>`. A different token, or a different `X-User` value under the same token, cannot read or continue a thread it did not create, even if it guesses the thread ID. The `thread_id` in a response is the caller's own ID, so follow-up requests keep using it unchanged. Applications that share one token and serve several end users should send one `X-User` value per end user. The MCP `ask_clinical_agent` tool calls `/ask` with `RAG_API_TOKEN` and `X-User: mcp`.

## Configuration

| Environment variables | Purpose |
| --- | --- |
| `RAG_API_TOKEN` | Bearer token required by `/ask`. Required, no default. |
| `CLINICAL_DB_HOST`, `CLINICAL_DB_PORT`, `CLINICAL_DB_NAME` | Trial data and vector database |
| `RAG_READER_USER`, `RAG_READER_PASSWORD`, `TRIAL_SCHEMA` | Read-only access to the configured trial tables |
| `VECTOR_SCHEMA`, `VECTOR_TABLE`, `EMBED_MODEL`, `EMBED_DIM` | Vector index and embedding configuration shared with ingestion |
| `AGENT_STATE_DB_NAME`, `RAG_AGENT_USER`, `RAG_AGENT_PASSWORD` | Dedicated checkpoint database and owner |
| `LITELLM_BASE_URL`, `LITELLM_MASTER_KEY`, `LLM_MODEL_ALIAS` | LiteLLM gateway URL, key, and model alias |
| `SQL_ROW_LIMIT`, `RETRIEVER_TOP_K` | SQL result and document retrieval limits |
| `EVIDENCE_COLUMNS` | JSON array of column names the model may see. Defaults to the list in `common/config.py`. |
| `READY_MAX_AGE_HOURS` | Maximum age of the published ingest revision before `/ready` reports not ready. Defaults to 168. |
| `LANGFUSE_HOST`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | Optional request, model, and retrieval tracing |
| `MCP_SERVER_URL`, `MCP_AUTH_TOKEN` | Agent's MCP endpoint and shared bearer token |
| `CLINICAL_RAG_API_URL` | API base URL used by the MCP `ask_clinical_agent` tool |
| `EVAL_ENABLED` | Publish evaluation scores to Langfuse when tracing is configured. Defaults to `true`. |

## Run

Configure the Level 9 environment, then run these commands from the repository root. Start the upstream pipeline first if you need to populate the MinIO silver datasets for SQL questions.

```bash
./pipeline-manager.sh --start --level 9
./pipeline-manager.sh --level 9 --rag-ingest
```

```bash
curl --fail-with-body http://localhost:8010/ask \
  -H "Authorization: Bearer ${RAG_API_TOKEN}" \
  -H 'Content-Type: application/json' \
  -d '{"question":"What was the primary efficacy endpoint in protocol NCT04368728?"}'
```

The API and MCP image runs as the unprivileged user `app` (uid 10001) and keeps the Hugging Face cache in `/home/app/.cache/huggingface`.

## Health and readiness

| Endpoint | Meaning |
| --- | --- |
| `GET /health` | Liveness. Confirms connectivity to both PostgreSQL databases. |
| `GET /ready` | Data readiness. Returns 503 with a list of problems unless the latest ingest revision is newer than `READY_MAX_AGE_HOURS` and every published table, including the vector index, exists with the row count the revision recorded and at least one row. |
| `GET /metrics` | Prometheus request counts, latency, and completed route counts. |

Langfuse is available at `http://localhost:3100` when configured.

## Ingestion

`python -m ingest.run` runs four required steps: prepare the live tables, load the silver datasets into `<table>__staging` tables, download the configured protocol PDFs, and embed protocol sections and patient visit records into a staging vector table. Visit records are built from the staged tables.

When every step has succeeded, the run verifies that each staging table exists and has rows, then replaces the live contents of all tables in one transaction and records the published row counts in `<VECTOR_SCHEMA>.ingest_revision`. If any step fails, or a table is missing or empty, the run drops its staging tables, leaves the previous revision live, and exits non-zero. The index also refuses to build when either the protocol sections or the visit records are empty, so a half-populated index is never published.

## Data boundary

Sent to the model provider on every question that reaches the answer step:

- the question and up to eight previous question and answer pairs from the thread;
- the SQL result rows, restricted to the approved columns described below;
- retrieved passages: protocol sections and generated patient visit records;
- for SQL generation, the trial table schema, column descriptions, and any earlier database error.

Destination: LiteLLM (`config/litellm/config.yaml`) forwards requests to the Anthropic API using `ANTHROPIC_API_KEY`. The service does not set a retention period. Retention is governed by the provider account's terms and settings, and by LiteLLM and Langfuse storage in this stack. Confirm both before using any data other than synthetic data. This stack is intended for synthetic or de-identified data only.

Controls in this service:

- **Approved columns.** `EVIDENCE_COLUMNS` lists the columns the model may use. Any column of a trial table that is not listed is restricted, so a column added later is restricted until it is approved. The SQL guard rejects a query that names a restricted column or selects `*`, and the table listing tools hide restricted columns. Defaults exclude `administered_by`, `reported_by`, `performing_lab`, `lab_id`, the free-text adverse event `description`, and operational timestamps. Visit records omit the adverse event description unless `description` is approved.
- **Tracing.** Langfuse masks inputs and outputs, and instrumentation does not include message content.
- **Evaluation.** The optional groundedness judge receives the same evidence as the answer step and returns a fixed set of explanations, not free text. Retrieval similarity is the only other score.

Patient identifiers remain in approved columns and in visit records. They are pseudonymous synthetic IDs here; remove `patient_id` from `EVIDENCE_COLUMNS` and the visit records if the data is not.

## MCP

The Level 9 MCP service exposes Streamable HTTP at `http://localhost:8011/mcp`. Requests require `Authorization: Bearer <MCP_AUTH_TOKEN>`. The service accepts native MCP clients and rejects requests carrying a browser `Origin` header. The unauthenticated `GET /health` checks the clinical database. The MCP service also needs `RAG_API_TOKEN` to call `/ask`.

Register the endpoint in any MCP client that supports Streamable HTTP, with the header `Authorization: Bearer <MCP_AUTH_TOKEN>`. A quick check from a shell:

```bash
curl -i http://localhost:8011/health
```

| Tool | Purpose |
| --- | --- |
| `list_trial_tables()` | List available trial tables, approved column types, and comments. |
| `run_trial_sql(sql)` | Execute a validated, bounded read-only `SELECT` using the reader role. |
| `generate_and_run_sql(question, history?)` | Generate and execute guarded SQL for a question. History accepts earlier question and answer pairs. |
| `search_documents(query, source_type?, k?)` | Return matching chunks with metadata and similarity scores. `source_type` accepts `protocol` or `record`. `RETRIEVER_TOP_K` caps `k`. |
| `ask_clinical_agent(question, thread_id?)` | Call the full `/ask` API from an external client. |

The agent loads its SQL and document tools from `MCP_SERVER_URL` at startup. When the URL is unset, it uses the same tool functions in process. Compose sets the URL to the internal MCP endpoint.

## Evaluation

Tracing scores, when `EVAL_ENABLED=true` and Langfuse is configured, are `retrieval_top_score` (highest finite similarity for `docs` and `both`) and `groundedness` (a judge's 0 to 1 score with one of five fixed explanations). Neither shows that an answer is correct, and SQL execution success is no longer reported as a quality score.

Correctness is measured on a synthetic golden set in [`evals/golden.yaml`](evals/golden.yaml). It defines a small fixture of invented tables and visit records and cases with:

- a reference query and the expected rows, for SQL questions, including a question with no matching rows;
- the expected citation IDs, for document questions;
- questions that need an unapproved column and must be refused, with a marker value that must not appear in the response.

[`evals/scorer.py`](evals/scorer.py) runs the SQL the service returned against the fixture and compares the rows, compares the cited IDs exactly, and checks the refusal and leak conditions. Its unit tests (`tests/unit/rag/test_golden_scorer.py`) load the fixture into an in-memory database and confirm that each reference query produces its expected rows, so the golden set is internally consistent without a model.

To score a running service, load the fixture tables into a scratch database that the service reads, then run from this directory:

```bash
python -m evals.run_golden --print-fixture-sql > fixture.sql
RAG_API_TOKEN=<token> EVAL_DATABASE_URL=<read-only libpq url> python -m evals.run_golden --skip-docs
```

Document cases need the fixture visit records in the vector index. The repository has no loader for them, so use `--skip-docs` until one exists. Answers come from the configured provider, so run this only against a scratch stack that holds fixture data.

## Tests

`tests/unit/rag` covers the SQL guard (rejected statements, multiple statements, writes, functions, restricted columns), principal and thread scoping, readiness evaluation, the staged-swap logic against a fake connection, and the golden scorer. The tests need `pytest`, `pyyaml`, and `sqlglot`, and do not need the database, the model provider, or the other service dependencies.
