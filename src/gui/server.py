"""Local service of the viewer. Serves the interface and places an uploaded paper.

An uploaded paper is placed in two steps. First by its text: the text is cut into passages, each passage is
embedded with the local embedding model, and the mean vector is compared with the analysed papers. Then, when
the `claude` command is installed, a language model lists what the paper has and lacks (read_paper.py), and each
lack is compared with the assets of the analysed papers, each asset with their needs. Only this second step
sends the text of the paper to a service; without the command nothing leaves this computer.

The viewer shows the tree of the SerVal papers (data_serval/) when it is there, else the random sample of
ORBilu papers (data_public/). Another set is shown by naming its folder, for example data.

Usage: python server.py [port] [data folder]     then open http://127.0.0.1:8765
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

import numpy as np

import read_paper

HERE = Path(__file__).parent
MODEL = "BAAI/bge-base-en-v1.5"
CHUNK_WORDS, MAX_CHUNKS = 180, 60
MAX_BYTES = 40 * 1024 * 1024
N_NEIGHBOURS, SHARPNESS = 6, 0.03
STATIC = {"/": ("static/index.html", "text/html"), "/app.js": ("static/app.js", "text/javascript"),
          "/style.css": ("static/style.css", "text/css")}

def _data_folder():
    """The papers the viewer shows: a folder named on the command line, else the tree of the SerVal papers
    (data_serval/), else the random sample (data_public/). The papers analysed on this computer only (data/) are
    shown when that folder is named."""
    if len(sys.argv) > 2:
        return HERE / sys.argv[2]
    return next(HERE / n for n in ("data_serval", "data_public") if (HERE / n / "tree.json").exists())


DATA = _data_folder()
V = dict(np.load(DATA / "vectors.npz", allow_pickle=False))
TREE = json.loads((DATA / "tree.json").read_text())
TITLE = {p["id"]: p["title"] for p in TREE["papers"]}
model, model_lock = None, threading.Lock()


def get_model():
    global model
    with model_lock:
        if model is None:
            from sentence_transformers import SentenceTransformer
            try:                                     # the stored copy of the embedding model, without any network access
                model = SentenceTransformer(MODEL, local_files_only=True)
            except Exception:                        # first start on a computer: download the model once (about 440 MB)
                print("Downloading the embedding model (once) ...", flush=True)
                model = SentenceTransformer(MODEL)
    return model


def extract_text(data):
    if data[:5] == b"%PDF-":
        tool = shutil.which("pdftotext") or "/opt/homebrew/bin/pdftotext"
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "upload.pdf"
            src.write_bytes(data)
            r = subprocess.run([tool, "-l", "60", str(src), "-"], capture_output=True, timeout=90)
            text = r.stdout.decode("utf-8", errors="ignore")
    else:
        text = data.decode("utf-8", errors="ignore")
    m = list(re.finditer(r"\n\s*(References|REFERENCES|Bibliography)\s*\n", text))
    if m and m[-1].start() > len(text) * 0.5:
        text = text[: m[-1].start()]
    return text[:120000]


def read_with_model(text):
    """The language model lists what the uploaded paper has and lacks (one model call). Each lack is then
    compared with the assets of the analysed papers, and each asset with their needs: the five closest papers
    of each kind are returned with the two texts and their closeness. None of these links is judged.
    Returns (None, [], []) when the command is not installed or the call fails."""
    try:
        prof = read_paper.read_paper(text)
    except Exception as e:
        print("the model could not read the upload:", e, flush=True)
        return None, [], []
    out = {}
    for name, mine, theirs in (("fills", "lacks", "has"), ("helps", "has", "lacks")):
        rows = []
        if prof[mine]:
            Q = get_model().encode(prof[mine], normalize_embeddings=True, show_progress_bar=False)
            S = Q @ V["items"].T                                   # my items against every item of the analysed papers
            S[:, V["item_kind"] != theirs] = -1
            best = {}
            for j in np.argsort(-S.max(axis=0))[:400]:
                pid = str(V["item_paper"][j])
                if pid not in best:
                    r = int(S[:, j].argmax())
                    best[pid] = {"paper": pid, "sim": round(float(S[r, j]), 3), "mine": prof[mine][r], "theirs": str(V["item_text"][j])}
                if len(best) == 5:
                    break
            rows = list(best.values())
        out[name] = rows
    return prof, out["fills"], out["helps"]


def place(text):
    words = text.split()
    passages = [" ".join(words[i:i + CHUNK_WORDS]) for i in range(0, len(words), CHUNK_WORDS)][:MAX_CHUNKS]
    C = get_model().encode(passages, normalize_embeddings=True, show_progress_bar=False)
    t = C.mean(axis=0)
    t /= np.linalg.norm(t)
    ids = V["paper_ids"]
    views = {}
    for v in ("lacks", "has", "all"):
        P = V["text"] if v == "all" else V[f"paper_{v}"]
        s = P @ t
        top = np.argsort(-s)[:N_NEIGHBOURS]
        w = np.exp((s[top] - s[top[0]]) / SHARPNESS)
        w /= w.sum()
        groups = V[f"group_{v}"]
        member = [0.0] * (int(groups.max()) + 1)
        for k, wk in zip(top, w):
            member[int(groups[k])] += float(wk)
        views[v] = {"group": int(np.argmax(member)), "member": [round(m, 3) for m in member],
                    "neighbours": [{"paper": str(ids[k]), "weight": round(float(wk), 3), "similarity": round(float(s[k]), 3)}
                                   for k, wk in zip(top, w)]}
    S = (V["items"] @ C.T).max(axis=1)
    closest = {}
    for kind in ("lacks", "has"):
        seen, rows = set(), []
        for i in np.argsort(-S):
            if V["item_kind"][i] != kind or str(V["item_paper"][i]) in seen:
                continue
            seen.add(str(V["item_paper"][i]))
            rows.append({"paper": str(V["item_paper"][i]), "title": TITLE[str(V["item_paper"][i])],
                         "text": str(V["item_text"][i]), "similarity": round(float(S[i]), 3)})
            if len(rows) == 5:
                break
        closest[kind] = rows
    skip = ("www.", "http", "doi", "available online", "©", "arxiv")          # publisher lines, not the title
    profile, fills, helps = read_with_model(text)
    first = next((l.strip() for l in text.splitlines()
                  if len(l.strip()) > 15 and not any(s in l.lower() for s in skip)), "")
    step = max(1, len(passages) // 8)                 # short pieces of the text, shown while the paper is drawn in
    snippets = [" ".join(q.split()[:9]) for q in passages[::step]][:8]
    return {"title_guess": first[:160], "passages": len(passages), "views": views, "closest": closest, "snippets": snippets,
            "profile": profile, "fills": fills, "helps": helps}


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, ctype="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/status":
            return self.send(200, {"model_ready": model is not None, "reader": read_paper.available(), "tree": len(TREE["papers"])})
        if path == "/data/tree.json":
            return self.send(200, (DATA / "tree.json").read_bytes(), "application/json")
        if path in STATIC:
            f, ctype = STATIC[path]
            return self.send(200, (HERE / f).read_bytes(), ctype)
        self.send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/api/upload":
            return self.send(404, {"error": "not found"})
        n = int(self.headers.get("Content-Length", 0))
        if n <= 0 or n > MAX_BYTES:
            return self.send(400, {"error": "The file is empty or larger than 40 MB."})
        data = self.rfile.read(n)
        name = Path(unquote(self.headers.get("X-Filename", "paper"))).name[:120]
        try:
            text = extract_text(data)
            if len(text.split()) < 150:
                return self.send(400, {"error": "No readable text was found in this file."})
            res = place(text)
            res["file"] = name
            self.send(200, res)
        except Exception as e:                       # report the cause to the interface
            self.send(500, {"error": f"The paper could not be placed: {e}"})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    threading.Thread(target=get_model, daemon=True).start()      # load the embedding model in advance
    print(f"Viewer at http://127.0.0.1:{port}  ({len(TREE['papers'])} papers from {DATA.name}/)", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
