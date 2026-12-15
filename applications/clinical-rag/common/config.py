from functools import lru_cache
from typing import Optional
from urllib.parse import quote_plus

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Shared configuration for the clinical-rag ingest and agent services."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # PostgreSQL / pgvector
    clinical_db_host: str = Field(default="clinical-db")
    clinical_db_port: int = Field(default=5432, ge=1, le=65535)
    clinical_db_name: str = Field(default="clinical")
    rag_writer_user: str = Field(default="rag_writer")
    rag_writer_password: Optional[str] = Field(default=None)
    rag_reader_user: str = Field(default="rag_reader")
    rag_reader_password: Optional[str] = Field(default=None)

    # MinIO / S3 silver datasets
    minio_endpoint: str = Field(default="http://minio:9000")
    minio_access_key: Optional[str] = Field(default=None)
    minio_secret_key: Optional[str] = Field(default=None)
    minio_bucket: str = Field(default="clinical-mlops")
    minio_processed_prefix: str = Field(default="processed")

    # Protocols & ClinicalTrials.gov
    protocol_dir: str = Field(default="/data/protocols")
    ctgov_api_base: str = Field(default="https://clinicaltrials.gov/api/v2/studies")
    ctgov_cdn_base: str = Field(default="https://cdn.clinicaltrials.gov/large-docs")
    http_timeout_seconds: float = Field(default=30.0, gt=0)
    http_max_retries: int = Field(default=3, ge=0)

    # Embeddings & vector store
    embed_model: str = Field(default="BAAI/bge-small-en-v1.5")
    embed_dim: int = Field(default=384, gt=0)
    vector_table: str = Field(default="clinical_chunks")
    trial_schema: str = Field(default="trial")
    vector_schema: str = Field(default="rag")
    trial_tables: tuple[str, ...] = Field(
        default=(
            "lab_results",
            "medications",
            "patient_vitals_stream",
            "adverse_events_stream",
        )
    )

    # LLM & agent
    anthropic_api_key: Optional[str] = Field(default=None)
    claude_model: str = Field(default="claude-sonnet-5-5")
    sql_row_limit: int = Field(default=200, gt=0)
    retriever_top_k: int = Field(default=6, gt=0)

    litellm_base_url: str = Field(default="http://litellm:4000")
    litellm_master_key: Optional[str] = Field(default=None)
    llm_model_alias: str = Field(default="clinical-primary")
    claude_fallback_model: str = Field(default="claude-haiku-5-5")
    llm_max_budget_usd: float = Field(default=20, gt=0)
    llm_rpm_limit: int = Field(default=60, gt=0)
    agent_state_db_name: str = Field(default="agent_state")
    rag_agent_user: str = Field(default="rag_agent")
    rag_agent_password: Optional[str] = Field(default=None)

    # API authentication: bearer token required on /ask; no default
    rag_api_token: Optional[str] = Field(default=None, repr=False)

    # Data readiness (/ready) and model-visible evidence
    ready_max_age_hours: float = Field(default=168.0, gt=0)
    evidence_columns: tuple[str, ...] = Field(
        default=(
            "patient_id", "timestamp", "date", "processing_date", "processing_hour",
            "trial_site", "trial_arm",
            "test_name", "value", "unit", "reference_range",
            "drug_name", "dosage", "route", "frequency",
            "heart_rate", "blood_pressure_systolic", "blood_pressure_diastolic", "temperature", "spo2",
            "source", "pulse_pressure", "mean_arterial_pressure",
            "is_tachycardia", "is_bradycardia", "is_hypertensive", "is_hypotensive",
            "is_febrile", "is_hypothermic", "is_hypoxic",
            "event_timestamp", "event_type", "severity", "severity_numeric",
        )
    )

    # MCP transport and evaluation
    mcp_server_url: Optional[str] = Field(default=None)
    mcp_auth_token: Optional[str] = Field(default=None, repr=False)
    mcp_bind_host: str = Field(default="0.0.0.0")
    mcp_port: int = Field(default=8000, ge=1, le=65535)
    mcp_timeout_seconds: float = Field(default=180.0, gt=0)
    clinical_rag_api_url: str = Field(default="http://clinical-rag:8000")
    clinical_rag_api_timeout_seconds: float = Field(default=360.0, gt=0)
    eval_enabled: bool = Field(default=True)

    # Langfuse observability
    langfuse_host: str = Field(default="http://langfuse-web:3000")
    langfuse_public_key: Optional[str] = Field(default=None)
    langfuse_secret_key: Optional[str] = Field(default=None)

    def _build_dsn(self, user: str, password: Optional[str], env_name: str) -> str:
        if not password:
            raise ValueError(f"{env_name} must be set to construct database DSN")
        encoded_user = quote_plus(user)
        encoded_password = quote_plus(password)
        return (
            f"postgresql+psycopg://{encoded_user}:{encoded_password}"
            f"@{self.clinical_db_host}:{self.clinical_db_port}/{self.clinical_db_name}"
        )

    def writer_dsn(self) -> str:
        """SQLAlchemy psycopg v3 DSN using writer credentials."""
        return self._build_dsn(
            self.rag_writer_user,
            self.rag_writer_password,
            "RAG_WRITER_PASSWORD",
        )

    def reader_dsn(self) -> str:
        """SQLAlchemy psycopg v3 DSN using read-only credentials."""
        return self._build_dsn(
            self.rag_reader_user,
            self.rag_reader_password,
            "RAG_READER_PASSWORD",
        )

    def agent_state_dsn(self) -> str:
        """libpq connection URI for the dedicated checkpoint database."""
        if not self.rag_agent_password:
            raise ValueError("RAG_AGENT_PASSWORD must be set to construct database DSN")
        from urllib.parse import quote

        user = quote(self.rag_agent_user, safe="")
        password = quote(self.rag_agent_password, safe="")
        database = quote(self.agent_state_db_name, safe="")
        return (
            f"postgresql://{user}:{password}"
            f"@{self.clinical_db_host}:{self.clinical_db_port}/{database}"
        )

    def litellm_api_base(self) -> str:
        """Resolve the gateway's API prefix from the Compose base URL."""
        base_url = self.litellm_base_url.rstrip("/")
        return base_url if base_url.endswith("/v1") else f"{base_url}/v1"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings."""
    return Settings()


def writer_dsn(settings: Optional[Settings] = None) -> str:
    """Return writer PostgreSQL DSN using cached or provided settings."""
    return (settings or get_settings()).writer_dsn()


def reader_dsn(settings: Optional[Settings] = None) -> str:
    """Return read-only PostgreSQL DSN using cached or provided settings."""
    return (settings or get_settings()).reader_dsn()
