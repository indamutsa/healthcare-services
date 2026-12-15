# Developer scripts

Run these scripts from the repository root.

| Script | Checks |
| --- | --- |
| `dev-check.sh` | Runs the CI Ruff selection, `pytest tests/unit -v`, and `bash -n` on changed tracked shell files and new unignored shell files. Requires Ruff and pytest. |
| `security-scan.sh` | Uses Gitleaks to check committed history with redaction, and Trivy to check Kubernetes manifests. Runs each installed tool independently and reports skipped checks. A scanner failure returns nonzero. |

The post-edit YAML hook uses PyYAML when installed, or Ruby with Psych. Install PyYAML alongside the Python test dependencies for CI parity. Use the [runbook](../docs/runbooks.md) for runtime and deployment checks.
