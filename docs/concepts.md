# Concepts

## Model

A model is a program that simulates something, e.g. ScotBen, a tax-benefit microsimulation
model. A server may host several models. Each has an id (`scotben`), an optional `kind`
(`microsimulation`, `macro`, …) and one or more editions.

## Edition

An edition is a packaging of a model for some purpose, e.g. `simple-2026a` or
`basic-income-2026a`. It says:

* which **subsystems** it uses;
* which **outputs** it can produce;
* how many **scenarios** a run may have, whether each needs a base set, and which subsystem's
  sets serve as bases (`base_subsystem`);
* the model's current **code and data versions**. Every run records the versions it actually
  used;
* which optional **capabilities** the server offers (`progress`, `cancel`, `bundle`,
  `changes`, `named_sets`).

## Subsystem

A subsystem is a page of parameters, such as income tax or run settings. Subsystems form a
**tree** that follows the model's own structure.

* In ScotBen, `lmt` (legacy means-tested benefits) has children such as `lmt.premia`. A
  subsystem is named by its dotted path.
* **Any node can be used as a page.** A set stored at a node holds that node's values and
  all of its children's values.
* A model with a flat list of subsystems is simply a one-level tree.

Each subsystem has a **role**:

* **`system`:** policy parameters, such as tax rates and benefit levels. There is one set
  per scenario.
* **`settings`:** how a run is done, such as sample size, weighting and uprating. There is
  one set per run, and it applies to every scenario in the run.

Some models have no settings. Others, such as some climate or transport models, may have
only settings.

A subsystem's origin is either `model` or `curated`:

* `model` subsystems mirror the model's own structures.
* `curated` subsystems are hand-made pages, such as ScotBen's `SimpleParams`. They gather
  fields from several model subsystems, and the server maps them back. Each field lists the
  model paths it sets in `maps_to`.

## Description and values

These are kept apart:

* **A description** says what a subsystem's values look like: labels, help, types, limits,
  units, rules between fields, and optional defaults. It holds no values, apart from the
  defaults. Descriptions rarely change, so they can be served from static files. See
  [description-format.md](description-format.md).
* **A parameter set** is a complete set of values for one subsystem.
  * **Sets are immutable.** A stored set never changes. Changing a value means storing a
    new set, which gets a new id.
  * **A set's id comes from its content** ([conventions.md](conventions.md#ids)). Identical
    content gets the same id on any server.
  * **Named sets** are sets the server offers, such as `scotland-2026-27`, `ruk-2026-27` or a
    party's manifesto. A model need not offer any.

**Clients always send complete sets, never differences.** This keeps clients simple, and
both ends can use ordinary JSON-to-object conversion. Pages are kept small enough for this to
be cheap. When a client needs to show what differs between two sets, the server works it out
(`…/sets/{set}/changes?against=…`).

## Scenario

A scenario is one version of the policy being modelled. It's made of:

* a **label**;
* an optional **base**: a set of the edition's **base subsystem**, giving the whole system.
  For ScotBen that's the `TaxBenefitSystem` subsystem, and its named sets, such as
  `scotland-2026-27`, are the bases. The edition names its base subsystem in
  `scenarios.base_subsystem`;
* any number of **pages** (`system` sets), each replacing the matching part of the base.

Two pages in one scenario that overlap are refused, e.g. `lmt` and `lmt.premia`, or a
curated page and a model page that set the same field.

A model need not have a base system at all. Its pages may make up the whole system, or the
model may not work by comparing reforms.

## Run

A run is one execution of one or more scenarios, with one set of settings.

* **Comparisons are optional.** A run with one scenario is valid. With several scenarios,
  `compare` chooses which are compared:
  * **`first`** (the default) compares each scenario with the first;
  * **`previous`** compares each with the one before it. This gives a cumulative
    decomposition, as in IFS's "Ten years of Mrs Thatcher", where each stage of reform is
    compared with the stage before;
  * **explicit pairs**, e.g. `[[0, 2], [1, 2]]`, cover any other case.
* **A run's id comes from its resolved content.** That covers its scenarios, settings,
  comparison and outputs, and the model's code and data versions. So:
  * submitting the same run twice returns the first one;
  * a new version of the model gives a new run, rather than a stale cached one.
* **Status** is one of `pending`, `running`, `succeeded`, `failed` or `cancelled`.
  * Servers that declare the `progress` capability also report a phase, a fraction done,
    and progress for each thread.
  * A failure carries a short message that is safe to show. The details stay in the
    server's logs.

## Output

An edition's **output catalogue** lists everything it can produce: tables, charts, text,
headline figures, datasets and bundles. Each item gives:

* its formats;
* whether it covers one scenario, a compared pair, or the whole run;
* what the run must have done to produce it (`needs`);
* related variants, such as thumbnails;
* optionally, a JSON Schema for its data;
* optionally, `conforms_to`, naming a published definition. Two models' items that name the
  same definition can be compared side by side.

The catalogue describes itself, so a macro model and a tax-benefit model can sit behind the
same front end without sharing any fixed set of outputs.
