"""Recompute the BD-16 report's YARN and sensitivity comparisons from saved observations."""
import csv
import json
from pathlib import Path
from statistics import median
ROOT = Path(__file__).resolve().parent

def read(path):
    with (ROOT / path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))

def main():
    study = json.loads((ROOT/"evidence/yarn_shuffle.json").read_text())
    runs = [r for r in study["jobs"] if r["rep"] >= 0]
    assert len(runs) == 16 and len({r["answer_sha256"] for r in runs}) == 1
    assert study["physical_energy_j"] is None
    by_pair = {(r["rep"], r["path"]): r for r in runs}
    delta = []
    print("Table F.1  Driver times in ms, measured on one shared VM")
    print("Pair   LLL job    LLL ms    LSL job    LSL ms    LSL minus LLL")
    for i in range(8):
        a,b = (by_pair[i,path] for path in ("LLL","LSL"))
        delta.append(b["wall_ms"] - a["wall_ms"])
        print(f"{i+1:4d} {a['job']:9d} {a['wall_ms']:9.3f} {b['job']:10d} {b['wall_ms']:9.3f} {delta[-1]:14.3f}")
    for name in ("LLL","LSL"):
        rr = [r for r in runs if r["path"] == name]
        assert all(r["late"] == (r["wall_ms"] > study["deadline_ms"]) for r in rr)
        print(name, "median ms", round(median(r["wall_ms"] for r in rr),2), "misses", sum(r["late"] for r in rr))
    print("Median paired difference (ms)", round(median(delta),2), "LSL faster in", sum(d<0 for d in delta), "pairs")
    print("Observed job-end snapshots (containers, vcores, MiB)", sorted(set(
        (r["running_containers"], r["allocated_vcores"], r["allocated_mib"]) for r in study["jobs"])))
    print("Table F.2  Job 57, stage, executor, allocated vcores and MiB, tasks, shuffle read/write bytes, duration ms")
    for stage in by_pair[0,"LSL"]["stages"]:
        for cid,tasks in stage["tasks"].items():
            print(stage["stage"],cid,*study["containers"][cid],tasks,stage["shuffle_read"],stage["shuffle_write"],stage["stage_ms"])
    print("Table D.1  Original simulated energy savings (%) and misses out of 80")
    for row in read("results/summary.csv"):
        if row["beta"]=="1.5" and row["policy"] in ("Fixed","Size","DVFS","Joint"):
            print(row["policy"],round(float(row["saving_pct"]),2),row["misses"])
    print("Table D.2  Assumed transition ms, method, simulated saving (%), misses and changes")
    for row in read("evidence/transition_summary.csv"):
        if row["beta"]=="1.5" and row["policy"]=="Joint" and int(row["cost_ms"])<=1000:
            print(row["cost_ms"],row["mode"],round(float(row["estimated_saving_pct"]),2),row["misses"],row["changes"])

if __name__=="__main__":
    main()
