#!/usr/bin/env bash
# Only for a fresh disposable Linux Docker host, not an existing cluster.
set -euo pipefail
runid="bd16-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
spark=$(python -c "import pyspark,os; print(os.path.dirname(pyspark.__file__))")
dist="$RUNNER_TEMP/hadoop"
mkdir -p yarn-evidence
cd yarn-evidence
mkdir conf
python ../yarn-lab/config.py
cp ../data/50.tsv .
uid=$(id -u)
printf 'FROM python:3.11-slim-bookworm\nRUN useradd -m -u %s bench\n' "$uid" | docker build --network=none -t "$runid" -
docker network create --internal "$runid" >/dev/null
cleanup() {
  code=$?
  if [ "$code" -ne 0 ]; then
    for name in leader nm1 nm2; do
      docker exec "$runid-$name" sh -c 'tail -n 20 /tmp/service.log; find /tmp/ylogs -name stderr -exec tail -n 14 {} \;' || true
    done
  fi
  for name in leader nm1 nm2; do docker rm -f "$runid-$name" >/dev/null 2>&1 || true; done
  docker image rm "$runid" >/dev/null || true
  docker network rm "$runid" >/dev/null || true
}
trap cleanup EXIT
for node in leader nm1 nm2; do
  docker run -d --name "$runid-$node" --hostname "$node" --network "$runid" --network-alias "$node" \
    --user bench --cap-drop ALL -v "$dist:/hadoop:ro" -v "$JAVA_HOME:/jdk:ro" -v "$spark:/spark:ro" \
    -v "$PWD:/bench" -v "$PWD/../yarn-lab:/code:ro" -e JAVA_HOME=/jdk -e HOME=/bench \
    -e SPARK_HOME=/spark -e HADOOP_HOME=/hadoop -e HADOOP_CONF_DIR=/bench/conf -e YARN_CONF_DIR=/bench/conf \
    -e HADOOP_LOG_DIR=/tmp/hlogs -e YARN_LOG_DIR=/tmp/hlogs -e HADOOP_HEAPSIZE_MAX=512 \
    -e 'HADOOP_OPTS=--add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.util=ALL-UNNAMED --add-opens=java.base/java.net=ALL-UNNAMED -XX:ActiveProcessorCount=3' \
    -e PATH=/jdk/bin:/hadoop/bin:/spark/bin:/usr/local/bin:/usr/bin:/bin \
    -w /bench "$runid" sleep infinity >/dev/null
done
# Private bind mount shared only by these three containers.

for node in leader nm1 nm2; do
  service=nodemanager
  if [ "$node" = leader ]; then service=resourcemanager; fi
  docker exec -d "$runid-$node" bash -c "yarn $service >/tmp/service.log 2>&1"
done
docker exec "$runid-leader" python /code/ready.py
docker exec "$runid-leader" bash /code/submit.sh
