"""Verify the published run and inspect the timing/energy trade-off (standard library)."""
import csv
import hashlib
from collections import defaultdict
from itertools import product
from pathlib import Path
from statistics import mean


def read(name):
    with (Path("results") / name).open(newline="") as f:
        return list(csv.DictReader(f))


def verify():
    for row in Path("SHA256SUMS").read_text().splitlines():
        digest, name = row.split("  ")
        data = Path(name).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Unexpected file content: " + name)
    trials = read("trials.csv")
    actions = read("decisions.csv")
    assert len(trials) == 1680 and len(actions) == 960
    assert len(read("spark2.csv")) == len(read("spark4.csv")) == 448

    def key(row):
        return row["workload"], row["stride"], row["repeat"], row["beta"]

    decisions = defaultdict(list)
    for row in actions:
        decisions[key(row)].append(row)
    for row in trials:
        if row["policy"] != "Joint":
            continue
        path = decisions[key(row)]
        assert abs(sum(float(x["stage_j"]) for x in path) - float(row["joules"])) < 1e-6
        assert abs(float(path[-1]["elapsed_ms"]) - float(row["ms"])) < 1e-6
        assert int(row["late"]) == int(float(row["ms"]) > float(row["deadline_ms"]))
    print("All nine files and all 240 joint replays verified.")


def paired_comparison():
    # One mean per workload/size case. Paired signed-rank test over the 8 cases,
    # not over all 80 repeats as if they were independent datasets.
    # Exploratory only: samples overlap and share a single runner.
    for beta in ("1.2", "1.5", "2.0"):
        groups = defaultdict(list)
        for r in read("trials.csv"):
            if r["policy"] == "Joint" and r["beta"] == beta:
                groups[r["workload"], r["stride"]].append(float(r["ref_j"])-float(r["joules"]))
        deltas = sorted([mean(x) for x in groups.values()], key=abs)
        assert len(deltas) == 8 and len(set(map(abs, deltas))) == 8 and 0 not in deltas
        ranks = range(1, 9)
        wplus = sum(r for r, x in zip(ranks, deltas) if x > 0)
        w = min(wplus, sum(ranks)-wplus)
        sums = [sum(r*z for r,z in zip(ranks, bits)) for bits in product((0,1), repeat=8)]
        p = sum(min(x, sum(ranks)-x) <= w for x in sums) / len(sums)
        print(f"beta {beta}, signed-rank W={w}, two-sided exploratory p={p:.7f}")


if __name__ == "__main__":
    verify()
    paired_comparison()
