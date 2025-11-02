#!/bin/bash
set -euo pipefail

# Usage: ./restore_snapshot.sh [SNAPSHOT_NAME]
SNAPSHOT_NAME=$1

if [ -z "$SNAPSHOT_NAME" ]; then
    echo "❌ Error: Snapshot name required"
    echo "Usage: $0 <snapshot-name>"
    echo ""
    echo "Available snapshots:"
    git tag | grep -E "snapshot|bronze-|silver-|gold-|features-|data-snapshot-"
    exit 1
fi

echo "♻️  Restoring snapshot: $SNAPSHOT_NAME"

# Verify snapshot exists
if ! git tag | grep -q "^${SNAPSHOT_NAME}$"; then
    echo "❌ Snapshot not found: $SNAPSHOT_NAME"
    echo ""
    echo "Available snapshots:"
    git tag | grep -E "snapshot|bronze-|silver-|gold-|features-|data-snapshot-"
    exit 1
fi

# Checkout snapshot (note: user needs to manually commit this since git is blocked)
echo "📌 Checking out snapshot..."
echo "   Note: Git checkout is blocked in this environment"
echo "   Please run manually: git checkout $SNAPSHOT_NAME"
echo ""
echo "⏸️  Pausing for manual git checkout..."
echo "   After checking out, press Enter to continue with DVC pull"
read -p "Press Enter when ready..."

# Pull data from DVC
echo "📥 Pulling data from DVC remote..."
python3 -m dvc pull

echo ""
echo "✅ Snapshot restored: $SNAPSHOT_NAME"
echo "   Current commit: $(git rev-parse HEAD 2>/dev/null || echo 'unknown')"
echo ""
echo "Data status:"
python3 -m dvc status

echo ""
echo "To return to main branch:"
echo "  git checkout main"
