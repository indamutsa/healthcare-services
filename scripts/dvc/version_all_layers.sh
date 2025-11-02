#!/bin/bash
set -euo pipefail

DATE=${1:-$(date +%Y-%m-%d)}
LAYER=${2:-all}  # bronze, silver, gold, or all

echo "📦 Versioning data layers for $DATE..."

version_layer() {
    local layer=$1
    local date=$2

    echo "  📂 Versioning $layer layer..."

    # Find all subdirectories in layer
    for dir in data/${layer}/*/date=${date}/; do
        if [ -d "$dir" ]; then
            echo "    ✓ Adding $(basename $(dirname $dir))..."
            /usr/bin/python3 -m dvc add "$dir"
        fi
    done

    # Also check non-dated directories
    for subdir in data/${layer}/*/; do
        if [ -d "$subdir" ] && [ ! -d "${subdir}date=${date}/" ]; then
            # This is a non-dated directory, check if it has data
            if [ "$(ls -A $subdir 2>/dev/null)" ]; then
                echo "    ✓ Adding $(basename $subdir) (non-dated)..."
                /usr/bin/python3 -m dvc add "$subdir"
            fi
        fi
    done
}

# Version specified layer(s)
case $LAYER in
    bronze)
        version_layer "bronze" "$DATE"
        ;;
    silver)
        version_layer "silver" "$DATE"
        ;;
    gold)
        version_layer "gold" "$DATE"
        ;;
    all)
        version_layer "bronze" "$DATE"
        version_layer "silver" "$DATE"
        version_layer "gold" "$DATE"
        ;;
    *)
        echo "❌ Invalid layer: $LAYER (use bronze, silver, gold, or all)"
        exit 1
        ;;
esac

# Push to remote
echo "📤 Pushing to DVC remote..."
/usr/bin/python3 -m dvc push

echo "✅ ${LAYER} layer(s) versioned for $DATE"
echo ""
echo "Next steps:"
echo "  git add data/**/*.dvc data/**/.gitignore"
echo "  git commit -m 'feat(data): Version ${LAYER} layer(s) for $DATE'"
if [ "$LAYER" = "all" ]; then
    echo "  git tag data-snapshot-${DATE}"
else
    echo "  git tag ${LAYER}-${DATE}"
fi
