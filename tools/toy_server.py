"""
A toy microapi server: one tiny flat-tax model, held in memory, standard library only.

It exists so the conformance tests have something to run against, and as a short worked
example for implementers. It is not a model of anything.

    python tools/toy_server.py [--port 8080]
    pytest conformance --server http://localhost:8080 --runs
"""

import argparse
import copy
import json
import re
import threading
import time
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from canonical_id import content_id

SPEC_VERSION = "0.2.0"
MODEL, EDITION = "toy", "flat-tax-1"
VERSIONS = {"code": "toy 1.0", "data": "ten-households"}

INCOMES = [5000, 9000, 12000, 18000, 25000, 31000, 42000, 60000, 85000, 150000]

DESCRIPTIONS = {
    "tax": {
        "subsystem": "tax", "role": "system",
        "text": {"label": "Flat tax", "help": "A single rate above an allowance, plus a **basic income**."},
        "items": [
            {"kind": "parameter", "key": "rate", "type": "number", "text": {"label": "Tax rate"},
             "edit": {"min": 0, "max": 100, "unit": "%", "precision": 1}, "default": 20.0},
            {"kind": "parameter", "key": "allowance", "type": "number", "text": {"label": "Allowance"},
             "edit": {"min": 0, "unit": "£", "period": "year", "precision": 0}, "default": 12000.0},
            {"kind": "subsystem", "key": "basic_income", "text": {"label": "Basic income"},
             "items": [
                 {"kind": "parameter", "key": "amount", "type": "number", "text": {"label": "Amount"},
                  "edit": {"min": 0, "unit": "£", "period": "year", "precision": 0}, "default": 0.0}]},
        ],
    },
    "tax.basic_income": {
        "subsystem": "tax.basic_income", "role": "system", "text": {"label": "Basic income"},
        "items": [
            {"kind": "parameter", "key": "amount", "type": "number", "text": {"label": "Amount"},
             "edit": {"min": 0, "unit": "£", "period": "year", "precision": 0}, "default": 0.0}],
    },
    "run": {
        "subsystem": "run", "role": "settings", "text": {"label": "Run settings"},
        "items": [
            {"kind": "parameter", "key": "households", "type": "integer", "text": {"label": "Households to run"},
             "edit": {"min": 1, "max": len(INCOMES)}, "default": len(INCOMES)}],
    },
}
TREE = {"tax": ["tax.basic_income"], "tax.basic_income": [], "run": []}
TOP = ["tax", "run"]

OUTPUTS = [
    {"item": "revenue", "formats": ["json", "csv"], "kind": "table", "scenarios": "one",
     "text": {"label": "Revenue", "description": "Tax raised less basic income paid."}},
    {"item": "gains", "formats": ["json"], "kind": "table", "scenarios": "pair",
     "text": {"label": "Gains by household"}},
]

# ------------------------------------------------------------------ state

LOCK = threading.Lock()
SETS = {}    # id -> stored set
NAMES = {}   # (path, name) -> id
RUNS = {}    # id -> run


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Problem(Exception):
    def __init__(self, status, title, detail=None, errors=None):
        super().__init__(title)
        self.status, self.title, self.detail, self.errors = status, title, detail, errors


def node_items(path):
    return DESCRIPTIONS[path]["items"]


def check_values(items, values, prefix=""):
    """Every problem with `values` against `items`; also fills defaults. Returns (values, filled, errors)."""
    out, filled, errors = {}, [], []
    known = set()
    for it in items:
        key = it["key"]
        known.add(key)
        if it["kind"] == "subsystem":
            sub, f, e = check_values(it["items"], values.get(key, {}), prefix + key + ".")
            out[key], filled, errors = sub, filled + f, errors + e
            continue
        if key not in values:
            out[key] = it["default"]
            filled.append(prefix + key)
            continue
        v = values[key]
        if it["type"] == "integer":
            ok = isinstance(v, int) and not isinstance(v, bool)
        else:
            ok = isinstance(v, (int, float)) and not isinstance(v, bool)
        if not ok:
            errors.append({"key": prefix + key, "message": f"must be a{'n integer' if it['type'] == 'integer' else ' number'}"})
            continue
        edit = it.get("edit", {})
        if "min" in edit and v < edit["min"]:
            errors.append({"key": prefix + key, "message": f"must be at least {edit['min']}"})
        if "max" in edit and v > edit["max"]:
            errors.append({"key": prefix + key, "message": f"must be at most {edit['max']}"})
        out[key] = float(v) if it["type"] == "number" else v
    for key in values:
        if key not in known:
            errors.append({"key": prefix + key, "message": "unknown parameter"})
    return out, filled, errors


