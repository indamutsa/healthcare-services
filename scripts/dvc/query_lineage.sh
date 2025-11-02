#!/bin/bash
set -euo pipefail

# Usage: ./query_lineage.sh [MLFLOW_RUN_ID]

if [ $# -eq 0 ]; then
    echo "Usage: $0 <mlflow-run-id>"
    echo ""
    echo "Example: $0 abc123def456"
    exit 1
fi

RUN_ID=$1

echo "🔍 Querying data lineage for MLflow run: $RUN_ID"
echo ""

# Query MLflow for DVC commit (requires MLflow to be running)
echo "📊 MLflow Run Details:"
python3 << EOF
try:
    import mlflow
    import json

    mlflow.set_tracking_uri("http://mlflow:5000")

    # Get run details
    run = mlflow.get_run("$RUN_ID")

    # Extract DVC lineage
    dvc_commit = run.data.params.get('dvc_commit_hash', 'Not found')
    dataset_version = run.data.params.get('dataset_version', 'Not found')
    date = run.data.params.get('date', 'Not found')

    print(f"   DVC Commit: {dvc_commit}")
    print(f"   Dataset Version: {dataset_version}")
    print(f"   Date: {date}")
    print("")

    # Show all DVC-related params
    print("📦 Data Lineage Parameters:")
    for key, value in run.data.params.items():
        if 'dvc' in key.lower() or 'data' in key.lower() or 'feature' in key.lower():
            print(f"   {key}: {value}")

    # Save DVC commit for next step
    with open('/tmp/dvc_commit.txt', 'w') as f:
        f.write(dvc_commit)

except Exception as e:
    print(f"   ❌ Error querying MLflow: {e}")
    print("   Ensure MLflow is running and run ID is correct")
    exit(1)
EOF

if [ $? -ne 0 ]; then
    exit 1
fi

DVC_COMMIT=$(cat /tmp/dvc_commit.txt 2>/dev/null || echo "")

if [ -z "$DVC_COMMIT" ] || [ "$DVC_COMMIT" = "Not found" ]; then
    echo ""
    echo "⚠️  No DVC commit found in MLflow run"
    echo "   This run may not have DVC lineage tracking enabled"
    exit 1
fi

echo ""
echo "📝 Git Commit Details:"
git show --stat "$DVC_COMMIT" 2>/dev/null || echo "   ❌ Commit not found in repository"

echo ""
echo "📁 DVC-tracked data at this commit:"
git ls-tree -r "$DVC_COMMIT" --name-only 2>/dev/null | grep ".dvc$" || echo "   No .dvc files found"

echo ""
echo "🔄 To reproduce this training run with exact data:"
echo "   git checkout $DVC_COMMIT"
echo "   python3 -m dvc pull"
echo "   # Run training script"
echo "   git checkout main  # Return to main when done"
