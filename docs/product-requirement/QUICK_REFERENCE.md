# Pipeline command migration

Run the current manager from the repository root.

| Legacy use | Current command |
| --- | --- |
| Start an individual level | `./pipeline-manager.sh --start --level N` |
| Rebuild a level | `./pipeline-manager.sh --restart-rebuild --level N` |
| Check status | `./pipeline-manager.sh --summary --level N` |
| Read service logs | `./pipeline-manager.sh --logs --level N` |
| Remove level containers, keep volumes | `./pipeline-manager.sh --clean --level N` |
| Remove containers and volumes after confirmation | `./pipeline-manager.sh --reset` |

Use `N` from 0 to 6 for the legacy stack levels. The current manager also supports Level 9. See [the manager guide](../manage-pipeline/README.md) for volume handling and [the design](ARCHITECTURE_PLAN.md) for script responsibilities.
