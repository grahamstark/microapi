"""Tests for the reference id implementation. Run: pytest tools"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canonical_id import NAMESPACE, canonical_json, content_id  # noqa: E402

VECTORS = json.loads(
    (Path(__file__).resolve().parent.parent / "conformance" / "vectors" / "ids.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("v", VECTORS["vectors"], ids=lambda v: v["note"])
def test_vectors(v):
    assert canonical_json(v["content"]) == v["canonical"]
    assert str(content_id(v["kind"], v["content"])) == v["id"]


def test_namespace_matches_vectors():
    assert VECTORS["namespace"] == str(NAMESPACE)


# Number serialisation examples from RFC 8785, appendix B, plus a few of our own.
@pytest.mark.parametrize("x, expected", [
    (0.0, "0"), (-0.0, "0"), (1e-7, "1e-7"), (1e21, "1e+21"), (1e20, "100000000000000000000"),
    (333333333.3333333, "333333333.3333333"), (1e23, "1e+23"), (9007199254740992.0, "9007199254740992"),
    (295147905179352830000.0, "295147905179352830000"), (5e-324, "5e-324"),
    (1.7976931348623157e308, "1.7976931348623157e+308"), (0.000001, "0.000001"), (4.5, "4.5"),
    (12570, "12570"), (12570.0, "12570"), (-1.5e-9, "-1.5e-9"),
])
def test_numbers(x, expected):
    assert canonical_json(x) == expected


def test_key_order_utf16():
    # U+20AC (euro) sorts before U+1F600 (emoji) by code point and by UTF-16 code unit,
    # but U+FB01 sorts after U+1F600's surrogate D83D in UTF-16.
    assert canonical_json({"ﬁ": 1, "\U0001F600": 2, "€": 3}) == '{"€":3,"😀":2,"ﬁ":1}'


def test_rejects_non_json():
    with pytest.raises(ValueError):
        canonical_json(float("nan"))
    with pytest.raises(ValueError):
        canonical_json(2**60 + 1)
