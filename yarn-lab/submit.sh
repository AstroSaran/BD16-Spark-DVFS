#!/bin/bash
set -eu
export PYSPARK_PYTHON=/usr/local/bin/python3
mkdir -p /bench/events
spark-submit --master yarn --deploy-mode client --driver-memory 1g \
 --conf spark.eventLog.enabled=true --conf spark.eventLog.dir=file:///bench/events \
 --conf spark.eventLog.compress=false --conf spark.eventLog.rolling.enabled=false \
 --conf spark.driver.host=leader --conf spark.yarn.stagingDir=file:///bench/stage \
 --conf spark.ui.enabled=false --conf spark.dynamicAllocation.enabled=true \
 --conf spark.dynamicAllocation.shuffleTracking.enabled=true --conf spark.shuffle.service.enabled=false \
 --conf spark.dynamicAllocation.minExecutors=0 --conf spark.dynamicAllocation.initialExecutors=0 \
 --conf spark.dynamicAllocation.maxExecutors=4 --conf spark.dynamicAllocation.executorIdleTimeout=180s \
 --conf spark.executor.instances=0 --conf spark.executor.memory=512m --conf spark.executor.cores=1 \
 --conf spark.executor.memoryOverhead=384 --conf spark.yarn.am.memory=512m \
 --conf spark.yarn.maxAppAttempts=1 --conf spark.yarn.submit.waitAppCompletion=true \
 --conf spark.rdd.compress=true --conf spark.pyspark.python=/usr/local/bin/python3 \
 /code/probe.py
python /code/reconcile.py
