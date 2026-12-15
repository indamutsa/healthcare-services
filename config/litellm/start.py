import math
import os
import sys
from pathlib import Path
from string import Template
from tempfile import NamedTemporaryFile

import yaml


def main() -> None:
    for name in ("ANTHROPIC_API_KEY", "LITELLM_MASTER_KEY", "LITELLM_DATABASE_URL"):
        value = os.environ.get(name, "").strip()
        if not value or "<CHANGE_ME>" in value:
            raise SystemExit(f"Set {name} before starting LiteLLM")

    try:
        rpm_limit = int(os.environ["LLM_RPM_LIMIT"])
        max_budget = float(os.environ["LLM_MAX_BUDGET_USD"])
    except (KeyError, ValueError):
        raise SystemExit("Set numeric values for LLM_RPM_LIMIT and LLM_MAX_BUDGET_USD") from None

    if rpm_limit <= 0 or not math.isfinite(max_budget) or max_budget <= 0:
        raise SystemExit("LLM_RPM_LIMIT and LLM_MAX_BUDGET_USD must be positive and finite")

    config_path = Path(__file__).with_name("config.yaml")
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    for deployment in config["model_list"]:
        params = deployment["litellm_params"]
        params["model"] = Template(params["model"]).substitute(os.environ)
        params["rpm"] = rpm_limit

    general_settings = config["general_settings"]
    general_settings["max_budget"] = max_budget
    # LiteLLM reads the global spend budget from litellm_settings.
    config["litellm_settings"].update(
        max_budget=max_budget,
        budget_duration=general_settings["budget_duration"],
    )

    with NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".yaml", delete=False) as runtime_config:
        yaml.safe_dump(config, runtime_config)

    os.environ["DATABASE_URL"] = os.environ["LITELLM_DATABASE_URL"]
    os.execvp("litellm", ["litellm", "--config", runtime_config.name, *sys.argv[1:]])


if __name__ == "__main__":
    main()