def resolve_set(path, ref):
    if (path, ref) in NAMES:
        return SETS[NAMES[(path, ref)]]
    s = SETS.get(ref)
    if s is None or s["subsystem"] != path:
        raise Problem(404, "No such set", f"{ref} isn't a set of {path}")
    return s


def store_set(path, body):
    if not isinstance(body, dict) or not isinstance(body.get("values"), dict):
        raise Problem(400, "Malformed request", "expected {\"values\": {...}}")
    values, filled, errors = check_values(node_items(path), body["values"])
    if errors:
        raise Problem(422, "Invalid parameters", errors=errors)
    sid = str(content_id("parameter-set", {"model": MODEL, "edition": EDITION, "subsystem": path, "values": values}))
    with LOCK:
        existed = sid in SETS
        if not existed:
            SETS[sid] = {"id": sid, "subsystem": path, "values": values, **{k: body[k] for k in ("text", "dates") if k in body}}
    out = copy.deepcopy(SETS[sid])
    if filled:
        out["filled"] = filled
    return (200 if existed else 201), out


def with_part(whole, path, part):
    """`whole` (the tax subsystem's values) with the node at `path` replaced by `part`."""
    whole = copy.deepcopy(whole)
    if path == "tax":
        return copy.deepcopy(part)
    whole["basic_income"] = copy.deepcopy(part)
    return whole


def compute(tax, households):
    rate, allowance, bi = tax["rate"] / 100, tax["allowance"], tax["basic_income"]["amount"]
    return [max(0.0, y - allowance) * rate - bi for y in INCOMES[:households]]


def execute(run_id):
    run = RUNS[run_id]
    run["status"], run["started"] = "running", now()
    run["progress"] = {"phase": "running households", "fraction_done": 0.0}
    time.sleep(0.5)
    req = run["request"]
    households = SETS[req["settings"]["run"]]["values"]["households"]
    results = []
    for sc in req["scenarios"]:
        tax = copy.deepcopy(DEFAULT_TAX)
        if "base" in sc:
            tax = copy.deepcopy(SETS[sc["base"]]["values"])
        for path in sorted(sc["system"], key=len):
            tax = with_part(tax, path, SETS[sc["system"][path]]["values"])
        results.append(compute(tax, households))
    run["results"] = results
    run["status"], run["finished"] = "succeeded", now()
    run["progress"] = {"phase": "done", "fraction_done": 1.0}


def pairs_for(req):
    n = len(req["scenarios"])
    c = req["compare"]
    if c == "first":
        return [[0, i] for i in range(1, n)]
    if c == "previous":
        return [[i - 1, i] for i in range(1, n)]
    return c


def submit_run(body):
    if not isinstance(body, dict) or not isinstance(body.get("scenarios"), list) or not body["scenarios"]:
        raise Problem(400, "Malformed request", "expected {\"scenarios\": [...]}")
    errors, scenarios = [], []
    for i, sc in enumerate(body["scenarios"]):
        out = {"label": sc.get("label", f"Scenario {i + 1}"), "system": {}}
        if "base" in sc:
            out["base"] = resolve_set("tax", sc["base"])["id"]
        paths = list(sc.get("system", {}))
        for p in paths:
            if p not in DESCRIPTIONS or DESCRIPTIONS[p]["role"] != "system":
                errors.append({"key": f"scenarios.{i}.system.{p}", "message": "not a system subsystem"})
                continue
            if any(q != p and (q.startswith(p + ".") or p.startswith(q + ".")) for q in paths):
                errors.append({"key": f"scenarios.{i}.system.{p}", "message": "overlaps another page"})
            out["system"][p] = resolve_set(p, sc["system"][p])["id"]
        scenarios.append(out)
    settings = {"run": resolve_set("run", body.get("settings", {}).get("run", "default"))["id"]}
    compare = body.get("compare", "first")
    if isinstance(compare, list):
        for pr in compare:
            if not all(0 <= x < len(scenarios) for x in pr):
                errors.append({"key": "compare", "message": f"no such scenario in pair {pr}"})
    names = {o["item"] for o in OUTPUTS}
    outputs = sorted(body.get("outputs") or names)
    for o in outputs:
        if o not in names:
            errors.append({"key": "outputs", "message": f"no such output {o}"})
    if errors:
        raise Problem(422, "Invalid run", errors=errors)
    req = {"scenarios": scenarios, "settings": settings, "compare": compare, "outputs": outputs}
    rid = str(content_id("run", {"model": MODEL, "edition": EDITION, "versions": VERSIONS, **req}))
    with LOCK:
        if rid in RUNS:
            return 200, public(RUNS[rid])
        RUNS[rid] = {"id": rid, "model": MODEL, "edition": EDITION, "status": "pending", "request": req,
                     "versions": VERSIONS, "created": now(), "started": None, "finished": None, "error": None,
                     "progress": {"phase": "queued"}}
    threading.Thread(target=execute, args=(rid,), daemon=True).start()
    return 202, public(RUNS[rid])


