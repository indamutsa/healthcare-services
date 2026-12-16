from collections import defaultdict
import logging
from pathlib import Path
from typing import Any, Optional

from docling.document_converter import DocumentConverter
from llama_index.core import Document, Settings as LlamaSettings, StorageContext, VectorStoreIndex
from llama_index.core.node_parser import MarkdownNodeParser, SentenceSplitter
from llama_index.core.schema import BaseNode, TextNode
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.vector_stores.postgres import PGVectorStore
import psycopg
from psycopg import sql

from common.config import Settings, get_settings
from ingest.staging import STAGING_SUFFIX

logger = logging.getLogger(__name__)

# BAAI/bge-small-en-v1.5 has a 512-token context window; split oversized markdown sections
# while keeping header_path section metadata intact.
_MAX_SECTION_CHARS = 1800
_SUBCHUNK_TOKENS = 400
_SUBCHUNK_OVERLAP = 50


def _psycopg_dsn(sqlalchemy_dsn: str) -> str:
    return sqlalchemy_dsn.replace("postgresql+psycopg://", "postgresql://", 1)


def _format_section_path(header_path: Optional[str]) -> str:
    if not header_path:
        return "Document"
    parts = [part.strip() for part in str(header_path).split("/") if part.strip()]
    return " / ".join(parts) if parts else "Document"


def _build_protocol_nodes(protocol_dir: Path) -> list[BaseNode]:
    if not protocol_dir.exists():
        logger.warning("Protocol directory does not exist: %s", protocol_dir)
        return []

    pdf_files = sorted(protocol_dir.glob("*.pdf"))
    if not pdf_files:
        logger.warning("No protocol PDFs found in %s", protocol_dir)
        return []

    converter = DocumentConverter()
    md_parser = MarkdownNodeParser()
    splitter = SentenceSplitter(chunk_size=_SUBCHUNK_TOKENS, chunk_overlap=_SUBCHUNK_OVERLAP)
    nodes: list[BaseNode] = []

    for pdf_path in pdf_files:
        nct_id = pdf_path.stem.upper()
        try:
            conv_result = converter.convert(str(pdf_path))
            markdown_text = conv_result.document.export_to_markdown()
        except Exception as exc:
            logger.warning("Docling failed to convert %s: %s", pdf_path, exc)
            continue

        if not markdown_text or not markdown_text.strip():
            logger.warning("Empty markdown extracted from %s; skipping", pdf_path)
            continue

        doc = Document(
            text=markdown_text,
            metadata={
                "source_type": "protocol",
                "nct_id": nct_id,
                "file": pdf_path.name,
            },
        )
        raw_nodes = md_parser.get_nodes_from_documents([doc])
        file_node_count = 0

        for idx, raw_node in enumerate(raw_nodes):
            content = raw_node.get_content().strip()
            if not content:
                continue

            section = _format_section_path(raw_node.metadata.get("header_path"))
            base_meta = {
                "source_type": "protocol",
                "nct_id": nct_id,
                "section": section,
                "file": pdf_path.name,
            }

            if len(content) > _MAX_SECTION_CHARS:
                sub_chunks = splitter.split_text(content)
                for sub_idx, chunk_text in enumerate(sub_chunks):
                    chunk_text = chunk_text.strip()
                    if not chunk_text:
                        continue
                    nodes.append(
                        TextNode(
                            id_=f"protocol:{nct_id}:{idx}:{sub_idx}",
                            text=chunk_text,
                            metadata=dict(base_meta),
                        )
                    )
                    file_node_count += 1
            else:
                nodes.append(
                    TextNode(
                        id_=f"protocol:{nct_id}:{idx}",
                        text=content,
                        metadata=base_meta,
                    )
                )
                file_node_count += 1

        logger.info("Parsed %d chunk(s) from protocol %s (%s)", file_node_count, nct_id, pdf_path.name)

    return nodes


def _table_exists(cur: psycopg.Cursor, schema: str, table: str) -> bool:
    cur.execute("SELECT to_regclass(%s)", (f"{schema}.{table}",))
    row = cur.fetchone()
    return row is not None and row[0] is not None


