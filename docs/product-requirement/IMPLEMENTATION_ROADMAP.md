# Pipeline implementation roadmap

The original modularisation plan separated lifecycle, validation and health checks by service level. The [pipeline manager design](ARCHITECTURE_PLAN.md) documents the resulting structure.

## Remaining integration work

- Connect the simulated Airflow and Kubeflow tasks to the application jobs where automated orchestration is required. Validate task inputs, access to the data stores and failure handling.
- Define and verify model promotion and rollback conditions against the deployed model. Local training and serving use the [MLflow workflow](../testing/LEVEL4_MODEL_TRAINING_SERVING.md).
- Define the planned Level 8 security checks and how they fit the existing CI workflow.
- Use the [product requirements](clinical_mlops_prd.md) to track acceptance criteria, including model quality, latency, reproducibility and auditability.
