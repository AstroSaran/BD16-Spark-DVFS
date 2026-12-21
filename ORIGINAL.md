# BD-16 · DVFS-aware, deadline-constrained container sizing for Spark on YARN

This prototype schedules Spark stages **offline**. It uses measured Spark local-mode profiles and a counterfactual power and frequency model. It does not change a governor, submit YARN containers or access RAPL counters. Do not interpret estimated joules as server measurements.

## Results from the [hosted benchmark](https://github.com/AstroSaran/BD16-Spark-DVFS/actions/runs/50738149810)

Four RDD jobs × two graph samples × ten test repetitions yield 80 paired replays per policy and deadline. Each value below is an estimate from the stage model. The fixed reference averaged 15.41 J and 425.18 ms on the same traces.

| Deadline multiplier | Joint mean energy | Joint mean time | Saving vs fixed | Joint misses | Fixed misses |
|---|---:|---:|---:|---:|---:|
| 1.2 | 13.10 J | 500.22 ms | 15.03% | 19/80 | 6/80 |
| 1.5 | 11.73 J | 602.05 ms | 23.92% | 10/80 | 0/80 |
| 2.0 | 10.99 J | 664.71 ms | 28.68% | 0/80 | 0/80 |

The joint policy met every tested deadline only at 2.0×. At 1.5× the sizing-only alternative saved 23.35% with zero misses. The 1.2× case shows why slack needs better uncertainty estimates. See [all seven policies](results/summary.csv), [breakdowns](results/by_job.csv), [stage decisions](results/decisions.csv) and [assumption sensitivity](results/sensitivity.csv). These values are not measurements of CPU energy.

## Reproduce

Use Python 3.12, OpenJDK 21 and Linux. Only the measurement step requires Spark. The scheduler and its tests use the standard library.

```bash
python -m unittest -v
python verify.py  # check archived metrics before generating new profiles
python -m pip install pyspark==4.0.1
python prepare.py
bash benchmark.sh
```

Use `python replay.py` to repeat the policy comparison from the saved stage CSVs. Run `python prepare.py /path/to/web-Google.txt.gz` if you already have the archive. The script verifies its SHA-256 and record count. A full profile refresh replaces the CSVs. The checksum manifest applies only to the published run. The optional exact signed-rank calculation in verify.py is descriptive because the eight cases share nested input samples and a single machine. Keep a separate checkout if you want to preserve the original timings.

## Data and workloads

[Stanford SNAP, Google web graph](https://snap.stanford.edu/data/web-Google.html) contains 5,105,039 directed hyperlinks. The original source is the 2002 Google Programming Contest, as cited by Leskovec, Lang, Dasgupta and Mahoney (2009). The scripts distribute neither the archive nor its raw edges. After skipping headers and checking integer endpoints, select every 50th and every 10th edge starting at offset zero. These nested systematic samples preserve file order and can have ordering bias.

* **TokenCount** counts both endpoint IDs as tokens and checks that the sum equals twice the edge count.
* **RangeSort** orders packed source/destination keys by range. It checks within-partition order, cross-partition boundaries and row count.
* **PageRank** applies three iterations with damping 0.85, redistributes dangling mass and checks total rank.
* **KMeans** clusters log-transformed out-degree and in-degree pairs for three Lloyd iterations with four fixed initial centres. Every point must be counted and squared error cannot increase.

These are compact RDD workloads inspired by HiBench, not official benchmark scores. Profiling excludes dataset loading and feature construction. The listener exports per-stage duration, CPU time, executor run time, GC, shuffle, peak task execution memory and disk spill. A job's wall clock is recorded separately and repeated on each row. Never sum that field. Repeat 0 warms up the JVM. Repeats 1–3 calibrate the model. Repeats 4–13 supply held-out stage durations. Thread counts run in separate Spark applications and are paired by repeat index. Individual timings and job inter-stage gaps vary.

## Scheduler

The simulated executor has 2 or 4 vcores, a 512, 768 or 1024 MiB heap and a frequency ratio of 0.6, 0.8 or 1.0. Slots use measured local parallelism. Heap size is a model constraint, not an observed heap sweep. The admissible minimum is 448 MiB + twice the slot count times the largest calibration task peak in MiB. Spark's execution memory metric does not include all JVM memory. This filter cannot guarantee absence of OOMs.

For each stage and slot count, u is the median of executor CPU time divided by executor run time across calibration runs, clipped to [0,1]. The planner uses the median stage duration t at reference speed. For frequency ratio f, it predicts t × (1 − u + u/f). Power in watts is assumed to be 10 + heap_MiB/1024 + 7 × slots × u × f³. Energy is power times seconds. Time to resize is 2 ms and time to change frequency is 0.2 ms. Transitions use base power. All constants are assumptions. Full hardware validation requires platform-specific calibration.

For each workload and size the deadlines are 1.2, 1.5 and 2 times the sum of the fixed profile's median stage durations. The schedule excludes launch time, inter-stage driver work and solver overhead. For every possible last configuration, the planner keeps only nondominated time/energy pairs. It picks the least-energy feasible path under 95% of the deadline minus time already spent. If none fits, it takes the fastest path. The joint policy observes elapsed replay time and replans after each stage. Test durations never enter the forecast.

## Comparisons and records

Fixed uses four slots, 1024 MiB and reference frequency. StaticPPW picks a single full-speed setting by job energy subject to the budget, a static efficiency proxy. It does not reproduce locality or node ranking in [Shabestari and Jafari Navimipour (2024)](https://doi.org/10.1109/TGCN.2023.3347276). Size and DVFS isolate one control at a time. OpenLoop freezes the initial joint plan. NoDeadline ignores the budget. Joint uses both controls and replans.

* `results/spark2.csv` and `spark4.csv` contain measured profiles.
* `results/trials.csv` contains paired policy replays. A miss is assessed at the full deadline.
* `results/decisions.csv` records the joint controller's action and remaining slack per stage.
* `results/summary.csv` and `by_job.csv` report mean, sample deviation, savings based on total paired energy, and misses.
* `results/sensitivity.csv` varies base power or resize delay. Timing noise, memory pressure and model misspecification can reverse conclusions.

The implementation targets a future YARN experiment using [Spark stage-level scheduling](https://spark.apache.org/docs/4.0.1/running-on-yarn.html) and worker energy counters. No production cluster performance is claimed.