def public(run):
    return {k: copy.deepcopy(v) for k, v in run.items() if k != "results"}


def output(run, item, fmt, q):
    if run["status"] != "succeeded":
        raise Problem(409, "Run not finished")
    if item not in run["request"]["outputs"]:
        raise Problem(404, "No such output for this run")
    res = run["results"]
    if item == "revenue":
        i = int(q.get("scenario", ["0"])[0])
        if not 0 <= i < len(res):
            raise Problem(404, "No such scenario")
        rows = [{"household": h, "net_tax": t} for h, t in enumerate(res[i])]
        if fmt == "csv":
            return "text/csv", "household,net_tax\n" + "".join(f"{r['household']},{r['net_tax']}\n" for r in rows)
        return "application/json", {"scenario": i, "total": sum(res[i]), "rows": rows}
    if fmt != "json":
        raise Problem(404, "No such format")
    pairs = pairs_for(run["request"])
    if not pairs:
        raise Problem(404, "This run has no comparisons")
    pair = [int(x) for x in q["pair"][0].split(",")] if "pair" in q else pairs[0]
    if pair not in pairs:
        raise Problem(404, "No such pair")
    a, b = pair
    return "application/json", {"pair": pair, "gains": [ta - tb for ta, tb in zip(res[a], res[b])]}


# ------------------------------------------------------------------ named sets

def _seed():
    for path in DESCRIPTIONS:
        _, s = store_set(path, {"values": {}})
        NAMES[(path, "default")] = s["id"]
        SETS[s["id"]]["name"] = "default"
        SETS[s["id"]]["text"] = {"label": "Defaults"}


_seed()
DEFAULT_TAX = SETS[NAMES[("tax", "default")]]["values"]

# ------------------------------------------------------------------ HTTP

PREFIX = rf"/models/{MODEL}/editions/{EDITION}"
PATH = r"([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)"


def node(path):
    if path not in DESCRIPTIONS:
        raise Problem(404, "No such subsystem", path)
    return path


def summary(path):
    d = DESCRIPTIONS[path]
    return {"subsystem": path, "role": d["role"], "text": d["text"], "has_children": bool(TREE[path])}


