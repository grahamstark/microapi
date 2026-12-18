"""Core conformance: every server must pass these."""

import time

import pytest

from canonical_id import content_id
from helpers import defaults_from, is_problem


# ------------------------------------------------------------------ models

def test_models_list(client, check, target):
    r = client.get("/models")
    assert r.status_code == 200
    body = r.json()
    for m in body["items"]:
        check(m, "model.json")
    assert target[0] in [m["model"] for m in body["items"]]


def test_model(client, check, target):
    r = client.get(f"/models/{target[0]}")
    assert r.status_code == 200
    check(r.json(), "model.json")


def test_edition(edition_doc, check, target):
    check(edition_doc, "edition.json")
    assert (edition_doc["model"], edition_doc["edition"]) == target
    assert edition_doc["spec_version"].startswith("0.")
    assert edition_doc["scenarios"]["min"] <= edition_doc["scenarios"]["max"]


def test_unknown_model_is_problem_404(client, check):
    r = client.get("/models/no-such-model-xyzzy")
    assert is_problem(r, 404)
    check(r.json(), "problem.json")


# ------------------------------------------------------------------ subsystems

def test_subsystem_tree(client, check, ed, edition_doc):
    r = client.get(f"{ed}/subsystems")
    assert r.status_code == 200
    top = r.json()["items"]
    for s in top:
        check(s, "subsystem-node.json", "#/$defs/summary")
    assert [s["subsystem"] for s in top] == [s["subsystem"] for s in edition_doc["subsystems"]]


def all_nodes(client, ed):
    """Every node in the tree, breadth first."""
    queue = [s["subsystem"] for s in client.get(f"{ed}/subsystems").json()["items"]]
    seen = []
    while queue:
        path = queue.pop(0)
        node = client.get(f"{ed}/subsystems/{path}").json()
        seen.append(node)
        queue.extend(c["subsystem"] for c in node["children"])
    return seen


def test_every_node_and_description(client, check, ed):
    for node in all_nodes(client, ed):
        check(node, "subsystem-node.json")
        path = node["subsystem"]
        for c in node["children"]:
            assert c["subsystem"].startswith(path + "."), "children's paths extend their parent's"
        r = client.get(f"{ed}/subsystems/{path}/description")
        assert r.status_code == 200, path
        d = r.json()
        check(d, "description.json")
        assert d["subsystem"] == path
        assert d["role"] == node["role"]


def test_unknown_subsystem_404(client, ed):
    assert is_problem(client.get(f"{ed}/subsystems/no_such_subsystem_xyzzy"), 404)


# ------------------------------------------------------------------ parameter sets

@pytest.fixture(scope="module")
def defaults_case(client, ed):
    """(path, values) for the first subsystem whose description gives every default."""
    for node in all_nodes(client, ed):
        d = client.get(f"{ed}/subsystems/{node['subsystem']}/description").json()
        values = defaults_from(d)
        if values is not None:
            return node["subsystem"], node["role"], values
    pytest.skip("no subsystem has defaults for every parameter")


def test_store_set_and_read_back(client, check, ed, target, defaults_case):
    path, _, values = defaults_case
    r = client.post(f"{ed}/subsystems/{path}/sets", {"values": values})
    assert r.status_code in (200, 201), r.text
    stored = r.json()
    check(stored, "parameter-set.json")
    assert stored["subsystem"] == path

    # the id is the content id of exactly what was stored
    model, edition = target
    expected = content_id("parameter-set", {"model": model, "edition": edition,
                                            "subsystem": path, "values": stored["values"]})
    assert stored["id"] == str(expected)

    got = client.get(f"{ed}/subsystems/{path}/sets/{stored['id']}")
    assert got.status_code == 200
    assert got.json()["values"] == stored["values"]

    again = client.post(f"{ed}/subsystems/{path}/sets", {"values": values})
    assert again.status_code == 200, "storing identical content again returns the existing set with 200"
    assert again.json()["id"] == stored["id"]


