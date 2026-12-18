"""
Check that every schema is valid JSON Schema 2020-12, and every example in spec/examples
validates against its schema.

    python tools/check_examples.py

Needs: jsonschema, referencing (see tools/requirements.txt).
"""

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parent.parent
SCHEMAS = ROOT / "spec" / "schemas"
EXAMPLES = ROOT / "spec" / "examples"

# example file -> (schema file, JSON pointer within it, or "" for the whole schema)
EXAMPLE_SCHEMAS = {
    "edition-scotben.json": ("edition.json", ""),
    "description-it.json": ("description.json", ""),
    "set-it-submission.json": ("parameter-set.json", "#/$defs/submission"),
    "run-request.json": ("run-request.json", ""),
    "run.json": ("run.json", ""),
    "outputs-scotben.json": (None, None),  # a list of output-item.json, checked below
}


def load_registry() -> tuple[Registry, dict]:
    schemas = {}
    for p in sorted(SCHEMAS.glob("*.json")):
        schemas[p.name] = json.loads(p.read_text(encoding="utf-8"))
    registry = Registry().with_resources(
        (name, Resource.from_contents(s)) for name, s in schemas.items()
    )
    return registry, schemas


def validator_for(registry: Registry, name: str, pointer: str = "") -> Draft202012Validator:
    schema = {"$ref": name + pointer} if pointer else {"$ref": name}
    return Draft202012Validator(schema, registry=registry, format_checker=FormatChecker())


def main() -> int:
    registry, schemas = load_registry()
    failures = 0

    for name, s in schemas.items():
        try:
            Draft202012Validator.check_schema(s)
        except Exception as e:  # noqa: BLE001 - report and carry on
            print(f"FAIL schema {name}: {e}")
            failures += 1

    examples = {p.name for p in EXAMPLES.glob("*.json")}
    unchecked = examples - EXAMPLE_SCHEMAS.keys()
    for name in sorted(unchecked):
        print(f"FAIL example {name}: no schema mapped in tools/check_examples.py")
        failures += 1

    for ex, (schema, pointer) in EXAMPLE_SCHEMAS.items():
        doc = json.loads((EXAMPLES / ex).read_text(encoding="utf-8"))
        if ex == "outputs-scotben.json":
            v = validator_for(registry, "output-item.json")
            instances = [(f"items[{i}]", item) for i, item in enumerate(doc["items"])]
        else:
            v = validator_for(registry, schema, pointer)
            instances = [("", doc)]
        for where, inst in instances:
            errors = sorted(v.iter_errors(inst), key=lambda e: list(e.absolute_path))
            for e in errors:
                loc = "/".join(str(x) for x in e.absolute_path)
                print(f"FAIL example {ex}{where} at /{loc}: {e.message}")
                failures += 1

    print("all schemas and examples valid" if failures == 0 else f"{failures} problem(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
