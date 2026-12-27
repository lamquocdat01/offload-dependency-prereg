"""Raw records -> WfFormat (the subset read by n03sim.graph.load). Rules are listed in docs/CONVERSION.md.
Usage: python convert.py RAW OUT [app ...]
Prints structural counts only: tasks, edges, files with unknown size, tasks without runtime. Never prints a size or a time."""
import collections, csv, gzip, io, json, re, sys
from datetime import datetime
from pathlib import Path

SRC = re.compile(r"ln -s\w*\s+(/fusion/s3/\S+)\s+(\S+)")
HIDDEN = re.compile(r"(^|/)(\.command\.[^/]*|\.exitcode|\.fusion[^/]*)(/|$)")


class Wf:
    """Tasks with runtimes, files with sizes, parent links given by files or by control edges."""
    def __init__(s): s.t, s.files, s.note = collections.OrderedDict(), {}, collections.Counter()
    def task(s, i, name, rt): s.t[i] = dict(name=name, rt=rt, inp=[], out=[], ctl=set())
    def file(s, f, size):
        if size is None: s.note["files_unknown_size"] += f not in s.files; size = 0
        s.files.setdefault(f, int(size))
    def dump(s):
        prod = {f: i for i, t in s.t.items() for f in t["out"]}; par = {i: set(t["ctl"]) for i, t in s.t.items()}; chi = collections.defaultdict(set)
        for i, t in s.t.items():
            par[i] |= {prod[f] for f in t["inp"] if f in prod and prod[f] != i}
            for p in par[i]: chi[p].add(i)
        s.note["edges"] = sum(map(len, par.values())); s.note["tasks"] = len(s.t); s.note["tasks_without_runtime"] = sum(t["rt"] is None for t in s.t.values()); s.note["negative_runtimes"] = sum((t["rt"] or 0) < 0 for t in s.t.values())
        s.note["isolated_tasks"] = sum(not par[i] and not chi[i] for i in s.t)
        T = [dict(name=t["name"], id=i, parents=sorted(par[i]), children=sorted(chi[i]), inputFiles=list(dict.fromkeys(t["inp"])), outputFiles=list(dict.fromkeys(t["out"]))) for i, t in s.t.items()]
        return dict(workflow=dict(specification=dict(tasks=T, files=[dict(id=f, sizeInBytes=b) for f, b in s.files.items()]), execution=dict(tasks=[dict(id=i, runtimeInSeconds=t["rt"]) for i, t in s.t.items()])))


def glob_re(p):
    """Nextflow (Java) glob -> regex. '*' stays inside one path level and skips hidden files at the start of a name."""
    o, i, d = "", 0, 0
    while i < len(p):
        c = p[i]
        if p.startswith("**", i): o += ".*"; i += 2; o += "" if not p.startswith("/", i) else "(?:(?<=/)|(?<=^)|/)"; i += p.startswith("/", i); continue
        if c == "*": o += (r"(?!\.)" if i == 0 or p[i - 1] == "/" else "") + "[^/]*"
        elif c == "?": o += "[^/]"
        elif c == "{": o += "(?:"; d += 1
        elif c == "}" and d: o += ")"; d -= 1
        elif c == "," and d: o += "|"
        elif c == "[": 
            j = p.find("]", i)
            if j < 0: o += r"\["
            else: o += "[" + p[i + 1:j].replace("!", "^", 1) + "]"; i = j
        else: o += re.escape(c)
        i += 1
    return o