def test_validate_accepts_defaults(client, ed, defaults_case):
    path, _, values = defaults_case
    assert client.post(f"{ed}/subsystems/{path}/validate", {"values": values}).status_code == 204


def test_unknown_key_is_422_with_errors(client, check, ed, defaults_case):
    path, _, values = defaults_case
    bad = dict(values, no_such_parameter_xyzzy=1)
    for url in (f"{ed}/subsystems/{path}/validate", f"{ed}/subsystems/{path}/sets"):
        r = client.post(url, {"values": bad})
        assert is_problem(r, 422), url
        body = r.json()
        check(body, "problem.json")
        assert any(e.get("key") == "no_such_parameter_xyzzy" for e in body.get("errors", []))


def test_malformed_body_is_400(client, ed, defaults_case):
    path = defaults_case[0]
    r = client.s.post(client.base + f"{ed}/subsystems/{path}/sets", data="{not json",
                      headers={"Content-Type": "application/json"}, timeout=60)
    assert is_problem(r, 400)


# ------------------------------------------------------------------ outputs

def test_output_catalogue(client, check, ed):
    r = client.get(f"{ed}/outputs")
    assert r.status_code == 200
    items = r.json()["items"]
    assert items, "an edition produces at least one output"
    names = set()
    for it in items:
        check(it, "output-item.json")
        names.add(it["item"])
    for it in items:
        for v in it.get("variants", []):
            assert v["item"] in names, f"variant {v['item']} of {it['item']} isn't in the catalogue"


# ------------------------------------------------------------------ runs

@pytest.mark.runs
def test_run_one_scenario(client, check, ed, edition_doc, defaults_case, pytestconfig):
    """A run of the edition's minimum number of scenarios, each the defaults page on the first base."""
    path, role, values = defaults_case
    limits = edition_doc["scenarios"]
    stored = client.post(f"{ed}/subsystems/{path}/sets", {"values": values}).json()
    base = None
    if limits.get("base_required"):
        base_path = limits.get("base_subsystem")
        assert base_path, "an edition that requires a base must name its base_subsystem"
        named = client.get(f"{ed}/subsystems/{base_path}/sets").json()["items"]
        assert named, "an edition that requires a base must offer at least one named base set"
        base = named[0].get("name", named[0]["id"])
    request = {"scenarios": []}
    for i in range(max(1, limits["min"])):
        scenario = {"label": f"scenario {i + 1}"}
        if base:
            scenario["base"] = base
        if role == "system" and path == limits.get("base_subsystem"):
            scenario["base"] = stored["id"]          # the defaults page is itself a base
        elif role == "system":
            scenario["system"] = {path: stored["id"]}
        request["scenarios"].append(scenario)
    if role == "settings":
        request["settings"] = {path: stored["id"]}

    r = client.post(f"{ed}/runs", request)
    assert r.status_code in (200, 202), r.text
    run = r.json()
    check(run, "run.json")

    deadline = time.time() + pytestconfig.getoption("--run-timeout")
    while run["status"] in ("pending", "running"):
        assert time.time() < deadline, "run didn't finish in time"
        time.sleep(float(r.headers.get("Retry-After", 2)))
        r = client.get(f"{ed}/runs/{run['id']}")
        assert r.status_code == 200
        run = r.json()
        check(run, "run.json")
    assert run["status"] == "succeeded", run.get("error")

    again = client.post(f"{ed}/runs", request)
    assert again.status_code == 200 and again.json()["id"] == run["id"], "identical runs are not repeated"

    outs = client.get(f"{ed}/runs/{run['id']}/outputs")
    assert outs.status_code == 200
    first = outs.json()["items"][0]
    o = client.get(f"{ed}/runs/{run['id']}/outputs/{first['item']}", params={"format": first["formats"][0]})
    assert o.status_code == 200
