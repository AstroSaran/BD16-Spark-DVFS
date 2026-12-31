# BD-16 · Stage-level executor sizing on YARN and simulated DVFS

**Verified scope.** Spark actually requested two executor profiles from YARN. Two Docker NodeManagers ran on **one Linux VM**. The separate energy study replays Spark timings with hypothetical heap, frequency, power and switch costs. **No physical energy savings have been measured.** No hosted run changed a CPU frequency cap or used Intel RAPL.

## Open the project

[Download the experiment branch as a ZIP](https://github.com/AstroSaran/BD16-Spark-DVFS/archive/refs/heads/experiment/stage-forecast-20261221.zip). Extract the archive before opening the files. The following three files work together offline.

| File | Use |
|---|---|
| [BD16_Live.html](BD16_Live.html) | Open the dashboard locally. Under **YARN** choose pair 1 of the single-job experiment and inspect stage 66. |
| [BD16_YARN_Appendix_F.docx](BD16_YARN_Appendix_F.docx) | Two editable pages of supplementary results. Pagination continues at page 23 after the 22 numbered pages of the main report. |
| [BD16_YARN_Demo.mp4](BD16_YARN_Demo.mp4) | A 43-second silent, captioned walkthrough of browser timings, recorded YARN allocations and simulated delay costs. |


- **Submission archive.** Extract the entire ZIP. In the BD16 folder open **BD16_Live.html**. It contains the data and JavaScript for offline use. The named course report and original browser recording are private. This repository contains only experiment materials and the new YARN demonstration.
- **GitHub source download or clone.** Extract the archive and open **BD16_Live.html** in a current Chrome, Firefox or Edge browser. The complete standalone dashboard is included. Under YARN, scroll to **One Spark job with two shuffles** and compare job 57 with job 56. The raw dashboard.html is a template. To rebuild a separate uncompressed copy from source, use Python 3.11 or 3.12 and the commands below.
- **Local API.** On Windows run Start_BD16.cmd. Elsewhere use `python -S serve.py --open --port 0` after installing the model. Use the Python engine for offline server inference. The optional local Spark engine needs Java and PySpark.
- **Evidence.** Choose **YARN** for recorded allocations, **Spark replay** for modelled energy and delay sensitivity, and **Local benchmark** for live browser, Python or local Spark timings. The live benchmark does not drive YARN. The recorded browser demo predates the YARN tab.

```bash
python -S install_model.py
python -S serve.py --export run/BD16_Offline.html
python -S pack_dashboard.py --check
```

## Verify the course report

After installing the model registry, run `python -S extend.py` from the repository root to regenerate the 5,040 additional replays in `run/evaluation/ablation.csv` and the 156 summary rows in `run/evaluation/ablation.json`. Together with the original 4,320 held-out replays they reproduce the 13-policy comparison in Chapter 5. These replays estimate energy under a stated model. They are separate from the YARN jobs.

From the repository root, run `python -S report_tables.py` using Python 3.11 or 3.12. The script reconstructs the paired timings, executor allocations and delay comparisons from the archived measurements. It needs no external packages or network access. Tables D.1 and D.2 use the original 80 simulated cases. Tables F.1 and F.2 use actual Spark and YARN records from a separate histogram experiment. The script never converts the YARN measurements into joules.

## What ran on YARN

The [lab workflow](.github/workflows/yarn-lab.yml) provisions a ResourceManager and two NodeManagers on one isolated Docker network. It downloads the checksum-verified Stanford graph, works with the 102,101-edge stride-50 sample and uses shared local staging. The [submission script](yarn-lab/submit.sh) runs Spark 4.0.1 on Hadoop 3.4.1 with Java 17, `--master yarn`, dynamic allocation and shuffle tracking. To repeat it on a disposable Ubuntu runner, select the lab workflow on this experiment branch if available, or follow its preparation and launch steps on a fresh Linux Docker host with GITHUB_RUN_ID, GITHUB_RUN_ATTEMPT, JAVA_HOME and RUNNER_TEMP defined.

**Allocation test.** [Run 52781474364](https://github.com/AstroSaran/BD16-Spark-DVFS/actions/runs/52781474364) matched the executing container IDs to [NodeManager responses](evidence/yarn_profiles.json). A small executor requests 1 vcore and 640 MiB heap plus 384 MiB overhead. A large executor requests 2 vcores and 1,152 MiB heap plus 384 MiB overhead. Spark selects executors compatible with the RDD resource profile. A running JVM keeps its existing heap. The first large action took 5,881.90 ms and the repeat 1,308.29 ms. Both measurements include computation, preparation and scheduling. Their difference is not an isolated container launch delay.

**Adaptive test.** Three independent Spark actions form a dependent driver pipeline. They find the source block with the most outgoing crossings, the leading destination, then the number of reverse links. All decisions matched a direct graph scan. Five alternating fixed and adaptive pairs followed three calibration runs per profile. The fixed policy used large executors throughout.

| Stage partitions | Adaptive profile sequence | Median fixed wall ms | Median adaptive wall ms | Deadline ms | Fixed late | Adaptive late |
|---|---|---:|---:|---:|---:|---:|
| [16, 8, 24](evidence/yarn_adaptive.json) | Large, large, large | 2,548.10 | 2,597.76 | 4,088.98 | 0/5 | 0/5 |
| [16, 1, 24](evidence/yarn_narrow.json) | Large, small, large | 2,304.80 | 2,297.98 | 3,779.51 | 0/5 | 0/5 |

See [the wide run](https://github.com/AstroSaran/BD16-Spark-DVFS/actions/runs/52782540704) and [the narrow run](https://github.com/AstroSaran/BD16-Spark-DVFS/actions/runs/52783181060). Their exact commits are recorded in each JSON. The checked-in probe uses the second shape. The narrower case was added after the first run kept the large profile. Both use warm pools. Each profile can have a different executor count. Four small containers could participate where only one large one participated. Differences are descriptive, not an isolated causal effect of heap or core count.

The reference deadline is 1.5 times the sum of the three large-profile median durations. At each stage the controller enumerates remaining profile paths and minimises the sum of calibrated median scores subject to a 5% reserve. Each score is elapsed milliseconds × number of participating executors × (vcores + requested GiB). If no path fits, it selects the fastest one. This heuristic ignores idle executors, uses arbitrary relative weights and does not measure energy or total resource occupancy. Changing profiles can keep both pools allocated.

## One Spark job with actual shuffle boundaries

[Run 52795216319](https://github.com/AstroSaran/BD16-Spark-DVFS/actions/runs/52795216319) used one collect action per out-degree histogram. The RDD chain had 16 map tasks, one reducer and eight final tasks. Two real shuffles separate the three stages. This is a predefined profile path, separate from the driver-side adaptive test above. See [analysis and receipts](SHUFFLE_RESULTS.md).

Both schedules met 8/8 deadlines. Keeping a large executor throughout had a lower median driver time (1,514.47 ms) than large → small → large (1,634.73 ms). All 19 job-end snapshots showed the same application allocation of 7 vcores and 6,528 MiB across six running containers. Only nm2 handled tasks for this histogram. The run verifies profile selection inside one Spark job. It shows no release of allocated capacity at the observation points and no measured energy savings.

## What the energy model establishes

The original 80-case local-mode study in [results](results/summary.csv) differs from the 240-case held-out study below. At 1.5×, fixed, sizing-only, DVFS-only and joint estimated savings were 0%, 23.35%, 20.96% and 23.92%. They missed 0, 0, 6 and 10 of 80 deadlines respectively. The joint result at 2.0× was 28.68% with 0 misses. Sizing alone met more deadlines than joint control at 1.5×.

Run `python -S transition_study.py` for 5,760 paired simulations across six assumed delays. At 1.5×, keeping the 2 ms joint decisions while charging 200 ms per change produced **−5.62% estimated savings and 80/80 misses**. Replanning at 200 ms yielded 17.93% and 5/80 misses. At one second the planner eliminated all resizing. The remaining 20.96% estimate comes entirely from simulated DVFS. See the [72 summaries](evidence/transition_summary.csv). No delay in this sweep was a measured YARN startup cost.

## Locality and the hardware boundary

The reference [IEEE article](https://doi.org/10.1109/TGCN.2023.3347276) describes PPW, application block placement, rack proximity, greedy, random and Pareto choices. StaticPPW in the original replay is only a full-speed proxy. `python -S locality_baseline.py` runs a separate illustrative model with six heterogeneous synthetic nodes, three racks, replica maps, coverage ranking and an energy plus tardiness task score. Its assumptions are in the code. It does not reproduce the authors' exact algorithm and does not establish a gain over the paper. No locality scores are mixed into the measured YARN results.

[Dedicated Linux protocol](dedicated/README.md) contains an optional driver and CPUFreq/RAPL adapter for an authorised private cluster. The protocol has fixture tests only. It has never run on physical hardware. It requires independent hosts, verified permissions and reservation, and never runs automatically. The hosted lab is separate.

```bash
python -S -m unittest -v
python -S audit.py
python -S check_api.py
python -S local_check.py
```

## Live benchmark instructions

Open **BD16_Live.html** in Chrome or Edge. This single file runs PageRank automatically on a generated 510,504-edge graph using browser workers. No installation, network, server or credentials are required. The default stops after 120 batches. Each batch processes the same graph from scratch to compare scheduling decisions on a constant input. The input is deterministic synthetic data unless you import an edge list.

## Try a live run

1. In **Local benchmark**, change the deadline and compare adaptive execution with two or four workers. Changes take effect at a batch boundary. Each micro-batch validates its output. Drag the circuit board to orbit and click any worker for its latest numbers. The animated paths illustrate data flow. The measured work times are displayed below each lane.
2. Choose **Compare** for a short head-to-head run on the current input. Two warm-ups are followed by five paired tests per size, alternating which pool goes first. The live report excludes both warm-ups and shows median service time and deadline hits. **Run again** starts a normal run.
3. Select **Configure** to change the workload, graph size, batch limit or engine. For your own data, choose **Browser → Import CSV / TSV**. Use one directed edge per line with two non-negative numeric IDs. A header and lines starting with # are accepted. The import is limited to 40 MB, two million edges and 250,000 distinct nodes. Uploaded data is processed locally. The browser retains run summaries and outputs, including top node IDs, without saving the input edges.
4. Pause or stop and open **History**. Export CSV for the last 2,000 batches of the current run or up to 500 rows per saved snapshot. Up to 12 histories are stored on this browser subject to its storage settings. A batch already dispatched can finish while paused. Stop discards outstanding work, though an active server call may finish before it accepts a new job.
5. **Spark replay** provides the earlier 4,320 verified paired trials. **Models** shows the forecast study. Replay uses the trained models through the local API or the saved trajectories when disconnected. Only this view estimates energy.

## Choose an engine

| Mode | How to run | Work performed |
|---|---|---|
| Browser | Open the HTML directly | JavaScript Web Workers partition the edges, then the browser reduces the contributions. |
| Python | Double-click Start_BD16.cmd or run `python -S serve.py --open --port 0` | Choose Python under Configure. A local pool of up to four processes performs the work. |
| Apache Spark | Start_Spark.cmd or `python serve.py --spark --open --port 0` | Choose Spark under Configure. A local[4] Spark session submits real two- or four-partition RDD jobs. The session starts on the first Spark request. |

The supplied ZIP already has the model registry. For a fresh Git checkout, run `python -S install_model.py` once before launching the server. The Spark option needs Java 17 or 21 and PySpark 4.0.1 on the server. For a separate Python 3.11 or 3.12 environment, run `python -m venv .venv` and install `pyspark==4.0.1` with that environment's pip. Browser and Python modes need no Spark installation. Close the server with Ctrl+C.

## Measurement boundaries

- PageRank runs three power iterations with damping 0.85 and redistributes dangling mass. In-degree checks total incoming edge counts. Cross-block counts links crossing eight contiguous ranges of internal node indices. Imported IDs are mapped in first-seen order.
- Adaptive scheduling tries two then four partitions. It updates a separate exponentially weighted mean for each size with 32% weight on the latest batch. It picks two when the estimate plus 15% headroom fits. Otherwise it favors the faster observed size and checks the alternative after each ten batches. An immediate change in the target can affect the next decision. This online rule is distinct from the study's XGBoost forecast.
- Throughput divides cumulative edges by elapsed running time, including pacing. The latency chart uses batch service time. Browser graph preparation is outside the timer. Python and Spark can include worker initialization or graph generation in cold batches. Network transfer, JVM launch and batch interval are excluded from server latency. Compare runs within a single engine. A four-partition job does not imply four physical machines or even four simultaneously active cores.
- ML assist is an optional experiment. It uses the study model's predicted ratio of two-slot to four-slot service time, using the nearest archived input size and InHistogram as a proxy for InDegree. The forecast rescales the opposite pool’s observed time and blends it with this pool's observed time. Its weight is min(0.5, 2/(completed batches + 1)). It applies the study's guard and probes alternate parallelism every ten batches. This transfers a prior between engines. Treat the on-device comparison as the local evidence for deciding which setting to use.
- The live data carries no physical power reading. The browser uses two or four actual workers, Python uses bounded processes, and Spark changes RDD partition counts. This view does not change CPU clock, governor or YARN settings.
- To run checks, use `python -S check_engine.py`, `python -S check_api.py`, `python -S audit.py` and `python -S local_check.py`. The browser suite needs Playwright and Chrome. Run `python browser_check.py` and optionally `python browser_check.py --spark`.

## Study archive

The table shows estimated energy savings against fixed settings and late jobs. The multiplier applies to the sum of calibrated four-slot stage medians. Each row uses the same paired trials across policies.

| Evaluation at 1.5× | Sizing only | Original joint | Median + 20% | XGBoost + 30% |
|---|---:|---:|---:|---:|
| Later repeats | 23.09%, 0/40 | 23.87%, 4/40 | 21.17%, 0/40 | 22.42%, 0/40 |
| Two workers | 12.68%, 0/80 | 27.43%, 5/80 | 25.06%, 1/80 | 24.39%, 1/80 |
| Unseen jobs | 13.54%, 1/90 | 25.09%, 14/90 | 22.99%, 1/90 | 19.80%, 1/90 |
| Full graph | 20.05%, 0/30 | 25.93%, 1/30 | 16.93%, 0/30 | 20.85%, 1/30 |

With a strict 1.5× target on this full graph, the strongest no-miss result was sizing alone. At 2.0×, XGBoost saved 28.53% with 0/30 misses. Original joint control saved 28.47% with the same miss count. A small numerical difference on 30 correlated trials does not establish superiority. The cloud model remains the development-selected candidate in Spark replay so that a test-set result cannot silently change the experiment.

## Reproduce training

[Open Colab](https://colab.research.google.com/github/AstroSaran/BD16-Spark-DVFS/blob/4311e06584c16e58cd2205574ac64b0bcb5bb66b/BD16_Colab.ipynb) or import [the Kaggle notebook](BD16_Kaggle.ipynb). The notebooks download the pinned public source and checksum-verified traces, create an isolated environment, then train, select, evaluate, plot and export. Internet access is required during setup. A CPU runtime is sufficient. No secrets, GPU runtime, cloud billing or provider-specific credentials are required by the code. Platform sign-in can still be necessary.

The notebooks were exercised with nbclient in GitHub Actions. Actual Colab and Kaggle sessions were not used. The optional REPROFILE path requires Linux, Spark and Java. It downloads Stanford SNAP and collects fresh two-worker traces. The default uses the archived traces to make comparisons repeatable.

Run from a separate environment for training, keeping the frozen run unchanged.

```sh
python -m pip install -r requirements-cloud.txt matplotlib
python study.py --trials 20 --out study2
python learning.py study2
python -S evaluate.py --out study2 --worker worker-results --transfer transfer-results --scale full-results
python -S audit.py study2
python plots.py study2
python -S serve.py --out study2 --open
```

A model-specific JSON checkpoint is atomically updated after each trial. Re-run with the same directory to continue. An interrupted trial is repeated. Code, data and environment hashes protect against accidental mixing. The event log is append-only. Store checkpoints on a persistent volume for runtime deletion. The notebooks support opt-in mounted Drive storage and reuse of attached Kaggle outputs. The recovery test ran seven trials per family in the first kernel and continued to twenty per family in a second kernel. The resulting best parameters matched the original cloud run. Use the notebook's printed SHA-256 with `install_model.py --zip BD16_Models.zip --out imported --sha DIGEST` to bring a new model back to this project. Only import a ZIP from a trusted run.

## Study design

The source is [Stanford SNAP web-Google](https://snap.stanford.edu/data/web-Google.html). The original profiles are four local-mode Spark jobs at two nested input sizes. On each executor setting and stage, repeats 1–3 provide the 13 numeric features in `portable.py`. Repeat 0 is discarded. Repeats 4–8 supply a single target per profile, the log ratio of median observed time to median calibration time. The 320 timing observations yield 64 distinct training rows. Workload names and future stage metrics are excluded. Each family is held out in turn, and hyperparameters are chosen using the same four development folds. Development scores are tuning scores. Later repeats and new worker experiments provide the separate tests.

Optuna TPE uses 20 trials for each of Ridge, Extra Trees, Gradient Boosting, XGBoost, LightGBM and CatBoost. An equal-log-weight ensemble and the calibration median complete the comparison. The pipeline clips predicted log-ratios to ±0.7. The portable models store numeric parameters or tree nodes in JSON, including the linear scaler transformation. The model is reloaded and checked against the native estimator on the training features before registration. A seed alone cannot eliminate host and library differences.

The loss gives equal weight to mean absolute log error and WAPE as a fraction, then averages over families. The policy grid evaluates forecast multipliers 1.0, 1.1, 1.2 and 1.3 using out-of-fold predictions. The score is energy divided by fixed energy plus twice the miss fraction plus validation loss plus measured portable microseconds per prediction divided by 10,000. Timing varies by machine. These are explicit utility weights, not a calibrated probability guarantee. The original 5% time reserve remains in the planner. The selected controller uses XGBoost with a 30% forecast margin. Ridge won the forecasting objective alone. Extra Trees achieved the lowest test WAPE in three of the four sets.

Time is modelled as t × (1 − u + u/f) and power as 10 + heap/1024 + 7 × slots × u × f³ watts. Resource switches add 2 ms and frequency changes add 0.2 ms. Dynamic programming removes dominated paths per last setting, and replans after each stage using elapsed time. A fallback chooses the fastest remaining path. The measured job wall clock is stored once per stage row and must never be summed. The stage budget omits driver gaps and solver overhead. See the sensitivity CSV for 5 W, 20 W and 20 ms resize cases.

For this table of 64 distinct rows, low-latency tabular models directly match the task. Three calibration repeats do not provide a long time series for recurrent or temporal-fusion models. The workload DAGs are short chains, and the input web graph is not a trace of scheduler dependencies. No logged hardware interventions support an offline PPO or DQN comparison. The small discrete action space permits a direct time–energy frontier rather than an approximate evolutionary search. No deep, reinforcement-learning, GPU or TPU results are claimed.

## Reproduce the historical local-cluster traces

From a disposable Linux checkout with Java 21, Python 3.12 and PySpark 4.0.1, run one of the commands below. They write into `worker-results`, so use a new scratch checkout for each. Save the raw profiles before testing another setting.

```sh
bash worker-test.sh
BD16_TRANSFER=1 bash worker-test.sh
BD16_TRANSFER=1 BD16_FULL=1 bash worker-test.sh
```

Each historical worker submission uses local-cluster with two worker processes on one host and a real 1 GiB executor per worker. Virtual slots and simulated heap changes stand in for alternative deployments. The three transfer workloads are an in-degree histogram, maximum out-degree and a count of links crossing eight contiguous ID ranges. Every workload receives its own three calibration repeats. The full-scale test uses all 5,105,039 edges. The data samples overlap, VM hardware differs across runs, and the slot measurements are paired by repeat index. This is evidence about these test cases. Hardware energy, true multi-node YARN scheduling, production contention and cold-start generalization remain open.

## Evidence and artifacts

| Record | Contents |
|---|---|
| [Training](https://github.com/AstroSaran/BD16-Spark-DVFS/actions/runs/50838360412) | 120 trials, portable export, versioned parameters and CPU use |
| [Worker traces](https://github.com/AstroSaran/BD16-Spark-DVFS/actions/runs/50837589774) | 896 new stage rows for the four original workloads |
| [Unseen workloads](https://github.com/AstroSaran/BD16-Spark-DVFS/actions/runs/50838537973) | 504 new rows for three new workload families |
| [Full graph](https://github.com/AstroSaran/BD16-Spark-DVFS/actions/runs/50839375004) | 168 new rows at 5,105,039 edges |
| [Replay audit](https://github.com/AstroSaran/BD16-Spark-DVFS/actions/runs/50840905520) | 72 original planner comparisons, 4,320 replays, 12,960 decisions and browser tests |
| [Notebook recovery](https://github.com/AstroSaran/BD16-Spark-DVFS/actions/runs/50841397235) | Both notebooks, interrupted-study recovery and ZIP round trip |
| `run/models`, `config.json`, `events.jsonl`, `params.json` | JSON model registry, schema, source checksums, environment, event history and winning parameters |
| `run/search.csv`, `folds.csv`, `overhead.csv`, `selection_grid.csv` | All trials, out-of-family diagnostics, portable inference and policy tuning |
| `run/evaluation` | Prediction errors, matched trials, per-stage choices, by-job summaries, robustness and local timings |
| `run/usage.txt` and each trace directory’s `evidence.txt` | GNU time peak RSS, wall clock, CPU usage, trace hashes and runner metadata |
| `learning.py`, `plots.py`, `brief.py` | Generate development curves, charts and the illustrated report for the frozen study |

The experiment log is stored with the models. GitHub workflow logs and temporary artifacts have limited retention. The branch contains the original model ZIP and the measured profiles so that inference can be reconstructed after they expire.
