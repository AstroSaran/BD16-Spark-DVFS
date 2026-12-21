#!/usr/bin/env bash
set -euo pipefail
JARS="$(python -c 'import pathlib,pyspark;print(pathlib.Path(pyspark.__file__).parent/"jars")')"
mkdir -p build results
javac -cp "$JARS/*" -d build Profile.java
jar cf profile.jar -C build .
{
    java -version 2>&1
    python -V
    python -c "import pyspark;print('Spark',pyspark.__version__)"
    uname -srm
    lscpu | grep -E '^Model name:|^CPU\(s\):'
} | tee results/environment.txt
export SPARK_LOCAL_IP=127.0.0.1
for slots in 4 2; do
    spark-submit --driver-memory 3g --class Profile --master "local[$slots]" profile.jar "$slots" 13
done
python replay.py
cat results/summary.csv
