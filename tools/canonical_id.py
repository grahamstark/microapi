"""
Reference implementation of microapi's content-derived ids.

    id = UUIDv5( NAMESPACE, kind + "\n" + JCS( content ) )

* NAMESPACE is fixed by the spec (below).
* kind is "parameter-set" or "run".
* JCS is the JSON Canonicalization Scheme, RFC 8785.

See docs/conventions.md for what `content` holds for each kind. Implementations in
other languages check themselves against conformance/vectors/ids.json.

Usage:
    python tools/canonical_id.py KIND FILE.json      print the id of FILE's content
    python tools/canonical_id.py --vectors           regenerate conformance/vectors/ids.json
"""

import json
import math
import sys
import uuid
from pathlib import Path

NAMESPACE = uuid.UUID("60c7cb4f-89cd-4b03-8c9f-05b83d946797")
KINDS = ("parameter-set", "run")


def _number(x) -> str:
    """Serialise a number as ECMAScript's Number.prototype.toString does (RFC 8785, 3.2.2.3)."""
    if isinstance(x, bool):
        raise TypeError("bool is not a number")
    if isinstance(x, int):
        f = float(x)
        if int(f) != x:
            raise ValueError(f"integer {x} can't be represented exactly in IEEE 754 double precision")
        x = f
    if not math.isfinite(x):
        raise ValueError("NaN and Infinity aren't allowed in JSON")
    if x == 0:
        return "0"  # covers -0 as well
    sign = "-" if x < 0 else ""
    # repr gives the shortest digits that round-trip, as ECMAScript requires.
    r = repr(abs(x))
    mant, _, exp = r.partition("e")
    exp = int(exp) if exp else 0
    if "." in mant:
        whole, frac = mant.split(".")
    else:
        whole, frac = mant, ""
    digits = (whole + frac).lstrip("0")
    # position of the decimal point relative to the start of `digits`
    lead_zeros = len(whole + frac) - len((whole + frac).lstrip("0"))
    point = len(whole) + exp - lead_zeros
    digits = digits.rstrip("0")
    k = len(digits)  # number of significant digits
    n = point        # ECMAScript's n
    if k <= n <= 21:
        s = digits + "0" * (n - k)
    elif 0 < n <= 21:
        s = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0:
        s = "0." + "0" * (-n) + digits
    else:
        e = n - 1
        esign = "+" if e >= 0 else "-"
        s = digits[0] + ("." + digits[1:] if k > 1 else "") + "e" + esign + str(abs(e))
    return sign + s


def _string(s: str) -> str:
    # json.dumps with ensure_ascii=False escapes exactly as RFC 8785 requires:
    # \" \\ \b \f \n \r \t, other control characters as \u00xx, everything else literal.
    return json.dumps(s, ensure_ascii=False)


def canonical_json(v) -> str:
    """RFC 8785 canonical form of a JSON value (as parsed by Python's json module)."""
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, (int, float)):
        return _number(v)
    if isinstance(v, str):
        return _string(v)
    if isinstance(v, list):
        return "[" + ",".join(canonical_json(x) for x in v) + "]"
    if isinstance(v, dict):
        # keys sorted by their UTF-16 code units
        keys = sorted(v.keys(), key=lambda k: k.encode("utf-16-be"))
        return "{" + ",".join(_string(k) + ":" + canonical_json(v[k]) for k in keys) + "}"
    raise TypeError(f"not a JSON value: {type(v).__name__}")


def content_id(kind: str, content) -> uuid.UUID:
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}")
    return uuid.uuid5(NAMESPACE, kind + "\n" + canonical_json(content))


# ---------------------------------------------------------------- test vectors

