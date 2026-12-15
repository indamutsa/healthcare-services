# Engineering standards

## Design and review

- Write an [ADR](adr/README.md) before changing a contract across levels, a service boundary or a deployment model. Name the producers and consumers affected, the migration order, the rollback path, and the checks that show compatibility.
- Keep each PR small enough to review as one behavior change. Include the affected levels and reproduction or verification steps. Use the [definition of done](definition-of-done.md) before review.

## Data contracts and retries

- Keep Kafka topic names and existing field meanings stable. Add optional fields with defaults where consumers need them. Read existing Bronze objects and Silver Parquet partitions when testing a schema change.
- Preserve timestamp units and time zones, event and patient identifiers, partition keys, and feature and label semantics. Test an older fixture and a new fixture before changing producers. Version incompatible contracts and migrate readers before switching writers.
- Make batch and ingest jobs safe to retry. Check the same logical input or partition twice and compare row counts, keys and output paths. Preserve Spark checkpoints and use stable keys for upserts or deduplication. Keep the offline label out of online features.
- Keep database state, Kafka offsets and object writes consistent on partial failure. Report the failed partition or operation, propagate errors when work did not finish, and retry transient failures without duplicating writes. Never put secrets or full clinical payloads in logs.

## Configuration and dependencies

- Put deployment-specific settings in environment variables. Document new keys, safe examples and defaults in `../../.env.template`; wire them through `docker-compose.yml` or the Level 7 manifests as applicable.
- Pin dependencies in the owning Python requirements file or Maven POM. Use identifiable container tags. Review dependency and image bumps separately when they affect multiple levels.

## Signals and language conventions

- Give services a cheap health probe and a separate readiness check where startup depends on external artifacts, as in model serving. Verify metrics with the Prometheus scrape configuration. Use stable labels and log operation, outcome and useful correlation identifiers. Preserve Langfuse trace IDs on the Level 9 path.
- In Python, follow existing module boundaries and use type annotations and typed request models where the service uses them. Use module loggers and run the [CI Ruff selection](testing-strategy.md).
- In Java, use the existing Java 17 and Spring Boot patterns. Keep validation at the API boundary, MQ routing in the service layer, and listeners in the processor. Use parameterized SLF4J logging and verify with Maven.
- In shell, use Bash for the manager and its sourced scripts. Keep arguments quoted, use arrays for conditional Compose flags, and preserve the exit code of failed jobs. Check each changed shell file with `bash -n`.
