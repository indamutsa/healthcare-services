# Pipeline manager design

The CLI keeps level selection and dispatch in [pipeline-manager.sh](../../pipeline-manager.sh). Shared level definitions are in [scripts/common/config.sh](../../scripts/common/config.sh). Each service group provides management and health-check functions under [scripts/](../../scripts/).

| Concern | Code |
| --- | --- |
| Flags, validation and dispatch | `pipeline-manager.sh`, `scripts/common/validation.sh` |
| Level names, service names, profiles and dependencies | `scripts/common/config.sh`; Level 9 is added in the entrypoint. |
| Start, stop and rebuild | `scripts/<layer>/manage.sh` |
| Health probes | `scripts/<layer>/health-checks.sh` |
| Diagnostic depth | `scripts/debug-monitoring/debug-final.sh` |

The dependency resolver builds a set of levels and orders them numerically for startup. Management functions target Compose service names. Status checks can use a separate list of container names. For example, the `clinical-data-gateway` service runs in the `clinical-gateway` container.

Stop behaviour depends on the selected level. Details and user commands are in the [pipeline manager guide](../manage-pipeline/README.md).
