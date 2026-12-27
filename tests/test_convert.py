"""Converter tests on small made-up records. Run: python tests/test_convert.py"""
import json, re, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import n03sim as X
from convert import convert as C


def load(W):
    p = Path(tempfile.mkdtemp()) / "x.json"; p.write_text(json.dumps(W.dump())); return X.load(p)


def edges(I): return sorted((p, c, d) for c, q in enumerate(I["par"]) for p, d in q)


def test_glob():
    for g, yes, no in (("*.bam", ["a.bam"], ["d/a.bam", ".x.bam", "a.bai"]), ("**/x.txt", ["d/x.txt", "a/b/x.txt"], ["x.tsv"]), ("*.{fa,fq}", ["a.fa", "b.fq"], ["a.fb"]), ("versions.yml", ["versions.yml"], ["versions_yml"]), ("out_?", ["out_1"], ["out_12"])):
        r = re.compile("(?:" + C.glob_re(g) + ")$"); assert all(r.match(x) for x in yes) and not any(r.match(x) for x in no), g


def test_nfcore():
    A, B, D, F = ("aa/" + "1" * 30, "bb/" + "2" * 30, "cc/" + "3" * 30, "dd/" + "4" * 30); root = "work/x/r/"; s = "/fusion/s3/nf-core-awsmegatests/" + root
    run = lambda name, out, st: f"### name: '{name}'\n### outputs:\n" + "".join(f"### - '{o}'\n" for o in out) + "### ...\n" + "\n".join(st)
    text = {A + "/.command.run": run("P:A", ["*.bam"], ["ln -s /fusion/s3/other/ref.fa ref.fa"]), B + "/.command.run": run("P:B", ["*.bam", "log"], [f"ln -s {s}{A}/a.bam a.bam"]),
            D + "/.command.run": run("P:D", ["r.txt"], [f"mkdir -p 1 && ln -s {s}{B}/a.bam 1/a.bam", f"ln -sfn {s}{B}/log log"]), F + "/.command.run": run("P:F", ["*"], []), B + "/.fusion.symlinks": "a.bam\n"}
    for k, ms in ((A, 2000), (B, 3000), (D, 500), (F, 100)): text[k + "/.command.trace"] = f"nextflow.trace/v2\nrealtime={ms}\n"; text[k + "/.exitcode"] = "1" if k == F else "0"
    size = {A + "/a.bam": 100, A + "/tmp.sam": 999, B + "/a.bam": 7, B + "/log/1": 5, B + "/log/2": 6, D + "/r.txt": 3, D + "/.command.log": 50}
    W = C.nfcore(dict(root=root, size=size, text=text, external={"/fusion/s3/other/ref.fa": [["ref.fa", 40]]}), {}); I = load(W)
    assert I["n"] == 3 and I["w"] == [2.0, 3.0, .5]                         # failed attempt dropped
    assert edges(I) == [(0, 1, 100.0), (1, 2, 111.0)]                       # link followed to 100 bytes; directory 5 + 6
    assert I["entry"] == [40.0, 0.0, 0.0] and I["exit"] == [0.0, 0.0, 3.0]  # undeclared tmp.sam ignored


def test_sebs():
    h = "func,start,end,container_id,blob.upload,blob.download,request_id\n"
    I = load(C.sebs(dict(csv=h + "generate,1,2,a,50,0,q\ntrain,3,5,b,0,50,q\ntrain,3,6,c,0,50,q\ntrain,3,6,c,0,51,z\n", static=[1, 2]), dict(bench="690.ml", request="q")))
    assert I["w"] == [1, 2, 3] and edges(I) == [(0, 1, 50.0), (0, 2, 50.0)]
    I = load(C.sebs(dict(csv=h + "decode,1,2,a,30,9,q\nanalyse,3,5,b,0,13,q\nanalyse,3,6,c,0,23,q\nsummarize,7,8,d,0,0,q\n", static=[1, 2]), dict(bench="650.vid", request="q")))
    assert edges(I) == [(0, 1, 10.0), (0, 2, 20.0), (1, 3, 0.0), (2, 3, 0.0)] and I["entry"] == [9.0, 3.0, 3.0, 0.0]


def test_taskvine():
    r = lambda i, a, b: f'0 1 TASK {i} RETRIEVED SUCCESS  0  {{}} {{"time_worker_start":[{a},"s"],"time_worker_end":[{b},"s"],"size_output_mgr":[2,"MB"],"size_input_mgr":[0.5,"MB"]}}'
    I = load(C.taskvine(dict(taskgraph='"file-buffer-rnd-a" -> "task-1";\n"task-1" -> "file-temp-rnd-t";\n"file-temp-rnd-t" -> "task-2";\n"task-2" -> "file-buffer-rnd-o";', transactions=[r(1, 5, 7.5), r(2, 8, 9)], debug=["rx from h: cache-update temp-rnd-t 77 5 6 X"]), {}))
    assert I["w"] == [2.5, 1] and edges(I) == [(0, 1, 77.0)] and I["entry"] == [5e5, 5e5] and I["exit"] == [0.0, 2e6]
    try: C.taskvine(dict(taskgraph='"a" -> "task-1";', transactions=[r(1, 0, 7.5)], debug=[]), {}); assert False
    except ValueError: pass


def test_cwlprov():
    q = lambda x: {"prov:type": {"$": "wfprov:" + x}, "prov:label": x}; T = lambda a, s: {"prov:activity": a, "prov:time": f"2020-01-01T00:00:{s:02d}.000000"}
    P = dict(activity={"m": q("WorkflowRun"), "a": q("ProcessRun"), "b": q("ProcessRun")}, wasStartedBy={"1": T("a", 1), "2": T("b", 4)}, wasEndedBy={"1": T("a", 3), "2": T("b", 5)},
             wasGeneratedBy={"1": {"prov:entity": "e1", "prov:activity": "a"}, "2": {"prov:entity": "e1", "prov:activity": "m"}}, used={"1": {"prov:entity": "in", "prov:activity": "a"}, "2": {"prov:entity": "list", "prov:activity": "b"}},
             specializationOf={"1": {"prov:specificEntity": "e1", "prov:generalEntity": "data:h1"}, "2": {"prov:specificEntity": "in", "prov:generalEntity": "data:h0"}}, hadMember={"1": {"prov:collection": "list", "prov:entity": "e1"}})
    I = load(C.cwlprov(dict(prov=P, size=dict(h0=11, h1=22)), {})); assert I["w"] == [2, 1] and edges(I) == [(0, 1, 22.0)] and I["entry"] == [11.0, 0.0]


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print(k, "PASS")
