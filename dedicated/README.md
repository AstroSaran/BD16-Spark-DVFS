# Dedicated lab path · unverified on hardware

This code has only fixture tests. None of the published runs used it. The hosted YARN workflow never installs the meter, connects to workers over SSH or changes CPU policies. The interpreter requires Python 3.11. Use only in a reserved, isolated test cluster with an operator present. Never install on shared runners or machines with unrelated workloads.

## Prerequisites for a lab administrator

1. Reserve at least two independent physical Linux workers and a driver. Verify inventory and exclusivity separately. Different kernel boot IDs help detect shared kernels but do not establish physical independence. Use an isolated YARN queue restricted to those workers. Set up YARN client configuration, normal staging, Spark 4.0.1, Java 17, Python 3.11 on all machines, and NodeManager container REST access on the trusted lab network at port 8042. The lab assumes plain HTTP inside the private network and exact 1,024 / 1,536 MiB allocations. Never disable authentication or change an existing cluster's security to fit this example.
2. Verify Intel package counters under /sys/class/powercap and policy directories under /sys/devices/system/cpu/cpufreq. The administrator must delegate only the required counter reads and scaling_max_freq writes to the measurement account. Ensure a stable supply, no competing power manager, a separate restoration watchdog and a recorded copy of the previous caps. Reject if the counter could wrap twice between samples. The monitor polls every 0.2 s and rejects gaps above two seconds. Pretest the sampling period with the node's counter range and maximum package power.
3. Have the lab install the reviewed worker_meter.py as /opt/bd16/worker_meter.py, read-only to the measurement account. A root-owned, non-group-writable /etc/bd16-exclusive-caps.json must contain a JSON array of permitted integer kHz caps within every original policy range. Choose two supported caps, verifying readback and telemetry independently. Require a dedicated, non-root SSH account, known-host verification and a fixed forced command for the meter. The driver's SSH aliases must equal the worker hostnames. Do not store secrets or host inventories here.
4. Confirm the lab's watchdog restores all captured caps even on SIGKILL or machine failure. The program also restores on normal exits, catchable interruptions, SSH EOF, a 90-second action lease and most exceptions. No software finally block can protect against a hard kill. A failed or partial run requires immediate operator verification.

## Driver command

With the operator's settings in NODE1, NODE2, LOW_KHZ and HIGH_KHZ and a configured YARN client, from the project root run the following only in the authorised reservation.

```bash
python prepare.py
spark-submit --master yarn --deploy-mode client \
  --conf spark.dynamicAllocation.enabled=true \
  --conf spark.dynamicAllocation.shuffleTracking.enabled=true \
  --conf spark.dynamicAllocation.executorIdleTimeout=180s \
  --conf spark.dynamicAllocation.maxExecutors=4 \
  --conf spark.yarn.maxAppAttempts=1 \
  dedicated/joint.py --dedicated-lab --nodes "$NODE1" "$NODE2" \
  --khz "$LOW_KHZ" "$HIGH_KHZ" --output trial.private.jsonl
```

The driver warms both executor profiles, calibrates every profile and cap pair three times, then runs five alternating fixed and joint pairs. At each action boundary it minimises the sum of calibrated median package joules among remaining paths that fit 95% of the reference deadline minus elapsed time. If none fit, it chooses the fastest path. The reference deadline is 1.5 times the sum of the three median times with the large profile at the higher cap. The output is append-only within a run. Discard incomplete trials without a final completion record. Keep raw logs private.

The measured window would cover all monitored workers during each action, including some control and SSH latency, excluding gaps between actions. Package counts include worker background activity and idle executors. They omit other system components and the driver. Do not present them as whole-cluster wall energy. A CPUFreq **ceiling** is not a guaranteed clock. The driver records reported per-policy extrema, verifies cap readback and does not set voltage. Compare effective clock distributions and externally meter total power before drawing conclusions.

[Linux CPUFreq](https://docs.kernel.org/admin-guide/pm/cpufreq.html) · [Linux power capping](https://docs.kernel.org/power/powercap/powercap.html) · [Spark on YARN](https://spark.apache.org/docs/4.0.1/running-on-yarn.html)
