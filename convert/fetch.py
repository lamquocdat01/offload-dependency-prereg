"""Download the raw records of each application into RAW/<app>.json.gz. Values are stored, never printed.
Usage: python fetch.py RAW [app ...]      (public sources, no credentials)"""
import collections, gzip, html, io, json, re, sys, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote
import requests

S = requests.Session()
S.headers["User-Agent"] = "offload-dependency-fetch/1.0 (academic research script)"
S.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=24, max_retries=3))
BUCKET = {b: f"https://{b}.s3-eu-west-1.amazonaws.com/" for b in ("nf-core-awsmegatests", "ngi-igenomes", "annotation-cache")}
SRC = re.compile(r"ln -s\w*\s+(/fusion/s3/\S+)\s+(\S+)")


def get(url, params=None, ok404=False):
    for _ in range(5):
        try: r = S.get(url, params=params, timeout=60)
        except requests.RequestException: continue
        if r.status_code == 200: return r
        if r.status_code == 404 and ok404: return None
    raise RuntimeError("cannot fetch " + url[:160])


def ls(bucket, prefix):
    """All (key, size) pairs under a prefix."""
    out, tok = [], None
    while True:
        q = {"list-type": "2", "prefix": prefix, "max-keys": "1000"}
        if tok: q["continuation-token"] = tok
        t = get(BUCKET[bucket], q).text
        out += [(html.unescape(k), int(s)) for k, s in re.findall(r"<Contents><Key>([^<]*)</Key>.*?<Size>(\d+)</Size>", t)]
        m = re.search(r"<NextContinuationToken>([^<]*)", t)
        if not m: return out
        tok = html.unescape(m[1])


def nfcore(app, c):
    b = "nf-core-awsmegatests"; root = f"work/{c.get('app', app)}/{c['run']}/"
    with ThreadPoolExecutor(16) as ex:
        keys = [x for part in ex.map(lambda h: ls(b, root + h), "0123456789abcdef") for x in part if re.match(r"[0-9a-f]{2}/[0-9a-f]{30}/", x[0][len(root):])]
        size = {k[len(root):]: s for k, s in keys}
        want = [k for k in size if k.rsplit("/", 1)[-1] in (".command.run", ".command.trace", ".exitcode", ".fusion.symlinks")]
        text = dict(zip(want, ex.map(lambda k: get(BUCKET[b] + quote(root + k)).content.decode("utf-8", "replace"), want)))
        ext = sorted({s for k, t in text.items() if k.endswith(".command.run") for s, _ in SRC.findall(t) if not re.match(re.escape(f"/fusion/s3/{b}/{root}") + r"[0-9a-f]{2}/[0-9a-f]{30}/", s)})
        def one(p):
            bk, k = p[len("/fusion/s3/"):].split("/", 1); k = k.rstrip("/")
            return [(a, s) for a, s in ls(bk, k) if a == k or a.startswith(k + "/")]
        external = dict(zip(ext, ex.map(one, ext)))
    return dict(root=root, size=size, text=text, external=external)


class Remote(io.RawIOBase):
    """Read a remote zip through HTTP range requests."""
    def __init__(s, u, n): s.u, s.n, s.p, s.c = u, n, 0, {}
    def seekable(s): return True
    def readable(s): return True
    def tell(s): return s.p
    def seek(s, o, w=0): s.p = o if w == 0 else s.p + o if w == 1 else s.n + o; return s.p
    def read(s, k=-1):
        k = s.n - s.p if k < 0 else min(k, s.n - s.p); B = 1 << 20; out = b""
        while k > 0:
            b = s.p // B
            if b not in s.c:
                r = S.get(s.u, headers={"Range": f"bytes={b*B}-{min(s.n, (b+1)*B)-1}"}, timeout=90); r.raise_for_status(); s.c[b] = r.content
            x = s.c[b][s.p - b * B:][:k]; out += x; s.p += len(x); k -= len(x)
        return out


def zen(rec):
    f = max((f for f in get("https://zenodo.org/api/records/" + rec).json()["files"] if f["key"].endswith(".zip")), key=lambda f: f["size"])
    return zipfile.ZipFile(Remote(f["links"]["self"], f["size"]))


def cwlprov(app, c):
    z = zen(c["record"]); p = [n for n in z.namelist() if n.endswith("primary.cwlprov.json")][0]
    return dict(size={i.filename.rsplit("/", 1)[-1]: i.file_size for i in z.infolist() if "/data/" in i.filename and not i.is_dir()}, prov=json.loads(z.read(p)))


def rocrate(app, c):
    z = zen(c["record"]); return dict(size={i.filename: i.file_size for i in z.infolist() if not i.is_dir()}, crate=json.loads(z.read("ro-crate-metadata.json")))


def sebs(app, c):
    z = zen(c["record"]); R = "ReplicationPackage-SeBS-Flow/"; D = R + "sebs-flow-implementation/benchmarks-data/600.workflows/650.vid/"
    static = [z.getinfo(D + f).file_size for f in ("frozen_inference_graph.pb", "faster_rcnn_resnet50_coco_2018_01_28.pbtxt")]
    return dict(csv=z.read(R + "sebs-flow-artifact/perf-cost/" + c["file"]).decode(), static=static)


def taskvine(app, c):
    z = zen(c["record"]); n = {i.filename.split("/", 1)[1]: i for i in z.infolist()}
    keep = re.compile(r"cache-update|Receiving buffer"); txt = lambda f: z.read(n[c["logs"] + f]).decode("utf-8", "replace")
    return dict(taskgraph=txt("taskgraph"), transactions=[l for l in txt("transactions").splitlines() if " TASK " in l or " CACHE_UPDATE " in l], debug=[l.split("vine: ", 1)[-1] for l in txt("debug").splitlines() if keep.search(l)])


if __name__ == "__main__":
    A = json.load(open(Path(__file__).with_name("apps.json"))); A = {**A["confirmation"], **A["sensitivity_only"]}
    raw = Path(sys.argv[1]); raw.mkdir(parents=True, exist_ok=True)
    for a in sys.argv[2:] or A:
        if (raw / f"{a}.json.gz").exists(): print(a, "cached", flush=True); continue
        c = A.get(a) or json.loads(re.sub(r"^[^=]*=", "", a)); a = a.split("=")[0]
        d = globals()[c["kind"]](a, c)
        with gzip.open(raw / f"{a}.json.gz", "wt", encoding="utf-8") as f: json.dump(d, f)
        print(a, "stored", flush=True)
