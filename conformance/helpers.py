"""Helpers shared by the conformance tests."""


def walk_parameters(items, prefix=""):
    """Yield (dotted key, parameter description) for every parameter, through groups and child subsystems."""
    for it in items:
        kind = it["kind"]
        if kind == "parameter":
            yield prefix + it["key"], it
        elif kind == "group":
            yield from walk_parameters(it["items"], prefix)
        elif kind == "subsystem" and "items" in it:
            yield from walk_parameters(it["items"], prefix + it["key"] + ".")


def defaults_from(description):
    """
    Build a complete values object from a description's defaults, nesting child subsystems
    under their keys. Returns None if any parameter has no default.
    """
    def build(items):
        out = {}
        for it in items:
            kind = it["kind"]
            if kind == "parameter":
                if "default" not in it:
                    raise LookupError(it["key"])
                out[it["key"]] = it["default"]
            elif kind == "group":
                out.update(build(it["items"]))
            elif kind == "subsystem":
                if "items" not in it:
                    raise LookupError(it["key"])
                out[it["key"]] = build(it["items"])
        return out
    try:
        return build(description["items"])
    except LookupError:
        return None


def is_problem(r, status):
    ctype = r.headers.get("Content-Type", "")
    return r.status_code == status and ctype.split(";")[0].strip() == "application/problem+json"
