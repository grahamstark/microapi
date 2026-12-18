# Changelog

This file records changes to the spec. Implementations keep their own changelogs.

## 0.2.0 (draft), 18 December 2026

* **Added** `scenarios.base_subsystem` to the edition. It names the subsystem whose sets
  serve as scenario bases. 0.1.0 said a base was "a complete set for the whole system", but
  didn't say which subsystem such sets belong to.
* **Conformance tests:** the run test now uses the edition's base subsystem when a base is
  required, and submits as many scenarios as the edition's minimum.

## 0.1.0 (draft), 18 December 2026

The first draft. It's based on MicrosimAPI v1, the Julia API for ScotBen, and on the design
notes in that repository (`docs/spec-repo-sketch-r2_2026-12-16.md`). It adds:

* models and editions, with versions and capabilities;
* a tree of subsystems, each with a role (`system` or `settings`), a description, named sets
  and stored sets;
* the description format: types including `enum`, `set`, `map` and `table`; rich display and
  editing information; rules across fields;
* complete, immutable parameter sets with content-derived ids (UUIDv5 over RFC 8785);
* runs of one or more scenarios, each with an optional base and pages, and a choice of
  comparison: `first`, `previous` (cumulative) or explicit pairs;
* a self-describing output catalogue, with optional `conforms_to`;
* RFC 9457 errors, 429 with `Retry-After`, and optional bearer keys;
* conformance tests, id test vectors and a toy reference server.
