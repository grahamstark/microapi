# microapi

microapi is a language-neutral HTTP API for running microsimulation models, and other economic
models, over the web. A client can use it to:

* find out what a model offers;
* build forms for its parameters;
* submit runs of one or more scenarios, and follow their progress;
* fetch the outputs.

This lets different front ends, and "mashups" of several models, work with any engine that
implements it.

**Status: draft, version 0.2.0.** Anything may change until a second engine implements the spec.

## Five-minute tour

The examples below use a ScotBen server. `…/` stands for `/models/scotben/editions/simple-2026a`.

1. **See what's there.** Request `GET /models`, then the edition, `GET …/`. The edition lists:
   * its top-level subsystems, which are pages of parameters, each with a role: `system` or
     `settings`;
   * how many scenarios a run may have;
   * the model's code and data versions;
   * optional capabilities.
2. **Build a form.** `GET …/subsystems/it/description` returns, for each parameter:
   * labels and help;
   * the type, limits and unit;
   * any rules between fields;
   * an optional default.

   A client can build its form from this alone.
3. **Start from a named set.** `GET …/subsystems/it/sets` lists the sets the server offers,
   such as `scotland-2026-27`. `GET …/subsystems/it/sets/scotland-2026-27` returns that set's
   values.
4. **Store a reform.** The user edits the form, and the client posts the **complete** page,
   `POST …/subsystems/it/sets` with `{"values": {…}}`. The reply is either:
   * the stored set, with an id that comes from its content; or
   * 422, listing every invalid field.
5. **Run it.** The client posts `POST …/runs`:
   ```json
   { "scenarios": [ { "label": "Current law", "base": "scotland-2026-27" },
                    { "label": "Reform", "base": "scotland-2026-27", "system": { "it": "<set id>" } } ] }
   ```
   The reply is a run. If the same run has been done before, the server returns it at once.
6. **Follow it.** Poll `GET …/runs/{id}` for the status and progress, until it's `succeeded`.
7. **Get the outputs.** `GET …/outputs` is the catalogue of what the edition can produce.
   Fetch one output with `GET …/runs/{id}/outputs/dec_gl?format=html`.

## Contents

| Document | What it covers |
|---|---|
| [concepts.md](concepts.md) | Models, editions, subsystems, sets, scenarios, runs and outputs |
| [conventions.md](conventions.md) | Ids, errors, paging, periods and units, Markdown, versioning |
| [description-format.md](description-format.md) | The subsystem description format, field by field |
| [implementers-guide.md](implementers-guide.md) | How to put a model behind microapi, smallest first |
| [adapters/policyengine.md](adapters/policyengine.md) | The planned adapter that puts PolicyEngine behind microapi |
| [`../spec/openapi.yaml`](../spec/openapi.yaml) | The routes, in OpenAPI 3.1 |
| [`../spec/schemas/`](../spec/schemas/) | The objects, in JSON Schema 2020-12 |
| [`../conformance/`](../conformance/) | Tests that check any server against the spec |
