"""The spec contract: what a developer writes, and the rules it must satisfy.

The spec says WHAT (source, target, keys, quality rules). It never says HOW
(no engine-specific SQL/JSON). Templates decide the HOW.
"""
import hashlib
import json
import re

SPEC_VERSION = "1.0"
TEMPLATES = ("full_load", "incremental_load")
TYPES = ("text", "integer", "real")
QUALITY_RULES = ("not_null", "unique")
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def canonical(obj):
    """Stable JSON text: same input -> same bytes -> same hash."""
    return json.dumps(obj, indent=2, sort_keys=True) + "\n"


def sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def validate(spec):
    """Return a list of {path, message}. Empty list == valid."""
    errs = []

    def err(path, msg):
        errs.append({"path": path, "message": msg})

    def ident(path, value):
        if not isinstance(value, str) or not IDENT.match(value):
            err(path, f"{value!r} is not a valid identifier (letters, digits, underscore)")
            return False
        return True

    if spec.get("spec_version") != SPEC_VERSION:
        err("spec_version", f"must be {SPEC_VERSION!r}")

    pipe = spec.get("pipeline", {})
    ident("pipeline.name", pipe.get("name"))
    if pipe.get("template") not in TEMPLATES:
        err("pipeline.template", f"must be one of {list(TEMPLATES)}")
    if not pipe.get("owner"):
        err("pipeline.owner", "required: every pipeline needs an accountable owner")

    src, tgt = spec.get("source", {}), spec.get("target", {})
    ident("source.object", src.get("object"))
    ident("target.object", tgt.get("object"))

    cols = src.get("columns", [])
    names = []
    if not cols:
        err("source.columns", "at least one column is required")
    for i, c in enumerate(cols):
        if ident(f"source.columns[{i}].name", c.get("name")):
            names.append(c["name"])
        if c.get("type") not in TYPES:
            err(f"source.columns[{i}].type", f"must be one of {list(TYPES)}")
    if len(set(names)) != len(names):
        err("source.columns", "duplicate column names")

    key = tgt.get("key", [])
    for k in key:
        if k not in names:
            err("target.key", f"key column {k!r} is not in source.columns")

    template = pipe.get("template")
    inc = spec.get("incremental")
    if template == "incremental_load":
        if not key:
            err("target.key", "incremental_load requires a target key to upsert on")
        wm = (inc or {}).get("watermark_column")
        if wm not in names:
            err("incremental.watermark_column", "required and must be a source column")
    elif template == "full_load" and inc:
        err("incremental", "not allowed for full_load (use template incremental_load)")

    for i, q in enumerate(spec.get("quality", [])):
        if q.get("rule") not in QUALITY_RULES:
            err(f"quality[{i}].rule", f"must be one of {list(QUALITY_RULES)}")
        if q.get("column") not in names:
            err(f"quality[{i}].column", f"{q.get('column')!r} is not in source.columns")

    return errs
