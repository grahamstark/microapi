"""
Fixtures and options for the microapi conformance tests.

    pytest conformance --server http://localhost:8080 --model scotben --edition simple-2026a

Without --server every test is skipped. Add --runs to submit real runs (slow).
"""

import json
import sys
from pathlib import Path

import pytest
import requests
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))


def pytest_addoption(parser):
    g = parser.getgroup("microapi")
    g.addoption("--server", help="Base URL of the server under test, e.g. http://localhost:8080")
    g.addoption("--model", help="Model to test (default: the first the server lists)")
    g.addoption("--edition", help="Edition to test (default: the model's first)")
    g.addoption("--api-key", help="Bearer key, if the server needs one")
    g.addoption("--runs", action="store_true", help="Also submit runs and wait for them")
    g.addoption("--run-timeout", type=float, default=600.0, help="Seconds to wait for a run")


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--server"):
        skip = pytest.mark.skip(reason="no --server given")
        for item in items:
            item.add_marker(skip)
    elif not config.getoption("--runs"):
        skip = pytest.mark.skip(reason="needs --runs")
        for item in items:
            if "runs" in item.keywords:
                item.add_marker(skip)


def pytest_configure(config):
    config.addinivalue_line("markers", "runs: submits real runs (enable with --runs)")
    config.addinivalue_line("markers", "capability(name): needs the edition to declare this capability")


class Client:
    def __init__(self, base, key=None):
        self.base = base.rstrip("/")
        self.s = requests.Session()
        self.s.headers["Accept"] = "application/json"
        if key:
            self.s.headers["Authorization"] = f"Bearer {key}"

    def get(self, path, **kw):
        return self.s.get(self.base + path, timeout=60, **kw)

    def post(self, path, body=None, **kw):
        return self.s.post(self.base + path, json=body, timeout=60, **kw)


@pytest.fixture(scope="session")
def client(pytestconfig):
    return Client(pytestconfig.getoption("--server"), pytestconfig.getoption("--api-key"))


@pytest.fixture(scope="session")
def registry():
    schemas = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "spec" / "schemas").glob("*.json")}
    return Registry().with_resources((n, Resource.from_contents(s)) for n, s in schemas.items())


@pytest.fixture(scope="session")
def check(registry):
    """check(instance, "schema.json" [, "#/$defs/x"]) fails the test with every schema error."""
    def _check(instance, schema, pointer=""):
        v = Draft202012Validator({"$ref": schema + pointer}, registry=registry, format_checker=FormatChecker())
        errors = ["/" + "/".join(map(str, e.absolute_path)) + ": " + e.message for e in v.iter_errors(instance)]
        assert not errors, f"response doesn't match {schema}{pointer}:\n" + "\n".join(errors)
    return _check


@pytest.fixture(scope="session")
def target(client, pytestconfig):
    """(model, edition) under test."""
    model = pytestconfig.getoption("--model")
    edition = pytestconfig.getoption("--edition")
    if not model:
        model = client.get("/models").json()["items"][0]["model"]
    if not edition:
        edition = client.get(f"/models/{model}").json()["editions"][0]["edition"]
    return model, edition


@pytest.fixture(scope="session")
def ed(target):
    """URL prefix of the edition under test."""
    model, edition = target
    return f"/models/{model}/editions/{edition}"


@pytest.fixture(scope="session")
def edition_doc(client, ed):
    r = client.get(ed)
    assert r.status_code == 200
    return r.json()


def needs(edition_doc, capability):
    if capability not in edition_doc.get("capabilities", []):
        pytest.skip(f"edition doesn't declare capability {capability!r}")
