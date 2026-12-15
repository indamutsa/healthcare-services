#!/bin/bash
set -euo pipefail

: "${LITELLM_DB_PASSWORD:?Set LITELLM_DB_PASSWORD}"
: "${AGENT_STATE_DB_NAME:?Set AGENT_STATE_DB_NAME}"
: "${RAG_AGENT_USER:?Set RAG_AGENT_USER}"
: "${RAG_AGENT_PASSWORD:?Set RAG_AGENT_PASSWORD}"

provision_gateway_databases() {
    psql --no-psqlrc --set ON_ERROR_STOP=1 --username "${POSTGRES_USER:-postgres}" --dbname "$POSTGRES_DB" <<'SQL'
\getenv litellm_password LITELLM_DB_PASSWORD
\getenv agent_db AGENT_STATE_DB_NAME
\getenv agent_user RAG_AGENT_USER
\getenv agent_password RAG_AGENT_PASSWORD

SELECT pg_advisory_lock(hashtextextended('clinical-rag gateway database bootstrap', 0));

SELECT format('CREATE ROLE litellm LOGIN PASSWORD %L', :'litellm_password')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'litellm')
\gexec
SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'agent_user', :'agent_password')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = :'agent_user')
\gexec

SELECT 'CREATE DATABASE litellm OWNER litellm'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'litellm')
\gexec
SELECT format('CREATE DATABASE %I OWNER %I', :'agent_db', :'agent_user')
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = :'agent_db')
\gexec

REVOKE ALL ON DATABASE litellm, :"agent_db" FROM PUBLIC;
SQL
}

if [[ ${1:-} == --provision-gateway ]]; then
    provision_gateway_databases
    exit 0
fi

: "${RAG_WRITER_USER:?Set RAG_WRITER_USER}"
: "${RAG_WRITER_PASSWORD:?Set RAG_WRITER_PASSWORD}"
: "${RAG_READER_USER:?Set RAG_READER_USER}"
: "${RAG_READER_PASSWORD:?Set RAG_READER_PASSWORD}"
: "${LANGFUSE_DB_PASSWORD:?Set LANGFUSE_DB_PASSWORD}"

psql --no-psqlrc --set ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv clinical_db POSTGRES_DB
\getenv writer RAG_WRITER_USER
\getenv writer_password RAG_WRITER_PASSWORD
\getenv reader RAG_READER_USER
\getenv reader_password RAG_READER_PASSWORD
\getenv langfuse_password LANGFUSE_DB_PASSWORD

BEGIN;
CREATE ROLE :"writer" LOGIN PASSWORD :'writer_password';
CREATE ROLE :"reader" LOGIN PASSWORD :'reader_password';
CREATE ROLE langfuse LOGIN PASSWORD :'langfuse_password';

REVOKE ALL ON DATABASE :"clinical_db" FROM PUBLIC;
REVOKE CONNECT ON DATABASE postgres, template1 FROM PUBLIC;
GRANT CONNECT ON DATABASE :"clinical_db" TO :"writer", :"reader";
REVOKE ALL ON SCHEMA public FROM PUBLIC;

CREATE SCHEMA trial AUTHORIZATION :"writer";
CREATE SCHEMA rag AUTHORIZATION :"writer";
CREATE EXTENSION vector WITH SCHEMA rag;

GRANT USAGE ON SCHEMA trial, rag TO :"reader";
GRANT SELECT ON ALL TABLES IN SCHEMA trial, rag TO :"reader";
ALTER DEFAULT PRIVILEGES FOR ROLE :"writer" IN SCHEMA trial, rag
    GRANT SELECT ON TABLES TO :"reader";

ALTER ROLE :"writer" IN DATABASE :"clinical_db" SET search_path = rag;
ALTER ROLE :"reader" IN DATABASE :"clinical_db" SET search_path = rag;
ALTER ROLE :"reader" SET statement_timeout = '5s';
ALTER ROLE :"reader" SET default_transaction_read_only = on;
COMMIT;

CREATE DATABASE langfuse OWNER langfuse;
REVOKE ALL ON DATABASE langfuse FROM PUBLIC;
SQL

provision_gateway_databases
