"""Receding-horizon, deadline-constrained replay. All watts and DVFS effects are simulated."""
import argparse
import csv
from pathlib import Path
from statistics import mean, median, stdev
from itertools import product
from collections import defaultdict
from typing import NamedTuple

POLICIES = ("Fixed", "StaticPPW", "Size", "DVFS", "Joint", "OpenLoop", "NoDeadline")
BETAS = (1.2, 1.5, 2.0)
FREQ = (1., .8, .6)
HEAPS = (512, 768, 1024)
SAFETY = .95
CAL = range(1, 4)
TEST = range(4, 14)


class Setting(NamedTuple):
    slots: int
    heap: int
    f: float


FIXED = Setting(4, 1024, 1.0)


class Stage(NamedTuple):
    ms: float
    u: float
    minimum: float


def transition(a, b, resize):
    """Uniform costs, including first changes from the default configuration."""
    return (resize if a[:2] != b[:2] else 0) + (.2 if a.f != b.f else 0)


def estimate(stage, cfg, base_w=10.0):
    # u is a proxy for CPU-sensitive time, not a fitted DVFS coefficient.
    ms = stage.ms * (1 + stage.u * (1 / cfg.f - 1))
    watts = base_w + cfg.heap / 1024 + 7 * cfg.slots * stage.u * cfg.f**3
    return ms, watts * ms / 1000


def choices(stage, policy):
    if policy == "Fixed":
        return [FIXED]
    return [Setting(c, m, f)
            for c, m, f in product((2, 4), HEAPS, FREQ)
            if m >= stage[c].minimum
            and (policy != "Size" or f == 1)
            and (policy != "DVFS" or (c, m) == FIXED[:2])]


def frontier(states):
    # Same last configuration => equal future switch costs.
    best = float("inf")
    for state in sorted(states):
        if state[1] < best:
            yield state
            best = state[1]


def plan(stages, policy, budget, last=FIXED, base=10., resize=2.):
    """Return (milliseconds, joules, path) on the nondominated frontier."""
    if policy == "StaticPPW":
        # A static efficiency proxy. No node placement or rack-locality simulation.
        options = []
        for cfg in choices(stages[0], "Size"):
            if any(s[cfg.slots].minimum > cfg.heap for s in stages):
                continue
            dt = transition(last, cfg, resize)
            costs = [estimate(s[cfg.slots], cfg, base) for s in stages]
            options.append((dt + sum(x[0] for x in costs),
                            dt*base/1000 + sum(x[1] for x in costs), (cfg,)*len(stages)))
    else:
        paths = {last: [(0., 0., ())]}
        for s in stages:
            new = {}
            for cfg in choices(s, policy):
                t, e = estimate(s[cfg.slots], cfg, base)
                records = []
                for prev, entries in paths.items():
                    dt = transition(prev, cfg, resize)
                    records.extend((tt+t+dt, ee+e+dt*base/1000, path+(cfg,))
                                   for tt, ee, path in entries)
                new[cfg] = list(frontier(records))
            paths = new
        options = [p for group in paths.values() for p in group]
    if not options:
        raise ValueError("No memory-safe plan")
    feasible = [p for p in options if policy == "NoDeadline" or p[0] <= budget]
    if not feasible:
        return min(options)  # unavoidable under current forecast: finish as early as possible
    return min(feasible, key=lambda p: (p[1], p[0]))


def simulate(profile, actual, policy, deadline, base=10., resize=2.):
    last = FIXED
    elapsed = energy = 0.
    trace = []
    path = ()
    for i, observed in enumerate(actual):
        if i == 0 or policy in ("Joint", "Size", "DVFS"):
            _, _, path = plan(profile[i:], policy, SAFETY*deadline-elapsed, last, base, resize)
        cfg, path = path[0], path[1:]
        delay = transition(last, cfg, resize)
        ms, joules = estimate(observed[cfg.slots], cfg, base)
        elapsed += ms + delay
        energy += joules + base*delay/1000
        trace.append((i, *cfg, delay, ms, joules+base*delay/1000, elapsed, deadline-elapsed))
        last = cfg
    return elapsed, energy, trace


