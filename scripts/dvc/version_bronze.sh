#!/bin/bash
set -euo pipefail

# Usage: ./version_bronze.sh [DATE]
DATE=${1:-$(date +%Y-%m-%d)}

echo "📦 Versioning Bronze layer for $DATE..."

# Add each Bronze subdirectory
for domain in clinical_vitals lab_results adverse_events medications; do
    DATA_PATH="data/bronze/${domain}/date=${DATE}/"

    if [ -d "$DATA_PATH" ]; then
        echo "  ✓ Adding ${domain}..."
        /usr/bin/python3 -m dvc add "$DATA_PATH"
    else
        echo "  ⚠️  Skipping ${domain} (no data for $DATE)"
    fi
done

# Push to remote
echo "📤 Pushing to DVC remote..."
/usr/bin/python3 -m dvc push

# Count records (example for clinical_vitals)
RECORD_COUNT=0
if [ -d "data/bronze/clinical_vitals/date=${DATE}/" ]; then
    RECORD_COUNT=$(find "data/bronze/clinical_vitals/date=${DATE}/" -name "*.parquet" 2>/dev/null | wc -l)
fi

echo "✅ Bronze layer versioned for $DATE"
echo "   Files tracked: $RECORD_COUNT (clinical_vitals)"
echo "   DVC commit: (git commit pending)"
echo ""
echo "Next steps:"
echo "  git add data/bronze/**/*.dvc data/bronze/**/.gitignore"
echo "  git commit -m 'feat(data): Version Bronze layer for $DATE'"
echo "  git tag bronze-${DATE}"
