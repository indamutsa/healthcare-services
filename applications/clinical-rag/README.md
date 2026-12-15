# Clinical RAG service

The service answers clinical trial questions from PostgreSQL trial tables, indexed protocol sections, and patient visit records. It returns the route, any executed SQL, document sources, a conversation thread ID, and a trace ID when tracing is enabled.

```text
POST /ask -> route
  sql  -> generate and validate SQL -> query trial tables -> answer
  docs -> retrieve from pgvector -> answer
  both -> query trial tables -> retrieve from pgvector -> answer
```

PydanticAI routes questions and generates SQL. The service validates each query before the read-only connection executes it. All chat model calls use the configured LiteLLM alias. LangGraph stores thread checkpoints in the `agent_state` database and supplies the last eight completed turns as context. Use the same `thread_id` in a follow-up request and keep it within the calling application's session.

## Configuration

| Environment variables | Purpose |
| --- | --- |
| `CLINICAL_DB_HOST`, `CLINICAL_DB_PORT`, `CLINICAL_DB_NAME` | Trial data and vector database |
| `RAG_READER_USER`, `RAG_READER_PASSWORD`, `TRIAL_SCHEMA` | Read-only access to the configured trial tables |
| `VECTOR_SCHEMA`, `VECTOR_TABLE`, `EMBED_MODEL`, `EMBED_DIM` | Vector index and embedding configuration shared with ingestion |
| `AGENT_STATE_DB_NAME`, `RAG_AGENT_USER`, `RAG_AGENT_PASSWORD` | Dedicated checkpoint database and owner |
| `LITELLM_BASE_URL`, `LITELLM_MASTER_KEY`, `LLM_MODEL_ALIAS` | LiteLLM gateway URL, key, and model alias |
| `SQL_ROW_LIMIT`, `RETRIEVER_TOP_K` | SQL result and document retrieval limits |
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
  -H 'Content-Type: application/json' \
  -d '{"question":"What was the primary efficacy endpoint in protocol NCT04368728?"}'
```

`GET /health` checks connectivity to both PostgreSQL databases. `GET /metrics` exposes Prometheus request counts, latency, and completed route counts. Langfuse is available at `http://localhost:3100` when configured.

## MCP

The Level 9 MCP service exposes Streamable HTTP at `http://localhost:8011/mcp`. Requests require `Authorization: Bearer <MCP_AUTH_TOKEN>`. The service accepts native MCP clients and rejects requests carrying a browser `Origin` header. The unauthenticated `GET /health` checks the clinical database.

```bash
claude mcp add --transport http clinical-rag http://localhost:8011/mcp \
  --header 'Authorization: Bearer <MCP_AUTH_TOKEN>'
```

| Tool | Purpose |
| --- | --- |
| `list_trial_tables()` | List available trial tables, column types, and comments. |
| `run_trial_sql(sql)` | Execute a validated, bounded read-only `SELECT` using the reader role. |
| `generate_and_run_sql(question, history?)` | Generate and execute guarded SQL for a question. History accepts earlier question and answer pairs. |
| `search_documents(query, source_type?, k?)` | Return matching chunks with metadata and similarity scores. `source_type` accepts `protocol` or `record`. `RETRIEVER_TOP_K` caps `k`. |
| `ask_clinical_agent(question, thread_id?)` | Call the full `/ask` API from an external client. |

The agent loads its SQL and document tools from `MCP_SERVER_URL` at startup. When the URL is unset, it uses the same tool functions in process. Compose sets the URL to the internal MCP endpoint.

## Evaluation scores

When `EVAL_ENABLED=true` and Langfuse tracing is configured, `/ask` schedules evaluation after sending the response. Scores appear on the Langfuse trace identified by `trace_id`.

| Score | Meaning |
| --- | --- |
| `sql_executed` | `1` for successful SQL execution, including a result with zero rows, or `0` for failure. Applies to `sql` and `both`. |
| `retrieval_top_score` | Highest finite retrieval similarity. Applies to `docs` and `both` when a scored chunk is returned. |
| `groundedness` | A LiteLLM judge scores evidence support from 0 to 1 and adds a brief comment. |