def load(folder, prefix):
    runs = defaultdict(dict)
    for slots in (2, 4):
        with (folder/f"{prefix}{slots}.csv").open(newline="") as file:
            for r in csv.DictReader(file):
                idx = int(r["repeat"])
                if idx == 0:
                    continue
                assert int(r["slots"]) == slots and int(r["tasks"]) == 8
                key = r["workload"], int(r["stride"])
                stage = int(r["stage"])
                assert (idx, slots, stage) not in runs[key]
                runs[key][idx, slots, stage] = r
    if len(runs) != 8:
        raise ValueError("Expected four workloads at two sizes")
    for key, raw in sorted(runs.items()):
        n = 1 + max(i for _, _, i in raw)
        profiles = []
        for i in range(n):
            variants = {}
            for slots in (2, 4):
                train = [raw[r, slots, i] for r in CAL]
                clock = median(float(x["stage_ms"]) for x in train)
                ratios = [float(x["cpu_ns"])/max(1, float(x["executor_ms"])*1e6) for x in train]
                u = min(1, max(0, median(ratios)))
                # Conservative reservation for the JVM and concurrently active tasks.
                mib = max(int(x["peak_bytes"]) for x in train) / 2**20
                minimum = 448 + 2 * slots * mib
                if minimum > max(HEAPS):
                    raise ValueError("Raise the maximum heap for this profile")
                variants[slots] = Stage(clock, u, minimum)
            profiles.append(variants)
        for rep in TEST:
            actual = [{c: s._replace(ms=float(raw[rep, c, i]["stage_ms"]))
                       for c, s in variants.items()} for i, variants in enumerate(profiles)]
            yield key, rep, profiles, actual


def save(filename, data):
    with filename.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        for row in data:
            w.writerow({k:round(v, 8) if isinstance(v, float) else v for k, v in row.items()})


def summarize(rows, keys):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[k] for k in keys)].append(row)
    result = []
    for k, group in groups.items():
        j = [r["joules"] for r in group]
        result.append(dict(zip(keys,k), n=len(j), mean_j=mean(j), sd_j=stdev(j),
                           mean_ms=mean(r["ms"] for r in group),
                           saving_pct=100*(1-sum(j)/sum(r["ref_j"] for r in group)),
                           misses=sum(r["late"] for r in group),
                           miss_pct=100*mean(r["late"] for r in group)))
    return result


def main(folder, prefix):
    runs, audit, variations = [], [], []
    for (job, stride), rep, profile, actual in load(folder, prefix):
        ref_ms = sum(s[4].ms for s in profile)
        for beta in BETAS:
            # Set the same deadline for every test run from calibration only.
            deadline = beta * ref_ms
            context = dict(workload=job, stride=stride, repeat=rep, beta=beta, deadline_ms=deadline)
            for policy in POLICIES:
                ms, j, trace = simulate(profile, actual, policy, deadline)
                if policy == "Fixed":
                    reference = j
                runs.append(dict(context, policy=policy, ms=ms, joules=j, ref_j=reference,
                                 late=int(ms>deadline)))
                if policy == "Joint":
                    fields = ("stage","slots","heap_mib","f","change_ms","stage_ms",
                              "stage_j","elapsed_ms","slack_ms")
                    audit.extend(dict(context, **dict(zip(fields, step))) for step in trace)
            for base, resize in ((5, 2), (20, 2), (10, 20)):
                _, ref, _ = simulate(profile, actual, "Fixed", deadline, base, resize)
                ms, j, _ = simulate(profile, actual, "Joint", deadline, base, resize)
                variations.append(dict(context, base_w=base, resize_ms=resize, ms=ms, joules=j,
                                       ref_j=ref, late=int(ms>deadline)))
    save(folder/"trials.csv", runs)
    save(folder/"decisions.csv", audit)
    save(folder/"summary.csv", summarize(runs, ("beta", "policy")))
    save(folder/"by_job.csv", summarize(runs, ("workload","stride","beta","policy")))
    save(folder/"sensitivity.csv", summarize(variations, ("beta","base_w","resize_ms")))
    print(f"{len(runs)} policy replays, {len(audit)} joint stage decisions")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", type=Path, default=Path("results"))
    ap.add_argument("--prefix", default="spark")
    args = ap.parse_args()
    main(args.folder, args.prefix)
