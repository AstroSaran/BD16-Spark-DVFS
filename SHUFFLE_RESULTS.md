# BD-16 · Supplementary single-job YARN experiment

**Question.** Can Spark run consecutive stages of one job on different executor profiles, and does doing so lower the resources retained by the application?

## Method

The [runner](https://github.com/AstroSaran/BD16-Spark-DVFS/actions/runs/52795216319) executed [this revision](https://github.com/AstroSaran/BD16-Spark-DVFS/tree/a08f8aa1abd4f4aab59035f61ffabd9c3b3ee972/yarn-lab) using Spark 4.0.1 with dynamic allocation on Hadoop 3.4.1. Both logical NodeManagers share one VM. The earlier profiling and calibration workloads warmed both pools. In this histogram experiment the two participating containers were both on nm2.

The stride-50 sample from [SNAP web-Google](https://snap.stanford.edu/data/web-Google.html) contains 102,101 directed edges. A single collect action triggers three stages. First, 16 tasks emit one count per source vertex per edge. A shuffle sends partial counts to one reducer. That reducer computes each source's out-degree and groups vertices by degree. The second shuffle distributes the counts to eight final tasks. Spark returned 9 buckets containing 101,516 vertices with outgoing links. Multiplying each bucket size by its degree and summing recovers all 102,101 edges. A direct Python scan checked every bucket in every trial.

S requests one vcore and 640 MiB heap. L requests two vcores and 1,152 MiB heap. Both add 384 MiB of overhead. Each path was declared before the job began. Three LLL jobs calibrated a deadline of 2351.467 ms at 1.5 times their median driver duration. The next eight pairs alternated order. The wall timer covers RDD construction through collection and excludes the subsequent REST verification. Negative differences favour LSL.

## Measured results

| Pair | First | LLL job | LLL ms | LSL job | LSL ms | LSL minus LLL, ms |
|---:|---|---:|---:|---:|---:|---:|
| 1 | LLL | 56 | 1496.635 | 57 | 1896.938 | 400.303 |
| 2 | LSL | 59 | 1600.001 | 58 | 1689.042 | 89.041 |
| 3 | LLL | 60 | 1493.846 | 61 | 1614.572 | 120.726 |
| 4 | LSL | 63 | 1528.508 | 62 | 1512.560 | -15.948 |
| 5 | LLL | 64 | 1695.838 | 65 | 1599.654 | -96.184 |
| 6 | LSL | 67 | 1526.450 | 66 | 1654.893 | 128.443 |
| 7 | LLL | 68 | 1444.755 | 69 | 1404.999 | -39.756 |
| 8 | LSL | 71 | 1502.497 | 70 | 1688.536 | 186.039 |

LLL met 8/8 deadlines with a median of 1,514.47 ms. LSL also met 8/8, with a median of 1,634.73 ms. LSL was faster in 3 pairs. The median of the eight within-pair differences was 104.88 ms. It answers a different question from the difference between the two policy medians. Trials share a single input, VM and Spark application. These counts do not establish a general speed benefit.

## An auditable example

Application `application_1798649318305_0001`, Spark job 57, used these [stage records](evidence/yarn_shuffle.json).

| Stage | Profile | Container suffix | Tasks | vcores | MiB | Read bytes | Written bytes | Stage ms |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 65 | L | 000006 | 16 | 2 | 1536 | 0 | 478985 | 740 |
| 66 | S | 000004 | 1 | 1 | 1024 | 478985 | 570 | 494 |
| 67 | L | 000006 | 8 | 2 | 1536 | 570 | 0 | 617 |

The first and last stages returned to the same large executor. Its heap stayed unchanged. The middle stage used a separate, smaller executor. Stage times use Spark listener timestamps and need not sum to driver wall time. The [reconciliation script](yarn-lab/reconcile.py) checks job and stage IDs, profile IDs, partition counts and shuffle I/O against the event log. The [workload](yarn-lab/dag.py) checks each task's container against the NodeManager.

## Resource interpretation

After each of the 19 jobs the YARN ResourceManager reported 6 running containers, 7 allocated vcores and 6,528 MiB. These snapshots include the application master and idle executors. They do not measure instantaneous CPU usage or rule out changes between snapshots. The observed profile switch gives no evidence that YARN returned resources to the queue. CPU frequency was unchanged by the experiment. No package energy, system power or hardware savings were measured.

To replay the consistency checks run `python -S -m unittest test_yarn_stages -v`. To collect new data, follow the [isolated lab workflow](.github/workflows/yarn-lab.yml). The raw application log is temporary. The reconciled stage records, observed container IDs, timings and result digests are preserved in the repository.
