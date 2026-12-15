#!/bin/bash
set -e

INTERVAL_MINUTES=${INTERVAL_MINUTES:-60}
SPARK_CMD=("$@")  # Capture CMD arguments, if any

echo "============================================================"
echo "Continuous Spark Batch Processor"
echo "Interval: ${INTERVAL_MINUTES} minutes"
echo "============================================================"

while true; do
  echo ""
  echo "[INFO] Starting batch job at $(date)"
  echo "============================================================"

  if [ ${#SPARK_CMD[@]} -eq 0 ]; then
    # Default behavior
    /opt/spark/bin/spark-submit \
      --master spark://spark-master:7077 \
      --deploy-mode client \
      --packages org.apache.hadoop:hadoop-aws:3.3.4 \
      --conf spark.jars.ivy=/tmp/.ivy2 \
      --conf spark.executor.memory=2g \
      --conf spark.executor.cores=2 \
      /opt/spark/work-dir/jobs/bronze_to_silver_batch.py
  else
    echo "Running custom Spark command"
    "${SPARK_CMD[@]}"
  fi

  echo "[OK] Batch completed at $(date)"
  echo "Sleeping ${INTERVAL_MINUTES} minutes before next run..."
  sleep $((INTERVAL_MINUTES * 60))
done