def nfcore(d, c):
    W = Wf(); root, size, text, ext = d["root"], d["size"], d["text"], d["external"]; pre = "/fusion/s3/nf-core-awsmegatests/" + root
    tasks = sorted(k[:-13] for k in text if k.endswith("/.command.run")); run = {t: text[t + "/.command.run"] for t in tasks}
    ok = [t for t in tasks if text.get(t + "/.exitcode", "").strip() == "0" and "realtime=" in text.get(t + "/.command.trace", "")]; W.note["attempts_dropped"] = len(tasks) - len(ok)
    links = {k[:-len(".fusion.symlinks")] + l.split("\t")[0].strip() for k, v in text.items() if k.endswith("/.fusion.symlinks") for l in v.splitlines() if l.strip()}
    stage = {t: {q.strip("'\"").replace("\\", ""): s.strip("'\"").replace("\\", "") for s, q in SRC.findall(run[t])} for t in tasks}; own = collections.defaultdict(list)
    for k in size: own[k[:33]].append(k)
    def rel(s): return s[len(pre):] if s.startswith(pre) and re.match(r"[0-9a-f]{2}/[0-9a-f]{30}/", s[len(pre):]) else None
    def under(p):
        """Files at path p (a file or a directory) of the work area."""
        return [p] if p in size else [k for k in own[p[:33]] if k.startswith(p + "/") and not HIDDEN.search(k)]
    def real(p, depth=0):
        """Size of p; a staged-in link is followed to its source; a link made by the script holds no data."""
        if p not in links: return size[p]
        st = stage.get(p[:33], {}); q = p[34:]
        for a, s in st.items():
            if q == a or q.startswith(a + "/"):
                r = rel(s)
                if r is None: return dict(ext[s] if s in ext else []).get(s[len("/fusion/s3/"):].split("/", 1)[1] + q[len(a):])
                return real(r + q[len(a):], depth + 1) if depth < 30 and r + q[len(a):] in size else None
        W.note["script_made_links"] += 1; return 0
    for t in ok:
        m = re.search(r"### name: '?\"?(.+?)'?\"?\n", run[t]); W.task(t, m[1] if m else t, int(re.search(r"realtime=(\d+)", text[t + "/.command.trace"])[1]) / 1000)
    for t in ok:
        T = W.t[t]
        for a, s in stage[t].items():
            r = rel(s)
            if r is not None:
                F = under(r); p = r[:33]
                if not F: W.note["staged_paths_missing"] += 1
                if p in W.t and p != t: T["ctl"].add(p)
                for f in F:
                    W.file(f, real(f)); T["inp"].append(f)
                    if p in W.t: W.t[p]["out"].append(f)
            else:
                F = ext.get(s) or []
                if not F: W.note["external_paths_missing"] += 1
                b = s[len("/fusion/s3/"):].split("/", 1)[0]
                for k, z in F: W.file(f"{b}/{k}", z); T["inp"].append(f"{b}/{k}")
        m = re.search(r"### outputs:\n((?:### - .*\n)*)", run[t]); pats = [re.sub(r"^(['\"])(.*)\1$", r"\2", l[6:].strip()) for l in m[1].splitlines()] if m else []
        W.note["tasks_without_declared_outputs"] += not pats
        if pats:
            R = re.compile("(?:" + "|".join(glob_re(p.rstrip("/")) for p in pats) + r")(?:/.*)?$")
            for f in own[t]:
                q = f[34:]
                if HIDDEN.search(f) or any(q == a or q.startswith(a + "/") for a in stage[t]) or not R.match(q): continue
                W.file(f, 0 if f in links else size[f]); T["out"].append(f)
    return W


def when(s): return datetime.fromisoformat(s.replace("Z", "+00:00"))


def cwlprov(d, c):
    W = Wf(); L = lambda v: v if isinstance(v, list) else [v]; P = d["prov"]; it = lambda r: [x for v in P.get(r, {}).values() for x in L(v)]
    act = {k: x for k, v in P["activity"].items() for x in L(v) if "ProcessRun" in json.dumps(x.get("prov:type"))}
    st = {x["prov:activity"]: x["prov:time"] for x in it("wasStartedBy") if "prov:time" in x}; en = {x["prov:activity"]: x["prov:time"] for x in it("wasEndedBy") if "prov:time" in x}
    has = collections.defaultdict(set)
    for x in it("specializationOf"): has[x["prov:specificEntity"]].add(x["prov:generalEntity"])
    for x in it("hadMember"): has[x["prov:collection"]].add(x["prov:entity"])
    for x in it("wasDerivedFrom"):
        if "SecondaryFile" in json.dumps(x): has[x["prov:usedEntity"]].add(x["prov:generatedEntity"])
    made = collections.defaultdict(set)
    for x in it("wasGeneratedBy"):
        if x.get("prov:activity") in act: made[x["prov:entity"]].add(x["prov:activity"])
    def leaves(e, owner=None, seen=frozenset()):
        """(content, producing task) pairs below an entity; the nearest entity generated by a task names the producer."""
        if e in seen: return set()
        if made.get(e): owner = min(made[e], key=lambda k: (when(st[k]), k))
        o = {(e, owner)} if e.startswith("data:") else set()
        for x in has.get(e, ()): o |= leaves(x, owner, seen | {e})
        return o
    for k in sorted(act, key=lambda k: (when(st[k]), k)): W.task(k, act[k].get("prov:label", k), (when(en[k]) - when(st[k])).total_seconds())
    first = {}
    for e, A in made.items():
        for a in A:
            for l, _ in leaves(e):
                f = f"{l}@{a}"; W.file(f, d["size"].get(l.split(":")[1])); W.t[a]["out"].append(f)
                if l not in first or (when(st[a]), a) < (when(st[first[l]]), first[l]): first[l] = a
    for x in it("used"):
        a = x["prov:activity"]
        if a not in W.t: continue
        for l, o in leaves(x["prov:entity"]):
            o = o or first.get(l); f = f"{l}@{o}" if o else l
            if o == a: W.note["own_output_read"] += 1; continue
            W.file(f, d["size"].get(l.split(":")[1])); W.t[a]["inp"].append(f)
            if o and f not in W.t[o]["out"]: W.t[o]["out"].append(f)
    return W


