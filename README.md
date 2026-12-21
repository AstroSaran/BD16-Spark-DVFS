# BD16 · Forecasting Spark stage durations under deadlines

This experiment branch extends the original [BD16 replay](https://github.com/AstroSaran/BD16-Spark-DVFS/tree/cc6c1bde60584aa2cb87109c50910c46800f940e). It uses the same power equation and dynamic program. The cloud study trains on measured reference-speed profiles. Every energy, DVFS and heap result is a counterfactual estimate. No process sets a CPU governor, runs YARN or reads a hardware power meter.

## Run the demonstration

The packaged download contains a ready-made **BD16_Offline.html**. Open it in a browser for a disconnected replay. The **Model evidence** tab shows optimization and held-out errors. The sealed archive also includes the local training baseline, results, raw traces, model registry and figures.

The Git branch includes the verified cloud model ZIP. Open the project folder with Python 3.11 or 3.12. A freshly cloned branch needs one installation step. The packaged download already has a populated `run` folder, so skip the first command in that case.

```sh
python -S install_model.py
python -S audit.py
python -S serve.py --open
```

The server binds to [127.0.0.1](http://127.0.0.1:8616/) only. Use Ctrl+C to stop it. If the port is busy, set `--port 8617`. The standard library is enough for all three commands. On Windows the packaged version includes **Start_BD16.cmd**. A fresh install validates the supplied ZIP digest and each numeric model before registration. A pre-existing output directory is preserved. Choose `--out another_run` for a different version and pass the same option to the server.

- `GET /api/model` returns the selected forecast, margin, development score and run ID.
- `GET /api/replay?split=Full&workload=CrossBlock&stride=1&repeat=10&beta=1.5&policy=Selected` runs a new local inference and plan, then reveals the recorded time of each action. The response consists of the deadline, matched reference joules and stage vectors. See FIELDS in `serve.py`.
- `python -S serve.py --export BD16_Offline.html` exports every evaluated trajectory into a standalone visual replay. The server recomputes a selected trajectory using the model. The offline file reads verified trajectories without a backend.
- `python -S local_check.py` starts a temporary server for the published model and asserts a known deadline miss and equality of the gzip response with the dashboard. The browser check also exercises a disconnected page and a narrow viewport.

### Two useful demonstrations

1. Select **Two workers → PageRank → 510,504 edges**. Press Play. Inspect six stage choices, change policy and compare the single-run slack to the aggregate miss count. The racks illustrate a logical split of the slots. They do not represent separate hosts.
2. Select **Full graph → CrossBlock → Run 10 → 1.5 → XGBoost + 30%**. The forecast for four slots was 1,404.81 ms. The held-out reference took 2,118 ms. At 80% simulated CPU speed and 2.2 ms of switching, the job used 2,519.98 ms against a 2,514 ms budget. Sizing only avoids this miss.

## What the tests support

The table shows estimated energy savings against fixed settings and late jobs. The multiplier applies to the sum of calibrated four-slot stage medians. Each row uses the same paired trials across policies.

| Evaluation at 1.5× | Sizing only | Original joint | Median + 20% | XGBoost + 30% |
|---|---:|---:|---:|---:|
| Later repeats | 23.09%, 0/40 | 23.87%, 4/40 | 21.17%, 0/40 | 22.42%, 0/40 |
| Two workers | 12.68%, 0/80 | 27.43%, 5/80 | 25.06%, 1/80 | 24.39%, 1/80 |
| Unseen jobs | 13.54%, 1/90 | 25.09%, 14/90 | 22.99%, 1/90 | 19.80%, 1/90 |
| Full graph | 20.05%, 0/30 | 25.93%, 1/30 | 16.93%, 0/30 | 20.85%, 1/30 |

With a strict 1.5× target on this full graph, the strongest no-miss result was sizing alone. At 2.0×, XGBoost saved 28.53% with 0/30 misses. Original joint control saved 28.47% with the same miss count. A small numerical difference on 30 correlated trials does not establish superiority. The cloud model remains the development-selected candidate in the app so that a test-set result cannot silently change the experiment.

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

## Reproduce cloud Spark profiling

From a disposable Linux checkout with Java 21, Python 3.12 and PySpark 4.0.1, run one of the commands below. They write into `worker-results`, so use a new scratch checkout for each. Save the raw profiles before testing another setting.

```sh
bash worker-test.sh
BD16_TRANSFER=1 bash worker-test.sh
BD16_TRANSFER=1 BD16_FULL=1 bash worker-test.sh
```

Each submission uses local-cluster with two worker processes on one host and a real 1 GiB executor per worker. Virtual slots and simulated heap changes stand in for alternative deployments. The three transfer workloads are an in-degree histogram, maximum out-degree and a count of links crossing eight contiguous ID ranges. Every workload receives its own three calibration repeats. The full-scale test uses all 5,105,039 edges. The data samples overlap, VM hardware differs across runs, and the slot measurements are paired by repeat index. This is evidence about these test cases. Hardware energy, true multi-node YARN scheduling, production contention and cold-start generalization remain open.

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
