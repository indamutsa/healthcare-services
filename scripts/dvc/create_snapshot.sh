#!/bin/bash
set -euo pipefail

# Usage: ./create_snapshot.sh [NAME] [DESCRIPTION]
SNAPSHOT_NAME=${1:-$(date +%Y-%m-%d)-snapshot}
DESCRIPTION=${2:-"Data snapshot created on $(date)"}

echo "📸 Creating data snapshot: $SNAPSHOT_NAME"

# Version all layers
./scripts/dvc/version_all_layers.sh $(date +%Y-%m-%d) all

echo ""
echo "✅ Snapshot created: $SNAPSHOT_NAME"
echo "   Description: $DESCRIPTION"
echo ""
echo "Next steps:"
echo "  git add data/**/*.dvc data/**/.gitignore"
echo "  git commit -m 'snapshot: $DESCRIPTION'"
echo "  git tag $SNAPSHOT_NAME"
echo "  git push origin $SNAPSHOT_NAME"
echo ""
echo "To restore this snapshot later:"
echo "  git checkout $SNAPSHOT_NAME"
echo "  python3 -m dvc pull"