_VECTOR_INPUTS = [
    ("parameter-set", "simple income tax page", {
        "model": "scotben", "edition": "simple-2026a", "subsystem": "it",
        "values": {"non_savings_rates": [19.0, 20.0, 21.0, 42.0, 45.0, 48.0],
                   "non_savings_thresholds": [3967.0, 16956.0, 31092.0, 62430.0, 125140.0],
                   "personal_allowance": 12570.0, "abolished": False}}),
    ("parameter-set", "key order and whitespace don't matter (same id as above)", {
        "values": {"abolished": False, "personal_allowance": 12570,
                   "non_savings_thresholds": [3967, 16956, 31092, 62430, 125140],
                   "non_savings_rates": [19, 20, 21, 42, 45, 48]},
        "subsystem": "it", "edition": "simple-2026a", "model": "scotben"}),
    ("parameter-set", "numbers: fractions, small and large magnitudes", {
        "model": "m", "edition": "e", "subsystem": "s",
        "values": {"a": 0.1, "b": 1e-7, "c": 1e21, "d": 123456789012345680000.0, "e": -0.5, "f": 0}}),
    ("parameter-set", "strings: escapes and non-ASCII", {
        "model": "m", "edition": "e", "subsystem": "s",
        "values": {"label": "Cùram \"special\"\nline", "€": "euro key", "tab\t": "x"}}),
    ("parameter-set", "nested structs, enums, sets and maps", {
        "model": "scotben", "edition": "basic-income-2026a", "subsystem": "lmt.premia",
        "values": {"carer_single": 45.6, "family": {"amount": 17.65, "lone_parent": None},
                   "included_incomes": ["wages", "self_employment_income"],
                   "band_d": {"S12000049": 1706.05, "S12000036": 1626.05},
                   "treatment": "keep_mt_benefits"}}),
    ("run", "two scenarios, compared with the first", {
        "model": "scotben", "edition": "simple-2026a",
        "versions": {"code": "ScottishTaxBenefitModel 0.12.3", "data": "frs-2019-2022"},
        "scenarios": [
            {"label": "Current law", "base": "4d1a1c09-8f0e-5c7e-9a43-6f1fbbd4a3a1", "system": {}},
            {"label": "My reform", "base": "4d1a1c09-8f0e-5c7e-9a43-6f1fbbd4a3a1",
             "system": {"it": "0b6d4b3e-1f3a-5d8e-b6a7-2a8c6a3f9e10"}}],
        "settings": {"RunSettings": "9f3e2c1d-7a6b-5c4d-8e2f-1a0b9c8d7e6f"},
        "compare": "first",
        "outputs": ["dec_gl", "lorenz_curve"]}),
    ("run", "cumulative comparison of three scenarios", {
        "model": "scotben", "edition": "simple-2026a",
        "versions": {"code": "ScottishTaxBenefitModel 0.12.3", "data": "frs-2019-2022"},
        "scenarios": [
            {"label": "1979", "base": "11111111-1111-5111-8111-111111111111", "system": {}},
            {"label": "1979 plus tax changes", "base": "11111111-1111-5111-8111-111111111111",
             "system": {"it": "22222222-2222-5222-8222-222222222222"}},
            {"label": "1989", "base": "33333333-3333-5333-8333-333333333333", "system": {}}],
        "settings": {},
        "compare": "previous",
        "outputs": ["dec_gl", "deciles"]}),
]


def write_vectors(path: Path):
    vectors = []
    for kind, note, content in _VECTOR_INPUTS:
        vectors.append({
            "note": note,
            "kind": kind,
            "content": content,
            "canonical": canonical_json(content),
            "id": str(content_id(kind, content)),
        })
    doc = {
        "namespace": str(NAMESPACE),
        "rule": "id = UUIDv5(namespace, kind + '\\n' + canonical), canonical = RFC 8785 (JCS) of content",
        "vectors": vectors,
    }
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if sys.argv[1:] == ["--vectors"]:
        out = Path(__file__).resolve().parent.parent / "conformance" / "vectors" / "ids.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        write_vectors(out)
        print(f"wrote {out}")
    elif len(sys.argv) == 3:
        content = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        print(content_id(sys.argv[1], content))
    else:
        print(__doc__)
        sys.exit(2)
