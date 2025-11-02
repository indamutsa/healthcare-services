#!/bin/bash
set -euo pipefail

# Usage: ./version_features.sh [DATE] [VERSION]
DATE=${1:-$(date +%Y-%m-%d)}
VERSION=${2:-}  # Optional semantic version

echo "📦 Versioning features for $DATE..."

# Add offline features (for training)
if [ -d "data/features/offline/date=${DATE}/" ]; then
    echo "  ✓ Adding offline features..."
    /usr/bin/python3 -m dvc add "data/features/offline/date=${DATE}/"
else
    echo "  ⚠️  No offline features found for $DATE"
    echo "     Looking for: data/features/offline/date=${DATE}/"
fi

# Push to remote
echo "📤 Pushing to DVC remote..."
/usr/bin/python3 -m dvc push

# Get feature stats (example)
RECORD_COUNT=0
FEATURE_COUNT=0

if [ -d "data/features/offline/date=${DATE}/" ]; then
    RECORD_COUNT=$(find "data/features/offline/date=${DATE}/" -name "*.parquet" 2>/dev/null | wc -l)

    # Try to get feature count from first parquet file
    FIRST_FILE=$(find "data/features/offline/date=${DATE}/" -name "*.parquet" 2>/dev/null | head -1)
    if [ -n "$FIRST_FILE" ] && [ -f "$FIRST_FILE" ]; then
        FEATURE_COUNT=$(python3 << EOF
try:
    import pandas as pd
    df = pd.read_parquet("$FIRST_FILE")
    print(len(df.columns))
except:
    print(0)
EOF
)
    fi
fi

echo "✅ Features versioned for $DATE"
echo "   Files: $RECORD_COUNT"
echo "   Features: ${FEATURE_COUNT:-unknown}"
echo ""
echo "Next steps:"
echo "  git add data/features/**/*.dvc data/features/**/.gitignore"

if [ -n "$VERSION" ]; then
    echo "  git commit -m 'feat(features): Generate features for $DATE (v$VERSION)'"
    echo "  git tag v${VERSION}-features"
else
    echo "  git commit -m 'feat(features): Generate features for $DATE'"
    echo "  git tag features-${DATE}"
fi
