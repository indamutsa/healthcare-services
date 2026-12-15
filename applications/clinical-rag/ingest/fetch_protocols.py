import logging
from pathlib import Path
from typing import Any, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import yaml

from common.config import Settings, get_settings

logger = logging.getLogger(__name__)

DEFAULT_PROTOCOLS_FILE = Path(__file__).resolve().parent / "protocols.yaml"


def _build_session(max_retries: int) -> requests.Session:
    retry = Retry(
        total=max_retries,
        connect=max_retries,
        read=max_retries,
        status=max_retries,
        backoff_factor=1.0,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset({"GET"}),
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session = requests.Session()
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({"User-Agent": "clinical-rag-ingest/1.0"})
    return session


def _load_nct_ids(protocols_file: Path) -> list[str]:
    if not protocols_file.exists():
        raise FileNotFoundError(f"Protocols list not found: {protocols_file}")

    raw = yaml.safe_load(protocols_file.read_text(encoding="utf-8"))
    if raw is None:
        return []

    entries = raw.get("protocols", []) if isinstance(raw, dict) else raw
    if not isinstance(entries, list):
        raise ValueError(f"Expected a list of NCT IDs in {protocols_file}")

    nct_ids: list[str] = []
    for entry in entries:
        if isinstance(entry, str) and entry.strip():
            nct_ids.append(entry.strip().upper())
        elif isinstance(entry, dict) and entry.get("nct_id"):
            nct_ids.append(str(entry["nct_id"]).strip().upper())
    return nct_ids


def _select_protocol_filename(study_payload: dict[str, Any]) -> Optional[str]:
    large_docs = (
        study_payload.get("documentSection", {})
        .get("largeDocumentModule", {})
        .get("largeDocs", [])
    )
    if not isinstance(large_docs, list) or not large_docs:
        return None

    # Prefer documents explicitly marked as study protocols over standalone SAP/ICF files.
    protocol_docs = [
        doc for doc in large_docs
        if isinstance(doc, dict) and doc.get("hasProtocol") and doc.get("filename")
    ]
    for preferred_abbrev in ("Prot", "Prot_SAP"):
        for doc in protocol_docs:
            if doc.get("typeAbbrev") == preferred_abbrev:
                return str(doc["filename"])
    if protocol_docs:
        return str(protocol_docs[0]["filename"])

    for doc in large_docs:
        if not isinstance(doc, dict) or not doc.get("filename"):
            continue
        abbrev = str(doc.get("typeAbbrev", "")).lower()
        label = str(doc.get("label", "")).lower()
        if "prot" in abbrev or "protocol" in label:
            return str(doc["filename"])

    for doc in large_docs:
        if isinstance(doc, dict) and str(doc.get("filename", "")).lower().endswith(".pdf"):
            return str(doc["filename"])

    return None


def fetch_all_protocols(
    settings: Optional[Settings] = None,
    protocols_file: Optional[Path] = None,
) -> dict[str, int]:
    """Resolve and download protocol PDFs listed in protocols.yaml from ClinicalTrials.gov."""
    cfg = settings or get_settings()
    config_path = protocols_file or DEFAULT_PROTOCOLS_FILE
    protocol_dir = Path(cfg.protocol_dir)
    protocol_dir.mkdir(parents=True, exist_ok=True)

    nct_ids = _load_nct_ids(config_path)
    if not nct_ids:
        logger.warning("No NCT IDs configured in %s; nothing to fetch", config_path)
        return {"downloaded": 0, "skipped": 0, "failed": 0}

    stats = {"downloaded": 0, "skipped": 0, "failed": 0}
    api_base = cfg.ctgov_api_base.rstrip("/")
    cdn_base = cfg.ctgov_cdn_base.rstrip("/")

    with _build_session(cfg.http_max_retries) as session:
        for nct in nct_ids:
            dest_path = protocol_dir / f"{nct}.pdf"
            if dest_path.exists() and dest_path.stat().st_size > 0:
                logger.info("Skipping %s: already exists at %s", nct, dest_path)
                stats["skipped"] += 1
                continue

            study_url = f"{api_base}/{nct}"
            try:
                meta_resp = session.get(study_url, timeout=cfg.http_timeout_seconds)
                meta_resp.raise_for_status()
                study_payload = meta_resp.json()
            except Exception as exc:
                logger.warning("Failed to fetch ClinicalTrials.gov metadata for %s (%s): %s", nct, study_url, exc)
                stats["failed"] += 1
                continue

            filename = _select_protocol_filename(study_payload)
            if not filename:
                logger.warning("No protocol PDF found in largeDocumentModule for %s", nct)
                stats["failed"] += 1
                continue

            last2digits = nct[-2:]
            pdf_url = f"{cdn_base}/{last2digits}/{nct}/{filename}"
            try:
                pdf_resp = session.get(pdf_url, timeout=cfg.http_timeout_seconds)
                pdf_resp.raise_for_status()
                content = pdf_resp.content
                if not content or not content.startswith(b"%PDF"):
                    logger.warning(
                        "Downloaded payload for %s from %s is empty or not a valid PDF (%d bytes)",
                        nct,
                        pdf_url,
                        len(content),
                    )
                    stats["failed"] += 1
                    continue

                dest_path.write_bytes(content)
                stats["downloaded"] += 1
                logger.info("Saved protocol PDF for %s -> %s (%d bytes)", nct, dest_path, len(content))
            except Exception as exc:
                logger.warning("Failed to download protocol PDF for %s from %s: %s", nct, pdf_url, exc)
                stats["failed"] += 1

    logger.info(
        "Protocol fetch complete: downloaded=%d, skipped=%d, failed=%d",
        stats["downloaded"],
        stats["skipped"],
        stats["failed"],
    )
    if stats["downloaded"] == 0 and stats["skipped"] == 0 and stats["failed"] > 0:
        raise RuntimeError(f"All {stats['failed']} protocol downloads failed")

    return stats


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    fetch_all_protocols()