def _build_patient_visit_nodes(settings: Settings, table_suffix: str = "") -> list[BaseNode]:
    include_description = "description" in {name.lower() for name in settings.evidence_columns}
    visits: dict[tuple[str, str], dict[str, Any]] = defaultdict(
        lambda: {
            "sites": set(),
            "arms": set(),
            "labs": [],
            "meds": [],
            "vitals": None,
            "adverse_events": [],
        }
    )

    schema = settings.trial_schema
    with psycopg.connect(_psycopg_dsn(settings.writer_dsn())) as conn:
        with conn.cursor() as cur:
            if _table_exists(cur, schema, "lab_results" + table_suffix):
                cur.execute(
                    sql.SQL(
                        """
                        SELECT patient_id, date, test_name, value, unit, reference_range, trial_site
                        FROM {}.{}
                        WHERE patient_id IS NOT NULL AND date IS NOT NULL
                        ORDER BY patient_id, date, timestamp
                        """
                    ).format(sql.Identifier(schema), sql.Identifier("lab_results" + table_suffix))
                )
                for patient_id, visit_date, test_name, value, unit, ref_range, trial_site in cur.fetchall():
                    key = (str(patient_id), visit_date.isoformat())
                    visit = visits[key]
                    if trial_site:
                        visit["sites"].add(str(trial_site))
                    entry = f"{test_name} {value}"
                    if unit:
                        entry += f" {unit}"
                    if ref_range:
                        entry += f" (ref {ref_range})"
                    visit["labs"].append(entry)

            if _table_exists(cur, schema, "medications" + table_suffix):
                cur.execute(
                    sql.SQL(
                        """
                        SELECT patient_id, date, drug_name, dosage, unit, route, frequency, trial_site, trial_arm
                        FROM {}.{}
                        WHERE patient_id IS NOT NULL AND date IS NOT NULL
                        ORDER BY patient_id, date, timestamp
                        """
                    ).format(sql.Identifier(schema), sql.Identifier("medications" + table_suffix))
                )
                for (
                    patient_id,
                    visit_date,
                    drug_name,
                    dosage,
                    unit,
                    route,
                    frequency,
                    trial_site,
                    trial_arm,
                ) in cur.fetchall():
                    key = (str(patient_id), visit_date.isoformat())
                    visit = visits[key]
                    if trial_site:
                        visit["sites"].add(str(trial_site))
                    if trial_arm:
                        visit["arms"].add(str(trial_arm))
                    parts = [str(drug_name)]
                    if dosage is not None:
                        dosage_str = f"{dosage:g}" if isinstance(dosage, float) else str(dosage)
                        parts.append(f"{dosage_str} {unit}".strip() if unit else dosage_str)
                    if route:
                        parts.append(str(route))
                    if frequency:
                        parts.append(str(frequency))
                    visit["meds"].append(" ".join(parts))

            if _table_exists(cur, schema, "patient_vitals_stream" + table_suffix):
                cur.execute(
                    sql.SQL(
                        """
                        SELECT
                            patient_id,
                            date,
                            COUNT(*) AS readings,
                            ROUND(AVG(heart_rate)::numeric, 1),
                            ROUND(AVG(blood_pressure_systolic)::numeric, 1),
                            ROUND(AVG(blood_pressure_diastolic)::numeric, 1),
                            ROUND(AVG(temperature)::numeric, 1),
                            MIN(spo2),
                            MAX(trial_site),
                            MAX(trial_arm)
                        FROM {}.{}
                        WHERE patient_id IS NOT NULL AND date IS NOT NULL
                        GROUP BY patient_id, date
                        """
                    ).format(sql.Identifier(schema), sql.Identifier("patient_vitals_stream" + table_suffix))
                )
                for (
                    patient_id,
                    visit_date,
                    readings,
                    avg_hr,
                    avg_sys,
                    avg_dia,
                    avg_temp,
                    min_spo2,
                    trial_site,
                    trial_arm,
                ) in cur.fetchall():
                    key = (str(patient_id), visit_date.isoformat())
                    visit = visits[key]
                    if trial_site:
                        visit["sites"].add(str(trial_site))
                    if trial_arm:
                        visit["arms"].add(str(trial_arm))
                    visit["vitals"] = (
                        f"Vitals ({readings} readings): avg HR {avg_hr} bpm, "
                        f"avg BP {avg_sys}/{avg_dia} mmHg, avg temp {avg_temp} C, min SpO2 {min_spo2}%."
                    )

            if _table_exists(cur, schema, "adverse_events_stream" + table_suffix):
                cur.execute(
                    sql.SQL(
                        """
                        SELECT patient_id, date, event_type, severity, description, trial_site, trial_arm
                        FROM {}.{}
                        WHERE patient_id IS NOT NULL AND date IS NOT NULL
                        ORDER BY patient_id, date, event_timestamp
                        """
                    ).format(sql.Identifier(schema), sql.Identifier("adverse_events_stream" + table_suffix))
                )
                for (
                    patient_id,
                    visit_date,
                    event_type,
                    severity,
                    description,
                    trial_site,
                    trial_arm,
                ) in cur.fetchall():
                    key = (str(patient_id), visit_date.isoformat())
                    visit = visits[key]
                    if trial_site:
                        visit["sites"].add(str(trial_site))
                    if trial_arm:
                        visit["arms"].add(str(trial_arm))
                    ae_text = f"{event_type} ({severity})"
                    if description and include_description:
                        ae_text += f": {description}"
                    visit["adverse_events"].append(ae_text)

    nodes: list[BaseNode] = []
    for (patient_id, visit_date_str) in sorted(visits.keys()):
        visit = visits[(patient_id, visit_date_str)]
        record_id = f"{patient_id}:{visit_date_str}"

        context_bits: list[str] = []
        if visit["sites"]:
            context_bits.append(f"site: {', '.join(sorted(visit['sites']))}")
        if visit["arms"]:
            context_bits.append(f"arm: {', '.join(sorted(visit['arms']))}")
        header = f"Patient {patient_id} clinical visit on {visit_date_str}"
        if context_bits:
            header += f" ({'; '.join(context_bits)})"
        header += "."

        sentences = [header]
        if visit["labs"]:
            sentences.append(f"Lab results: {'; '.join(visit['labs'])}.")
        if visit["meds"]:
            sentences.append(f"Medications administered: {'; '.join(visit['meds'])}.")
        if visit["vitals"]:
            sentences.append(visit["vitals"])
        if visit["adverse_events"]:
            sentences.append(f"Adverse events: {'; '.join(visit['adverse_events'])}.")

        nodes.append(
            TextNode(
                id_=f"record:{record_id}",
                text=" ".join(sentences),
                metadata={
                    "source_type": "record",
                    "patient_id": patient_id,
                    "date": visit_date_str,
                    "record_id": record_id,
                },
            )
        )

    logger.info("Built %d patient-visit node(s) from schema '%s'", len(nodes), schema)
    return nodes


