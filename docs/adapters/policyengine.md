# The PolicyEngine adapter (planned)

PolicyEngine (<https://policyengine.org>) runs its own API for its UK and US tax-benefit models.
The planned adapter puts that API **behind** microapi, so microapi clients and mashups can use
PolicyEngine as one more model, `policyengine-uk`. PolicyEngine doesn't need to change
anything.

* **Language:** Python. The adapter will be a separate server, in its own repository.
* **Status:** not started.

## How their concepts map onto microapi's

| microapi | PolicyEngine `/v2` | How |
|---|---|---|
| model, editions | tax-benefit models and versions | One edition per PolicyEngine model version |
| subsystems | their parameter tree | One `system` subsystem per top-level branch (`gov.hmrc`, `gov.dwp`, …), with nested child subsystems following their paths. Descriptions are generated from their labels and units. Brackets (`…brackets[n].rate`, `…brackets[n].threshold`) become `table` parameters. Smaller, hand-curated subsystems can sit alongside |
| named sets | current law | A set called `current-law` for each subsystem, from their current values |
| storing a set | `POST /policies` | The adapter compares the complete set with current law and posts only the differences, which is what PolicyEngine expects. This is the only place a diff is computed, and it's on the server. Our ids are stored against theirs |
| `settings` subsystem | dynamics, dataset, region, year | One settings subsystem holding these |
| run, 1 scenario | economy report against current law | Only that scenario's side of the comparison is reported |
| run, 2 scenarios | economy report, baseline against reform | Direct |
| run, more than 2 | several reports | One report for each compared pair |
| output catalogue | their fixed result object | Each section (`budget`, `decile`, `intra_decile`, `poverty`, `inequality`, …) becomes a catalogue item, with formats `json`, `csv` and `html` |
| status, progress | report status | Status mapped onto ours; `phase` only |
| errors | `{status, message}` envelope | Mapped to problem details |

## Keeping up with PolicyEngine

* **Pin the adapter** to the PolicyEngine API version it was tested against.
* **Contract tests** replay recorded PolicyEngine responses.
* **A nightly job** runs the same tests against their live API and reports when something
  breaks.
* **Agree terms of use and rate limits** with PolicyEngine before a public site sends them
  traffic through the adapter.

There's background in the MicrosimAPIv1 repository, in
`docs/policyengine_mapping_2026-12-09.md` and `docs/spec-repo-sketch-r2_2026-12-16.md`.
