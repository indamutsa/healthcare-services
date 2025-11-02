# Pipeline Management

`pipeline-manager.sh` orchestrates Docker Compose levels and common diagnostics. This directory documents the CLI usage and helper commands.

## Quick Start
```bash
./pipeline-manager.sh --start --level 2
./pipeline-manager.sh --summary --health-check --level 2
```

## Key Concepts
- Levels are cumulative; starting a higher level automatically starts dependencies.
- Commands never open browser windows; refer to `docs/debug-ui/` for manual access.
- Health summaries aggregate container status, port bindings, and basic metrics.

## Additional Resources
- `useful-commands.md` – curated CLI recipes.
- `LEVEL_BASED_MANAGEMENT_GUIDE.md` – deep dive into cross-level operations.

Update this overview when new CLI flags or management patterns are introduced.
