# Conformance tests

These tests check a running server against the spec over HTTP, so they work for a server written
in any language.

## Setting up

```sh
python -m venv .venv
.venv/bin/pip install -r tools/requirements.txt
```

## Running

From the repository root:

```sh
.venv/bin/pytest conformance --server http://localhost:8080 --model scotben --edition simple-2026a
```

* Without `--server`, every test is skipped.
* `--model` and `--edition` default to the first the server lists.
* `--api-key KEY` sends `Authorization: Bearer KEY`.
* `--runs` also submits real runs and waits for them, up to `--run-timeout` seconds (600 by
  default). These tests are slow.

## What is tested

* **`test_core.py`** covers what every server must do:
  * models and editions;
  * the subsystem tree and every description, each checked against the schemas;
  * storing, reading back and validating parameter sets, including that **each set's id is its
    content id** (`docs/conventions.md`);
  * error responses (`application/problem+json`, 400, 404, 422 with every error listed);
  * the output catalogue;
  * with `--runs`, a run from submission to output, and that an identical run isn't repeated.
* **`test_capabilities.py`** covers optional features. Each test runs only if the edition
  declares that capability.

Some tests need a subsystem whose description gives a default for every parameter. If there
is none, those tests are skipped and the output says so.

## Id test vectors

`vectors/ids.json` gives inputs, their canonical JSON and the ids they must produce. Check an
implementation of the id rules in another language against them. `tools/canonical_id.py`
generates them; don't edit them by hand.