def route(method, path, q, body):
    if method == "GET" and path == "/models":
        return 200, {"items": [MODEL_DOC], "next_cursor": None}
    if method == "GET" and path == f"/models/{MODEL}":
        return 200, MODEL_DOC
    if not path.startswith(PREFIX):
        raise Problem(404, "Not found", path)
    rest = path[len(PREFIX):]
    m = None

    def match(pattern):
        nonlocal m
        m = re.fullmatch(pattern, rest)
        return m

    if method == "GET" and rest == "":
        return 200, {"model": MODEL, "edition": EDITION, "spec_version": SPEC_VERSION, "versions": VERSIONS,
                     "text": {"label": "Toy flat tax"}, "subsystems": [summary(p) for p in TOP],
                     "scenarios": {"min": 1, "max": 5, "base_required": False, "base_subsystem": "tax"},
                     "capabilities": ["progress", "changes", "named_sets"]}
    if method == "GET" and rest == "/subsystems":
        return 200, {"items": [summary(p) for p in TOP]}
    if method == "GET" and match(rf"/subsystems/{PATH}"):
        p = node(m[1])
        d = DESCRIPTIONS[p]
        return 200, {"subsystem": p, "role": d["role"], "text": d["text"], "children": [summary(c) for c in TREE[p]]}
    if method == "GET" and match(rf"/subsystems/{PATH}/description"):
        return 200, DESCRIPTIONS[node(m[1])]
    if match(rf"/subsystems/{PATH}/sets"):
        p = node(m[1])
        if method == "GET":
            items = [{k: s[k] for k in ("id", "name", "subsystem", "text") if k in s}
                     for (pp, _), sid in NAMES.items() if pp == p for s in [SETS[sid]]]
            return 200, {"items": items, "next_cursor": None}
        if method == "POST":
            return store_set(p, body)
    if method == "GET" and match(rf"/subsystems/{PATH}/sets/([^/]+)"):
        return 200, resolve_set(node(m[1]), m[2])
    if method == "GET" and match(rf"/subsystems/{PATH}/sets/([^/]+)/changes"):
        p = node(m[1])
        a, b = resolve_set(p, m[2]), resolve_set(p, q.get("against", [""])[0])
        changes = []

        def diff(x, y, prefix=""):
            for k in x:
                if isinstance(x[k], dict):
                    diff(x[k], y[k], prefix + k + ".")
                elif x[k] != y[k]:
                    changes.append({"key": prefix + k, "from": y[k], "to": x[k]})
        diff(a["values"], b["values"])
        return 200, {"set": a["id"], "against": b["id"], "changes": changes}
    if method == "POST" and match(rf"/subsystems/{PATH}/validate"):
        p = node(m[1])
        if not isinstance(body, dict) or not isinstance(body.get("values"), dict):
            raise Problem(400, "Malformed request")
        _, _, errors = check_values(node_items(p), body["values"])
        if errors:
            raise Problem(422, "Invalid parameters", errors=errors)
        return 204, None
    if method == "GET" and rest == "/outputs":
        return 200, {"items": OUTPUTS}
    if method == "POST" and rest == "/runs":
        return submit_run(body)
    if match(r"/runs/([0-9a-f-]+)(/outputs(?:/([A-Za-z0-9_.-]+))?)?"):
        run = RUNS.get(m[1])
        if run is None:
            raise Problem(404, "No such run")
        if method == "GET" and m[2] is None:
            return 200, public(run)
        if method == "GET" and m[3] is None:
            if run["status"] != "succeeded":
                raise Problem(409, "Run not finished")
            return 200, {"items": [o for o in OUTPUTS if o["item"] in run["request"]["outputs"]]}
        if method == "GET":
            item = next((o for o in OUTPUTS if o["item"] == m[3]), None)
            if item is None:
                raise Problem(404, "No such output")
            fmt = q.get("format", [item["formats"][0]])[0]
            if fmt not in item["formats"]:
                raise Problem(404, "No such format")
            return ("raw",) + output(run, m[3], fmt, q)
    raise Problem(404, "Not found", path)


MODEL_DOC = {"model": MODEL, "kind": "microsimulation", "text": {"label": "Toy flat tax model"},
             "editions": [{"edition": EDITION, "text": {"label": "Flat tax, version 1"}}]}


class Handler(BaseHTTPRequestHandler):
    server_version = "microapi-toy/1"

    def _send(self, status, ctype, payload, headers=None):
        data = payload if isinstance(payload, bytes) else payload.encode("utf-8")
        self.send_response(status)
        if status != 204:
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if status != 204:
            self.wfile.write(data)

    def _handle(self, method):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        try:
            body = None
            if method == "POST":
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n) if n else b""
                try:
                    body = json.loads(raw) if raw else None
                except ValueError:
                    raise Problem(400, "Malformed JSON") from None
            result = route(method, url.path, q, body)
            if result[0] == "raw":
                _, ctype, payload = result
                text = payload if isinstance(payload, str) else json.dumps(payload)
                return self._send(200, ctype, text)
            status, payload = result
            headers = {}
            if isinstance(payload, dict) and payload.get("status") in ("pending", "running"):
                headers["Retry-After"] = "1"
            self._send(status, "application/json", "" if payload is None else json.dumps(payload), headers)
        except Problem as p:
            doc = {"type": "about:blank", "title": p.title, "status": p.status}
            if p.detail:
                doc["detail"] = p.detail
            if p.errors:
                doc["errors"] = p.errors
            self._send(p.status, "application/problem+json", json.dumps(doc))

    def do_GET(self):  # noqa: N802
        self._handle("GET")

    def do_POST(self):  # noqa: N802
        self._handle("POST")

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)
    port = ap.parse_args().port
    print(f"toy microapi server on http://localhost:{port}")
    ThreadingHTTPServer(("localhost", port), Handler).serve_forever()
