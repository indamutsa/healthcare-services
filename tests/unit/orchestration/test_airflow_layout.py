"""Static checks on the orchestration folder. No Airflow, Kubeflow, or network is needed."""

import ast
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
ORCHESTRATION = REPO_ROOT / "orchestration"
AIRFLOW = ORCHESTRATION / "airflow"
DAGS = AIRFLOW / "dags"
PLUGINS = AIRFLOW / "plugins"
EXAMPLES = AIRFLOW / "examples"
KUBEFLOW = ORCHESTRATION / "kubeflow"

DAG_EXAMPLE_HEADER = "# Example DAG: steps are simulated; not scheduled."
SKETCH_HEADER = "# Pipeline sketch:"
TEXT_SUFFIXES = {".py", ".yaml", ".yml", ".cfg", ".md", ".txt"}
LITERAL_CREDENTIAL = re.compile(r"minioadmin|airflow:airflow|password:\s*[A-Za-z]", re.IGNORECASE)


def python_files(folder: Path) -> list[Path]:
    return sorted(path for path in folder.rglob("*.py") if "__pycache__" not in path.parts)


def parse(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def import_fallbacks(tree: ast.Module) -> list[int]:
    """Line numbers of try/except blocks that catch ImportError, which is how dummy fallbacks are written."""
    lines = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler):
            names = [node.type] if not isinstance(node.type, ast.Tuple) else list(node.type.elts)
            if any(isinstance(name, ast.Name) and name.id in {"ImportError", "ModuleNotFoundError"} for name in names):
                lines.append(node.lineno)
    return lines


def test_dags_folder_holds_exactly_the_feature_dag():
    assert [path.name for path in sorted(DAGS.glob("*.py"))] == ["feature_engineering_schedule.py"]


@pytest.mark.parametrize("path", python_files(DAGS) + python_files(PLUGINS), ids=lambda path: path.name)
def test_loaded_code_has_no_import_fallbacks(path):
    assert import_fallbacks(parse(path)) == []


@pytest.mark.parametrize("path", python_files(DAGS) + python_files(PLUGINS), ids=lambda path: path.name)
def test_loaded_code_does_not_generate_random_values(path):
    tree = parse(path)
    imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    imported |= {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert "random" not in imported


def test_feature_dag_follows_the_process_date_contract():
    source = (DAGS / "feature_engineering_schedule.py").read_text(encoding="utf-8")
    assert '"PROCESS_DATE": "{{ ds }}"' in source
    assert "AirflowException" in source  # missing input and missing output raise


def test_feature_dag_reads_no_credential_defaults():
    tree = parse(DAGS / "feature_engineering_schedule.py")
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get":
            if isinstance(node.func.value, ast.Attribute) and node.func.value.attr == "environ":
                assert len(node.args) == 1, "os.environ.get must not carry a default value"


def test_every_file_outside_the_scheduled_folders_is_labeled_as_an_example():
    files = [path for path in python_files(EXAMPLES) if path.name != "__init__.py" or path.stat().st_size > 0]
    assert files, "no example files found"
    for path in files:
        first_line = path.read_text(encoding="utf-8").splitlines()[0]
        assert first_line.startswith("# Example"), f"{path.relative_to(REPO_ROOT)} lacks an example header"


@pytest.mark.parametrize(
    "path", sorted(EXAMPLES.glob("*.py")), ids=lambda path: path.name,
)
def test_example_dags_carry_the_exact_header(path):
    assert path.read_text(encoding="utf-8").splitlines()[0] == DAG_EXAMPLE_HEADER


def test_catalog_lists_every_example_dag_and_the_scheduled_dag():
    catalog = (ORCHESTRATION / "AIRFLOW_TASKS_CATALOG.md").read_text(encoding="utf-8")
    for path in EXAMPLES.glob("*.py"):
        assert f"airflow/examples/{path.name}" in catalog
    assert "airflow/dags/feature_engineering_schedule.py" in catalog


def test_no_literal_credentials_in_orchestration_files():
    hits = []
    for path in ORCHESTRATION.rglob("*"):
        if path.is_file() and path.suffix in TEXT_SUFFIXES and "__pycache__" not in path.parts:
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                if LITERAL_CREDENTIAL.search(line):
                    hits.append(f"{path.relative_to(REPO_ROOT)}:{number}")
    assert hits == []


def test_airflow_cfg_and_dockerfile_hold_no_connection_strings():
    for path in (AIRFLOW / "config" / "airflow.cfg", AIRFLOW / "Dockerfile"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.lstrip().startswith("#"):
                continue
            assert not re.search(r"(sql_alchemy_conn|result_backend|secret_key|SQL_ALCHEMY_CONN)\s*=", line), line


@pytest.mark.parametrize("name", ["variables.yaml", "connections.yaml", "pools.yaml"])
def test_config_examples_parse_as_yaml(name):
    yaml = pytest.importorskip("yaml")
    assert yaml.safe_load((AIRFLOW / "config" / name).read_text(encoding="utf-8")) is not None


def test_connection_secrets_are_environment_placeholders():
    yaml = pytest.importorskip("yaml")
    connections = yaml.safe_load((AIRFLOW / "config" / "connections.yaml").read_text(encoding="utf-8"))["connections"]
    for connection in connections:
        password = connection.get("password")
        if password is not None:
            assert str(password).startswith("${"), connection["id"]


@pytest.mark.parametrize("path", python_files(KUBEFLOW), ids=lambda path: f"{path.parent.name}/{path.name}")
def test_kubeflow_files_are_labeled_as_sketches_and_do_not_skip_silently(path):
    text = path.read_text(encoding="utf-8")
    assert text.startswith(SKETCH_HEADER)
    assert "Pipeline definition skipped" not in text
    assert import_fallbacks(parse(path)) == []


def test_training_pipeline_gates_registration_on_a_threshold_parameter():
    source = (KUBEFLOW / "pipelines" / "training_pipeline.py").read_text(encoding="utf-8")
    assert "min_accuracy: float" in source
    assert "dsl.Condition(eval_task.outputs['accuracy'] >= min_accuracy)" in source
    condition_at = source.index("dsl.Condition")
    assert source.index("register_op(", condition_at) > condition_at
    assert ".after(eval_task)" not in source
