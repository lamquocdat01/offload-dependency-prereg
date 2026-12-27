"""Value check before the confirmation set is opened. Prints true/false only, never a value.
Usage: python check_values.py RAW CONVERTED
real_runtime: every task has a runtime that is non-negative and below 30 days, not all runtimes are equal, and (nf-core) a zero occurs only in a process whose clock counts whole seconds.
real_sizes:   some file on an edge has bytes, and edge files do not all share one size (not applicable with a single edge file)."""
import collections, gzip, json, re, sys
from pathlib import Path

if __name__ == "__main__":
    A = json.load(open(Path(__file__).with_name("apps.json"))); bad = 0
    for a, c in {**A["confirmation"], **A["sensitivity_only"]}.items():
        j = json.load(open(Path(sys.argv[2]) / f"{a}.json", encoding="utf-8"))["workflow"]; T = j["specification"]["tasks"]; S = {f["id"]: f["sizeInBytes"] for f in j["specification"]["files"]}
        w = {t["id"]: t["runtimeInSeconds"] for t in j["execution"]["tasks"]}; ok = all(x is not None and 0 <= x < 30 * 86400 for x in w.values()) and len(set(w.values())) > 1
        if c["kind"] == "nfcore":
            text = json.load(gzip.open(Path(sys.argv[1]) / f"{a}.json.gz", "rt", encoding="utf-8"))["text"]; proc = {t: re.search(r"### name: '?\"?([^\s'\"(]+)", text[t + "/.command.run"])[1] for t in w}; by = collections.defaultdict(list)
            for t, p in proc.items(): by[p].append(w[t])
            ok = ok and all(all(x == int(x) for x in by[proc[t]]) for t in w if w[t] == 0)
        out = {f for t in T for f in t["outputFiles"]}; e = [S[f] for f in {f for t in T for f in t["inputFiles"] if f in out}]; sz = any(e) and (len(e) == 1 or len(set(e)) > 1); bad += not (ok and sz)
        print(f"{a:24} real_runtime={ok} real_sizes={sz}")
    print("all pass:", bad == 0)
