# Runbook: DVC Data Versioning

**Audience**: Data Engineers, ML Engineers  
**Purpose**: Maintain immutable lineage for bronze, silver, gold, and feature datasets.

## When to Use
- After ingestion or processing jobs fail to push DVC metadata.
- When restoring historical datasets for audits or reproductions.
- During onboarding or environment rebuilds.

## Pre-Checks
1. Ensure Levels 0-3 are running.
2. Confirm MinIO and DVC remote credentials via environment variables.
3. Verify Git workspace is clean or changes are staged appropriately.

## Standard Procedure
1. **Track Dataset**
   ```bash
   dvc add data/bronze/<dataset>/date=<YYYY-MM-DD>/
   ```
2. **Push to Remote**
   ```bash
   dvc push
   ```
3. **Commit Metadata**
   ```bash
   git add data/bronze/<dataset>/date=<YYYY-MM-DD>/.dvc
   git commit -m "chore(dvc): track <dataset> <date>"
   ```
4. **Verify Status**
   ```bash
   dvc status
   ```

## Restoration Procedure
1. Identify Git commit containing desired DVC version.
2. Checkout commit or use `git show` to extract `.dvc` file.
3. Run `dvc checkout` to restore data locally.
4. Confirm MinIO object presence and checksum.

## Troubleshooting
- **`dvc push` fails**: Check MinIO availability, credentials, and bucket permissions.
- **Missing data files**: Use `dvc pull` to download from remote.
- **Checksum mismatch**: Re-run ingestion pipeline; compare logs for corruption.

## Escalation
- If multiple jobs fail to push DVC metadata, notify on-call SRE and pause downstream promotions.
- Document incident in change log and reference this runbook execution.

Keep this runbook aligned with automation scripts and DVC upgrades.
