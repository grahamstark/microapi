# microapi

A language-neutral HTTP API for running microsimulation models, and other economic models, over
the web.

**Status: draft 0.2.0.** Anything may change until a second engine implements the spec.

With microapi, a client can:

* find out what a model offers;
* build forms for its parameters from the model's own descriptions;
* submit runs of one or more scenarios, and follow their progress;
* fetch outputs from a catalogue that describes itself.

Front ends, and "mashups" of several models (micro and macro, for example), can then work with
any engine that implements the API.

Start with [docs/index.md](docs/index.md).

## What's here

| Path | What it holds |
|---|---|
| [`spec/openapi.yaml`](spec/openapi.yaml) | The routes, in OpenAPI 3.1. The paths are split into `spec/paths/` |
| [`spec/schemas/`](spec/schemas/) | The objects, in JSON Schema 2020-12 |
| [`spec/examples/`](spec/examples/) | Example requests and responses, checked against the schemas |
| [`docs/`](docs/) | Concepts, conventions, the description format, a guide for implementers, adapters |
| [`conformance/`](conformance/) | Tests that check any running server against the spec, and the id test vectors |
| [`tools/canonical_id.py`](tools/canonical_id.py) | Reference implementation of the content-derived ids |
| [`tools/toy_server.py`](tools/toy_server.py) | A toy server that passes the conformance tests, to use as a worked example |
| [`tools/check_examples.py`](tools/check_examples.py) | Checks the schemas, and checks the examples against them |

## Implementations

* **ScotBen** (Scottish tax-benefit model, Julia):
  [MicrosimAPIv1](https://github.com/grahamstark/MicrosimAPIV1). It currently serves the
  earlier v1 routes, and will move to this spec.
* **PolicyEngine adapter** (Python): planned. It will put PolicyEngine's API behind microapi.
  See [docs/adapters/policyengine.md](docs/adapters/policyengine.md).

## Working on the spec

```sh
python -m venv .venv && .venv/bin/pip install -r tools/requirements.txt
npx @redocly/cli lint spec/openapi.yaml          # lint the spec
.venv/bin/python tools/check_examples.py         # schemas and examples
.venv/bin/pytest tools                           # ids
(cd tools && ../.venv/bin/python toy_server.py &) && .venv/bin/pytest conformance --server http://localhost:8080 --runs
npx @redocly/cli preview-docs spec/openapi.yaml  # browse the spec
```

CI runs the same checks on every push.

## Licence

MIT, for the spec text as well as the code. See [LICENSE](LICENSE).