def _drop_vector_staging(settings: Settings, physical_table: str) -> None:
    with psycopg.connect(_psycopg_dsn(settings.writer_dsn()), autocommit=True) as conn:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute(
                    sql.SQL("DROP TABLE IF EXISTS {}.{}").format(
                        sql.Identifier(settings.vector_schema),
                        sql.Identifier(physical_table),
                    )
                )


def index_all_docs(settings: Optional[Settings] = None) -> dict[str, int]:
    """Convert protocol PDFs and patient visits into embedded pgvector nodes in a staging table.

    Records are read from the staged trial tables. The live vector table is not touched; the
    caller publishes the staging table after every ingest step has succeeded.
    """
    cfg = settings or get_settings()
    if not cfg.rag_writer_password:
        raise ValueError("RAG_WRITER_PASSWORD must be set to write to PGVectorStore")

    protocol_nodes = _build_protocol_nodes(Path(cfg.protocol_dir))
    record_nodes = _build_patient_visit_nodes(cfg, STAGING_SUFFIX)
    all_nodes: list[BaseNode] = [*protocol_nodes, *record_nodes]

    if not protocol_nodes or not record_nodes:
        raise RuntimeError(
            f"Refusing to build an incomplete index: {len(protocol_nodes)} protocol node(s), "
            f"{len(record_nodes)} patient-visit node(s)"
        )

    staging_table = f"{cfg.vector_table}{STAGING_SUFFIX}"
    # LlamaIndex PGVectorStore names the physical table `data_<table_name>`.
    _drop_vector_staging(cfg, f"data_{staging_table}")

    embed_model = HuggingFaceEmbedding(model_name=cfg.embed_model)
    # Explicitly disable default LLM so LlamaIndex does not look for OPENAI_API_KEY during indexing.
    LlamaSettings.llm = None
    LlamaSettings.embed_model = embed_model

    vector_store = PGVectorStore.from_params(
        database=cfg.clinical_db_name,
        host=cfg.clinical_db_host,
        port=str(cfg.clinical_db_port),
        user=cfg.rag_writer_user,
        password=cfg.rag_writer_password,
        table_name=staging_table,
        schema_name=cfg.vector_schema,
        embed_dim=cfg.embed_dim,
    )
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    VectorStoreIndex(
        nodes=all_nodes,
        storage_context=storage_context,
        embed_model=embed_model,
        show_progress=False,
    )

    stats = {
        "protocol_nodes": len(protocol_nodes),
        "record_nodes": len(record_nodes),
        "total_nodes": len(all_nodes),
    }
    logger.info(
        "Staged %d total node(s) (%d protocol, %d patient-visit) into %s.data_%s",
        stats["total_nodes"],
        stats["protocol_nodes"],
        stats["record_nodes"],
        cfg.vector_schema,
        staging_table,
    )
    return stats
