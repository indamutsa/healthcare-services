"""Tests for bearer authentication, principal derivation, and thread scoping."""

import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
APP_DIR = REPO_ROOT / "applications" / "clinical-rag" / "app"


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, APP_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


auth = _load("rag_auth", "auth.py")
evidence = _load("rag_evidence", "evidence.py")

TOKEN = "token-for-tests-one"
OTHER_TOKEN = "token-for-tests-two"


def test_bearer_token_parsing():
    assert auth.bearer_token("Bearer abc") == "abc"
    assert auth.bearer_token("bearer abc") == "abc"
    assert auth.bearer_token(None) is None
    assert auth.bearer_token("") is None
    assert auth.bearer_token("Basic abc") is None
    assert auth.bearer_token("Bearer") is None
    assert auth.bearer_token("Bearer   ") is None


def test_authenticate_accepts_only_the_configured_token():
    assert auth.authenticate(f"Bearer {TOKEN}", TOKEN) == TOKEN
    for header in (None, "", "Bearer wrong", "Basic " + TOKEN, TOKEN):
        with pytest.raises(auth.AuthenticationError):
            auth.authenticate(header, TOKEN)


def test_authenticate_fails_closed_when_no_token_is_configured():
    for expected in (None, ""):
        with pytest.raises(auth.AuthenticationError):
            auth.authenticate("Bearer anything", expected)
        with pytest.raises(auth.AuthenticationError):
            auth.authenticate("Bearer ", expected)


def test_principal_is_stable_and_does_not_expose_the_token():
    first = auth.principal_id(TOKEN, "alice")
    assert first == auth.principal_id(TOKEN, "alice")
    assert TOKEN not in first and "alice" not in first
    assert len(first) == 32


def test_principal_differs_by_token_and_by_user_label():
    assert auth.principal_id(TOKEN) != auth.principal_id(OTHER_TOKEN)
    assert auth.principal_id(TOKEN, "alice") != auth.principal_id(TOKEN, "bob")
    assert auth.principal_id(TOKEN, "alice") != auth.principal_id(TOKEN)
    # The same label under another token is a different principal.
    assert auth.principal_id(TOKEN, "alice") != auth.principal_id(OTHER_TOKEN, "alice")


def test_blank_user_label_is_the_token_principal():
    assert auth.principal_id(TOKEN, None) == auth.principal_id(TOKEN, "") == auth.principal_id(TOKEN, "  ")


@pytest.mark.parametrize("label", ["bad user", "semi;colon", "x" * 129, "line\nbreak", "unié"])
def test_invalid_user_labels_are_rejected(label):
    with pytest.raises(auth.InvalidUserError):
        auth.principal_id(TOKEN, label)


class FakeCheckpointer:
    """Stands in for the checkpoint store: state is only reachable through the key it was saved under."""

    def __init__(self):
        self.threads: dict[str, list[str]] = {}

    def append(self, key: str, turn: str) -> None:
        self.threads.setdefault(key, []).append(turn)

    def history(self, key: str) -> list[str]:
        return list(self.threads.get(key, []))


def test_same_client_thread_id_maps_to_different_keys_per_principal():
    alice = auth.principal_id(TOKEN, "alice")
    bob = auth.principal_id(TOKEN, "bob")
    assert auth.scoped_thread_key(alice, "t1") != auth.scoped_thread_key(bob, "t1")
    assert auth.scoped_thread_key(alice, "t1") == auth.scoped_thread_key(alice, "t1")
    assert auth.scoped_thread_key(alice, "t1") != auth.scoped_thread_key(alice, "t2")


def test_a_second_principal_cannot_read_or_continue_a_thread():
    store = FakeCheckpointer()
    alice = auth.principal_id(TOKEN, "alice")
    other_token_holder = auth.principal_id(OTHER_TOKEN, "alice")
    bob = auth.principal_id(TOKEN, "bob")

    store.append(auth.scoped_thread_key(alice, "shared-id"), "alice asked about ALT results")

    for intruder in (bob, other_token_holder):
        key = auth.scoped_thread_key(intruder, "shared-id")
        assert store.history(key) == []
        store.append(key, "intruder follow-up")

    assert store.history(auth.scoped_thread_key(alice, "shared-id")) == ["alice asked about ALT results"]


def test_api_passes_only_the_scoped_key_to_the_checkpointer():
    # api.py needs the full service stack to import, so this checks the wiring in its source.
    source = (APP_DIR / "api.py").read_text(encoding="utf-8")
    assert '"configurable": {"thread_id": thread_key}' in source
    assert "thread_key = scoped_thread_key(principal, thread_id)" in source
    assert '"configurable": {"thread_id": thread_id}' not in source
    assert "authenticate(authorization, state.settings.rag_api_token)" in source
    assert "RAG_API_TOKEN must be set" in source


def test_restricted_columns_are_everything_off_the_allowlist():
    columns = {
        "lab_results": ["patient_id", "test_name", "performing_lab", "lab_id"],
        "medications": ["patient_id", "drug_name", "Administered_By"],
    }
    hidden = evidence.restricted_columns(columns, ["patient_id", "TEST_NAME", "drug_name"])
    assert hidden == {"performing_lab", "lab_id", "administered_by"}


def test_a_new_column_is_restricted_until_it_is_approved():
    columns = {"lab_results": ["patient_id", "new_free_text"]}
    assert evidence.restricted_columns(columns, ["patient_id"]) == {"new_free_text"}
    assert evidence.restricted_columns(columns, ["patient_id", "new_free_text"]) == set()
