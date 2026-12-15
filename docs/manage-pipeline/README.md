# Pipeline manager

Run `pipeline-manager.sh` from the repository root with Bash 4.2 or later, Docker and Compose v2. Copy the environment template to `.env`, then run the generator to fill every empty secret with a random value. The generator never prints the values and sets the file mode to 600.

```bash
cp .env.template .env
./scripts/common/generate-env.sh
./pipeline-manager.sh --start --level 0
./pipeline-manager.sh -hso --level 0
```

Levels 1–6 start their dependencies before the selected level. Level 9 starts Level 0 and the trial assistant services. For Level 7, use the [Kubernetes manifests](../../gitops-deployment/). The [root README](../../README.md) lists the levels, profiles and host URLs.

| Flag | Action |
| --- | --- |
| `--start` | Start the target level and its dependencies. |
| `--stop` | Stop Levels 0, 1, 3, 6 or 9 independently. For Levels 2, 4 and 5, stop the selected level and its dependencies. Containers are stopped, not removed, and no volume is deleted. |
| `--restart-rebuild` | Rebuild and restart the selected level. |
| `--clean` | Stop and remove the containers of the selected level. Volumes are kept. |
| `--reset` | Remove the Compose project containers and its volumes. The command lists the volumes and asks you to type the project name before it deletes anything. |
| `-h`, `-l`, `-o`, `-s`, `-d`, `-v` | Show health, logs, URLs, summary, data statistics or topology. Combine short flags as needed. |
| `--debug-level N` | Run diagnostic checks from debug level 0 through `N` (0–6). |
| `--help` | Show the CLI options. |

Use [Compose inspection](../debug-ui/inspect-commands.md) for individual services. See the [verification guide](../testing/LEVEL0-4_TEST_GUIDE.md) for data and service checks, or the [command examples](LEVEL_BASED_MANAGEMENT_GUIDE.md) for feature, training and assistant tasks.
