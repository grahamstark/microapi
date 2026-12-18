# Conventions

## Requests and responses

* **Bodies are JSON in UTF-8.** Except for errors, a response body is the object itself, with
  no wrapper ("envelope") around it. The HTTP status code says whether the request worked.
* **Lists** come as `{"items": [...], "next_cursor": "..."}`. To get the next page, send
  `?cursor=` with that value. `next_cursor` is `null` or absent on the last page. Lists that
  can be long also take `?limit=`.
* **Status codes:**

  | Code | Meaning |
  |---|---|
  | 200 | OK. Also returned when storing a set or submitting a run that already exists |
  | 201 | A set was stored |
  | 202 | A run was queued |
  | 204 | Valid (from `…/validate`), with no body |
  | 400 | Malformed: not JSON, or the wrong shape |
  | 404 | No such model, edition, subsystem, set, run, output or format |
  | 409 | Conflicts with the current state, e.g. asking for the outputs of an unfinished run |
  | 422 | Well-formed, but breaks the description's limits or rules |
  | 429 | A rate or queue limit was reached. Retry after `Retry-After` seconds |

## Errors

Errors are RFC 9457 "problem details" (`spec/schemas/problem.json`), served as
`application/problem+json`:

```json
{ "type": "about:blank", "title": "Invalid parameters", "status": 422,
  "errors": [ { "key": "non_savings_thresholds", "rule": "increasing", "message": "must increase" },
              { "key": "non_savings_rates", "index": 5, "message": "must be at most 100" } ] }
```

* A 422 response lists **every** problem found, not just the first.
* A `key` is a dotted path within the submitted values. For an array, table or set, `index`
  says which element is wrong.
* `detail` and `message` must be safe to show to users. Stack traces and internal paths
  belong in the server's logs.

## Names and paths

* **Models and editions** match `^[a-z0-9][a-z0-9_.-]*$`.
* **Subsystem paths** are dotted names, e.g. `it` or `lmt.premia`. Each part matches
  `^[A-Za-z_][A-Za-z0-9_]*$`, so a model's own field names (Julia, Python, C, …) can be used
  as they are.
* **Names of named sets** match `^[a-z0-9][a-z0-9_.-]*$` and are never valid UUIDs, so they
  can't be confused with set ids.

## Ids

Parameter sets and runs have ids that come from their content:

```
id = UUIDv5( NAMESPACE, kind + "\n" + JCS(content) )
NAMESPACE = 60c7cb4f-89cd-4b03-8c9f-05b83d946797
kind      = "parameter-set" | "run"
JCS       = the JSON Canonicalization Scheme, RFC 8785
```

`tools/canonical_id.py` is the reference implementation. `conformance/vectors/ids.json` has
test vectors, which implementations in other languages should check themselves against. Most
languages have a JCS library.

### The content of a parameter set

```json
{ "model": "scotben", "edition": "simple-2026a", "subsystem": "it", "values": { … } }
```

`values` is the set as stored, after the server has:

1. **filled in defaults** for any keys the client left out;
2. **sorted the elements of `set`-typed values** by their UTF-16 code units, with duplicates
   removed. A set is unordered, so `["b", "a"]` and `["a", "b"]` must give the same id;
3. **written numbers as JSON numbers.** JCS writes `12570` and `12570.0` the same way, so
   integer-valued floats are not a problem.

A set's `name`, `text` and `dates` are **not** part of its content. Renaming a set or
changing its label doesn't change its id.

### The content of a run

```json
{ "model": "scotben", "edition": "simple-2026a",
  "versions": { "code": "…", "data": "…" },
  "scenarios": [ { "label": "…", "base": "<set id>", "system": { "<path>": "<set id>" } } ],
  "settings": { "<path>": "<set id>" },
  "compare": "first",
  "outputs": [ "…" ] }
```

This is the **resolved** request:

* every name of a named set is replaced by that set's id;
* `system` is present in every scenario, even when empty, and `base` appears only if given;
* `settings` names a set for **every** settings subsystem, with the server's defaults filled in;
* `compare` is filled in (`first` if it was left out);
* `outputs` is sorted. If the client left it out, it's every item the run will produce;
* `versions` is the code and data versions the run uses.

Scenario labels **are** part of the content, because they appear in the outputs (chart
legends, table headings).

## Periods and units

* **Amounts are exchanged in the period they're stored in**, given by `edit.period` in the
  description (`week`, `month` or `year`). The API never converts them.
  * For example, ScotBen stores thresholds as annual amounts and some benefits as weekly
    ones, and they are exchanged like that.
  * ScotBen converts everything to weekly amounts internally, after a run starts.
* **Percentages:** a rate stored as a percentage (`20`) has `unit: "%"`. A rate stored as a
  fraction (`0.2`) but shown as a percentage has `as_percent: true`, and the client converts
  for display only.
* **Dates** are ISO 8601: `2026-04-06`, and `2026-12-18T10:15:02Z` for timestamps.

## Text

* **Display text** (`label`, `short`, `description`, `help`) is either a plain string or a
  map of languages: `{"en": "Income Tax", "gd": "Cìs-teachd"}`.
* **`help` is CommonMark Markdown.**
  * Clients must render it with **raw HTML disabled**, or sanitise the HTML they produce,
    because Markdown can carry `<script>`.
  * Links in help text are fine.

## Extensions

* **Model-specific fields** start with `x-`, e.g. `x-julia-type` or `x-outputFileStartPos`.
  They're allowed on models, editions, descriptions, parameters, groups and output items.
  Clients ignore any they don't understand.
* **Fields outside the spec:** at a given spec version, servers must not add any field that
  the spec doesn't define and that doesn't start with `x-`.
  * The schemas are strict, so the conformance tests catch extra fields.
  * Clients should still **ignore fields they don't recognise**, so that a newer server
    doesn't break them.

## Polling and limits

* **Polling:** while a run is `pending` or `running`, `GET …/runs/{run}` includes a
  `Retry-After` header suggesting how long to wait before polling again.
* **Limits:** servers may limit requests or queued runs per address or per key. When a limit
  is reached, they answer `429` with `Retry-After`.

## Authentication

* **No user accounts.** Sets and runs are shared, and identified by their content, so there's
  no per-user state to protect.
* **API keys are optional.** A server may require a key, sent as
  `Authorization: Bearer <key>`, mainly so that it can apply limits per key.

## Versioning

* **The spec follows SemVer.**
  * While the version is 0.x, anything may change.
  * From 1.0, changes within a major version only add things.
* **Each edition reports the spec version its server implements**, in `spec_version`.
