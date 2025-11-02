# Local Docker Setup

Follow these steps to prepare local environments for running Levels 0-4 with Docker Compose.

## Requirements
- Docker Engine 24+
- Docker Compose v2
- 16 GB RAM (minimum) and 4 CPU cores
- GNU Make (optional) for helper targets

## Steps
1. **Bootstrap Scripts**
   ```bash
   chmod +x pipeline-manager.sh enhance-terminal.sh alpine-setup.sh
   ./enhance-terminal.sh
   ./alpine-setup.sh
   ```
2. **Configure Environment Variables**
   ```bash
   cp .env.example .env
   # Adjust MINIO credentials, Kafka retention settings, MLflow backend URLs, etc.
   ```
3. **Start Required Levels**
   ```bash
   ./pipeline-manager.sh --start --level 0
   ./pipeline-manager.sh --start --level 4
   ```
4. **Validate Services**
   ```bash
   ./pipeline-manager.sh --summary --health-check --level 4
   ```

## Volume Management
- Named volumes store MinIO buckets, PostgreSQL data, Redis snapshots, and Kafka logs.
- Use `./pipeline-manager.sh --clean --level all` to tear down and delete volumes when you need a fresh start.

## Tips
- Disable browser auto-open features in your terminal profile; inspection commands in `docs/debug-ui/` rely on manual access.
- Monitor resource usage with `docker stats` and stop higher levels when not needed.

Update this document when Docker Compose profiles or environment variable requirements change.
