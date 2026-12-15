# Feature, training and assistant commands

Run these commands from the repository root. See the [manager reference](README.md) for start, stop and cleanup behaviour.

## Level 3 feature stores

```bash
./pipeline-manager.sh --start --level 3
./pipeline-manager.sh --monitor-feature-pipeline --level 3
./pipeline-manager.sh --query-offline-features --level 3
./pipeline-manager.sh --inspect-feature-volume --level 3
./pipeline-manager.sh --compare-stores --level 3
./pipeline-manager.sh --query-online-features PT00042 --level 3
```

The monitor, offline query and comparison commands accept a date. Choose a partition that exists in MinIO. See the [feature pipeline](../../applications/feature-engineering/README.md) for storage details.

## Level 4 model training

Use the [training guide](../testing/LEVEL4_MODEL_TRAINING_SERVING.md) for a fresh registry. Once the registry has a version in the serving stage, use the level manager:

```bash
./pipeline-manager.sh --start --level 4
./pipeline-manager.sh --run-training --level 4
./pipeline-manager.sh -hso --level 4
```

## Level 9 trial assistant

```bash
./pipeline-manager.sh --start --level 9
./pipeline-manager.sh --rag-ingest --level 9
./pipeline-manager.sh -hso --level 9
```

Run ingestion after upstream Silver data is available. See the [clinical RAG guide](../../applications/clinical-rag/README.md) for configuration.
