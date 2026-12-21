#!/usr/bin/env bash
set -euo pipefail
export SPARK_LOCAL_IP=127.0.0.1
export SPARK_HOME="$(python -c 'import pathlib,pyspark;print(pathlib.Path(pyspark.__file__).parent)')"
export BD16_RESULT_DIR=worker-results
mkdir -p build worker-results
python prepare.py
if [[ "${BD16_TRANSFER:-0}" == 1 ]]; then
  python - <<'PY'
import gzip, os
stride=1 if os.getenv('BD16_FULL')=='1' else 5
with gzip.open("data/web-Google.txt.gz","rt") as src, open(f"data/{stride}.tsv","w") as dst:
    for i,line in enumerate(x for x in src if x.strip() and not x.startswith("#")):
        if i%stride==0:
            a,b=map(int,line.split())
            print(a,b,sep="\t",file=dst)
assert i+1==5105039
PY
fi
javac -cp "$SPARK_HOME/jars/*" -d build Profile.java
jar cf profile.jar -C build .
{
 java -version 2>&1
 python -V
 python -c "import pyspark;print('Spark',pyspark.__version__)"
 lscpu | grep -E '^Model name:|^CPU\(s\):'
 echo 'Two Spark workers on one Linux VM. One executor per worker.'
} | tee worker-results/environment.txt
for slots in 2 4; do
  cores=$((slots / 2))
  /usr/bin/time -v -o "worker-results/resource$slots.txt" spark-submit \
    --driver-memory 3g --class Profile --master "local-cluster[2,$cores,1536]" \
    --executor-memory 1g --executor-cores "$cores" --conf spark.cores.max="$slots" \
    --conf spark.rpc.netty.dispatcher.numThreads=2 --conf spark.executor.instances=2 \
    --conf spark.deploy.spreadOut=true profile.jar "$slots" 13
  cat "worker-results/resource$slots.txt"
  echo "BEGIN spark$slots.csv"
  cat "worker-results/spark$slots.csv"
  echo "END spark$slots.csv"
done
sha256sum worker-results/spark*.csv
if [[ "${BD16_TRANSFER:-0}" != 1 ]]; then
  python replay.py --folder worker-results
  cat worker-results/summary.csv
fi
