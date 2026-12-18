"""Tests for optional capabilities, run only if the edition declares them."""

import pytest

from conftest import needs
from test_core import defaults_case  # noqa: F401 - fixture


def test_named_sets(client, check, ed, edition_doc):
    needs(edition_doc, "named_sets")
    found = False
    for s in client.get(f"{ed}/subsystems").json()["items"]:
        r = client.get(f"{ed}/subsystems/{s['subsystem']}/sets")
        assert r.status_code == 200
        for summary in r.json()["items"]:
            check(summary, "parameter-set.json", "#/$defs/summary")
            if "name" in summary:
                by_name = client.get(f"{ed}/subsystems/{s['subsystem']}/sets/{summary['name']}")
                assert by_name.status_code == 200
                assert by_name.json()["id"] == summary["id"]
                found = True
    if not found:
        pytest.skip("no named sets offered")


def test_changes_against_itself_is_empty(client, check, ed, edition_doc, defaults_case):  # noqa: F811
    needs(edition_doc, "changes")
    path, _, values = defaults_case
    stored = client.post(f"{ed}/subsystems/{path}/sets", {"values": values}).json()
    r = client.get(f"{ed}/subsystems/{path}/sets/{stored['id']}/changes", params={"against": stored["id"]})
    assert r.status_code == 200
    check(r.json(), "changes.json")
    assert r.json()["changes"] == []
