"""Unit tests for YAML configuration loading and environment variable expansion."""

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_LOADER_PATH = REPO_ROOT / "applications" / "ml-training" / "utils" / "config_loader.py"
MODEL_CONFIG_PATH = REPO_ROOT / "applications" / "ml-training" / "configs" / "model_config.yaml"


def _load_config_loader_module():
    spec = importlib.util.spec_from_file_location("config_loader", CONFIG_LOADER_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


load_config = _load_config_loader_module().load_config


def test_load_config_expands_env_vars(tmp_path, monkeypatch):
    monkeypatch.setenv("S3_ACCESS_KEY", "test-access-key")
    monkeypatch.setenv("S3_SECRET_KEY", "test-secret-key")

    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(
        's3:\n'
        '  access_key: "${S3_ACCESS_KEY}"\n'
        '  secret_key: "${S3_SECRET_KEY}"\n'
        '  tags:\n'
        '    - "key-${S3_ACCESS_KEY}"\n',
        encoding="utf-8",
    )

    loaded = load_config(str(cfg_file))
    assert loaded["s3"]["access_key"] == "test-access-key"
    assert loaded["s3"]["secret_key"] == "test-secret-key"
    assert loaded["s3"]["tags"] == ["key-test-access-key"]


def test_load_config_unset_var_defaults_to_empty_string(tmp_path, monkeypatch):
    monkeypatch.delenv("UNSET_TEST_VAR", raising=False)

    cfg_file = tmp_path / "unset.yaml"
    cfg_file.write_text('value: "${UNSET_TEST_VAR}"\n', encoding="utf-8")

    loaded = load_config(str(cfg_file))
    assert loaded["value"] == ""


def test_model_config_loads_and_has_no_hardcoded_credentials(monkeypatch):
    raw_text = MODEL_CONFIG_PATH.read_text(encoding="utf-8")
    assert "minioadmin" not in raw_text.lower()

    monkeypatch.setenv("S3_ACCESS_KEY", "ci-access")
    monkeypatch.setenv("S3_SECRET_KEY", "ci-secret")

    config = load_config(str(MODEL_CONFIG_PATH))
    assert config["data"]["target_column"] == "adverse_event_24h"
    assert config["s3"]["access_key"] == "ci-access"
    assert config["s3"]["secret_key"] == "ci-secret"
