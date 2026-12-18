# The description format

A description (`spec/schemas/description.json`) tells a client everything it needs to build a
form for one subsystem, and to check the form before sending it. The format draws on two
sources:

* the `@tags` annotations on ScotBen's `SimpleParams`;
* an older XML parameter format (`ParameterSystem`, `Parameter`, `Description` and
  `EditInfo`).

**Only `kind`, `key` and `type` are required for each parameter.** Everything else is
optional, and clients fall back on simple defaults. For example, the label defaults to the key
made readable: `uc_taper` becomes "Uc taper".

There's a complete example in [`../spec/examples/description-it.json`](../spec/examples/description-it.json).

## The top level

| Field | Meaning |
|---|---|
| `subsystem` | Dotted path, e.g. `it` or `lmt.premia` |
| `role` | `system` (one set per scenario) or `settings` (one set per run) |
| `origin` | `model` (the default) or `curated` |
| `text` | `label`, `short`, `description` and `help` ([conventions](conventions.md#text)) |
| `dates` | Any number of `{kind, date, note}`, e.g. `announced`, `in_force`, `abolished` |
| `enums` | Enum types, declared once and referred to by name |
| `items` | Parameters, groups and child subsystems, in display order |
| `rules` | Checks across fields (see below) |
| `x-…` | Anything private to the model |

## Items

Each item has a `kind`:

| Kind | What it is | Effect on the values |
|---|---|---|
| `parameter` | One value | `values[key]` |
| `group` | Several items shown together, e.g. a tax's rates and bands (`@tags`' `agroup`) | **None**: a group is only for display, and its items sit at the same level as the group's |
| `subsystem` | A child struct | Its values nest under `values[key]`. Its `items` may be left out, in which case the client fetches the child's own description |

## Parameters

| Field | Meaning | From |
|---|---|---|
| `key` | Field name | struct field, XML `instanceName` |
| `type` | `number`, `integer`, `boolean`, `string`, `date`, `enum`, `set`, `array`, `map` or `table` | XML `type` |
| `of` | Element type of an `array`, or value type of a `map` | |
| `enum` | Name of the enum type, for `enum` and `set` (and `array` or `map` of `enum`) | XML `enumTypeRef` |
| `keys` | For `map`: `{"enum": name}`, or `{"codes": [...], "text": {code: text}}` | e.g. council codes |
| `columns` | For `table`: the columns, each described like a parameter of a single-value type | rate-and-band schedules |
| `length` | For `array`, `set` and `table`: a fixed length, or `{min, max}` | XML `numVariables` |
| `text` | Display text | `@tags` `label`; XML `Description` (label, journalese, description) |
| `edit` | How the field is edited and shown (below) | `@tags`; XML `EditInfo` |
| `default` | Optional default value | |
| `maps_to` | For curated pages: the model paths this field sets | `map_simple_to_full!` |

### `edit`

| Field | Meaning | From |
|---|---|---|
| `min`, `max` | Limits, applying to each element for arrays, maps and tables | `@tags`; `EditInfo` |
| `precision` | Decimal places to show | `prec` |
| `unit` | Display unit: `%`, `£`, `years`, … | `unit` |
| `period` | `day`, `week`, `month` or `year`, for amounts | ScotBen's mixed periods |
| `as_percent` | Stored as a fraction but shown as a percentage | `treatAsPercentage` |
| `display` | `normal`, `readonly` or `hidden` | `display` |
| `enabled` | `false`: the field exists but can't be changed at present | `enabled` |
| `change` | How a user may change it: `value`, `level` (add an amount) or `percent` (change by a percentage). The client turns level and percentage changes into values before sending | `levelChangePossible`, `percentChangePossible` |
| `sums_to` | The elements must add up to this, e.g. 100 | `sumsTo100` |
| `widget` | A hint such as `slider`, `radio` or `select`. Clients may ignore it | |

### Types in use

* **Rates and bands** (ScotBen's `non_savings_rates` and `non_savings_thresholds`) are two
  `array`s joined by a `length` rule (`one_fewer`) and an `increasing` rule. A model that
  stores rows of (rate, threshold) can use a `table` instead.
* **Income definitions** (ScotBen's `non_savings_income`, a set of `Incomes` values) are a
  `set` with `"enum": "Incomes"`. They are shown as multiple choice.
* **Council tax band D by council** is a `map` with `"keys": {"codes": [...]}` and
  `"of": "number"`.
* **Data loaded from files** (ScotBen's BRMA tables) is usually left out of the description,
  or shown `readonly`.

## Rules

Rules are checks across fields, from a small fixed vocabulary, so that any client can apply
them in a form. **The server always applies every rule itself, whatever the client does.**
The `keys` in a rule are dotted paths relative to the subsystem.

| `kind` | Meaning | Extra fields |
|---|---|---|
| `length` | Compares the length of `keys[0]` with that of `keys[1]` | `relation`: `equal`, `one_fewer` or `one_more` |
| `increasing`, `decreasing` | Each array in `keys` is ordered | `strict` (default `true`) |
| `sums_to` | The listed fields together add up to `value` | `value` |
| `less_or_equal` | `keys[0]` ≤ `keys[1]`, element by element for arrays | |
| `enabled_when` | `keys` can only be edited, and are only used, when field `when` equals `value` | `when`, `value` |

Every rule may have a `message`, which may be translated.

## Generating descriptions

Descriptions don't have to be written by hand. A Julia model can generate them from annotated
structs, as `struct_to_labels` in MicrosimAPIv1 already does with `@tags`. Other languages can
use their own annotation or decorator systems. Descriptions rarely change, so servers can
generate them once and serve static files.