def rocrate(d, c):
    W = Wf(); G = {x["@id"]: x for x in d["crate"]["@graph"]}; L = lambda v: [] if v is None else v if isinstance(v, list) else [v]
    steps = {L(x["object"])[0]["@id"] for x in G.values() if x.get("@type") == "ControlAction"}
    def files(i):
        if i in d["size"]: return [i]
        p = i.rstrip("/") + "/"; F = [f for f in d["size"] if f.startswith(p)]
        if not F and set(L(G.get(i, {}).get("@type"))) & {"File", "Dataset"}: W.note["files_missing"] += 1
        return F
    for i in sorted(steps, key=lambda i: (when(G[i]["startTime"]), i)): W.task(i, G[i]["name"], (when(G[i]["endTime"]) - when(G[i]["startTime"])).total_seconds())
    for i in W.t:
        for k, o in (("object", "inp"), ("result", "out")):
            for x in L(G[i].get(k)):
                for f in files(x["@id"]): W.file(f, d["size"][f]); W.t[i][o].append(f)
    return W


def sebs(d, c):
    W = Wf(); R = [r for r in csv.DictReader(io.StringIO(d["csv"])) if r["request_id"] == c["request"]]; R.sort(key=lambda r: (float(r["start"]), r["container_id"])); n = collections.Counter(); by = collections.defaultdict(list)
    for r in R:
        i = f"{r['func']}_{n[r['func']]}"; n[r["func"]] += 1; W.task(i, r["func"], float(r["end"]) - float(r["start"])); by[r["func"]].append((i, int(r["blob.upload"]), int(r["blob.download"])))
    def link(p, f, b, cs): W.file(f, b); W.t[p]["out"].append(f) if p else None; [W.t[x]["inp"].append(f) for x in cs]
    if c["bench"] == "690.ml":
        (g, up, down), = by["generate"]; link(None, "generate_in", down, [g]); link(g, "dataset", up, [x[0] for x in by["train"]])
        for i, u, _ in by["train"]: link(i, i + "_out", u, [])
    else:
        (g, up, down), = by["decode"]; (s, su, sd), = by["summarize"]; link(None, "video", down, [g]); model = sum(d["static"]); link(None, "model", model, [x[0] for x in by["analyse"]])
        for i, u, w in by["analyse"]: link(g, "frames_" + i, w - model, [i]); link(i, i + "_out", u, []); W.t[s]["ctl"].add(i)
        link(None, "summarize_in", sd, [s]); link(s, "summary", su, [])
    return W


def taskvine(d, c):
    W = Wf(); ev = collections.defaultdict(dict)
    for l in d["transactions"]:
        p = l.split()
        if p[2] == "TASK" and p[4] == "RETRIEVED" and p[5] == "SUCCESS": ev[p[3]] = json.loads(l[l.rindex("{"):])
    if ev and not any(e.get("time_worker_start", [0])[0] for e in ev.values()): raise ValueError("execution start is 0 for every task: the log holds no task runtime")
    inp, out = collections.defaultdict(list), {}
    for a, b in re.findall(r'"([^"]+)" -> "([^"]+)"', d["taskgraph"]):
        if b.startswith("task-"): inp[b].append(a)
        else: out[b] = a
    size = {}
    for l in d["debug"]:
        m = re.search(r"cache-update (\S+) (\d+) ", l)
        if m: size.setdefault("file-" + m[1], int(m[2]))
    g = lambda e, k: e.get(k, [None])[0]
    for t in sorted(set(inp) | set(out.values()), key=lambda t: int(t[5:])):
        e = ev.get(t[5:], {}); a, b = g(e, "time_worker_start"), g(e, "time_worker_end"); W.task(t, "vertex", b - a if a is not None and b is not None else None)
        W.file("args-" + t, round((g(e, "size_input_mgr") or 0) * 1e6)); W.t[t]["inp"].append("args-" + t)
    for f, t in out.items():
        W.file(f, size.get(f) if f.startswith("file-temp") else round((g(ev.get(t[5:], {}), "size_output_mgr") or 0) * 1e6)); W.t[t]["out"].append(f)
    for t, F in inp.items(): W.t[t]["inp"] += [f for f in F if f in out]
    return W


def convert(raw, out, apps):
    """Convert every application; returns {app: counts or error}. A failure never stops the others."""
    log = {}; Path(out).mkdir(parents=True, exist_ok=True)
    for a, c in apps.items():
        try:
            d = json.load(gzip.open(Path(raw) / f"{a}.json.gz", "rt", encoding="utf-8")); W = globals()[c["kind"]](d, c); j = W.dump()
            if not W.t: raise ValueError("no task")
            json.dump(j, open(Path(out) / f"{a}.json", "w", encoding="utf-8")); log[a] = {k: v for k, v in W.note.items() if v}
        except Exception as e: log[a] = dict(error=f"{type(e).__name__}: {str(e)[:80]}")
    return log


if __name__ == "__main__":
    A = json.load(open(Path(__file__).with_name("apps.json"))); A = {**A["confirmation"], **A["sensitivity_only"]}; pick = sys.argv[3:]
    A = {a.split("=")[0]: json.loads(a.split("=", 1)[1]) if "=" in a else A[a] for a in pick} if pick else A
    for a, r in convert(sys.argv[1], sys.argv[2], A).items(): print(a, "expected", A[a].get("n_tasks"), r)
