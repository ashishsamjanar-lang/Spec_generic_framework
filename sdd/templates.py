"""Templates turn a spec into engine-specific artifacts.

Here the "engine" is SQLite so the demo runs anywhere. To target Snowflake,
Databricks, ADF, etc. you add a renderer set; the spec does not change.
"""

SQL_TYPES = {"text": "TEXT", "integer": "INTEGER", "real": "REAL"}


def _ctx(spec):
    cols = spec["source"]["columns"]
    return {
        "name": spec["pipeline"]["name"],
        "src": spec["source"]["object"],
        "tgt": spec["target"]["object"],
        "cols": cols,
        "names": [c["name"] for c in cols],
        "types": {c["name"]: c["type"] for c in cols},
        "key": spec["target"].get("key", []),
        "wm": spec.get("incremental", {}).get("watermark_column"),
    }


def _ddl(c, incremental):
    lines = [f"  {n} {SQL_TYPES[c['types'][n]]}" for n in c["names"]]
    if c["key"]:
        lines.append(f"  PRIMARY KEY ({', '.join(c['key'])})")
    out = f"CREATE TABLE IF NOT EXISTS {c['tgt']} (\n" + ",\n".join(lines) + "\n);\n"
    if incremental:
        out += "CREATE TABLE IF NOT EXISTS _watermark (pipeline TEXT PRIMARY KEY, watermark);\n"
    return out


def _full_load(c):
    cols = ", ".join(c["names"])
    return (
        f"DELETE FROM {c['tgt']};\n"
        f"INSERT INTO {c['tgt']} ({cols})\nSELECT {cols} FROM {c['src']};\n"
    )


def _incremental_load(c):
    cols = ", ".join(c["names"])
    floor = "''" if c["types"][c["wm"]] == "text" else "-1"
    non_key = [n for n in c["names"] if n not in c["key"]]
    action = (
        "DO UPDATE SET " + ", ".join(f"{n} = excluded.{n}" for n in non_key)
        if non_key else "DO NOTHING"
    )
    return (
        f"INSERT INTO {c['tgt']} ({cols})\n"
        f"SELECT {cols} FROM {c['src']}\n"
        f"WHERE {c['wm']} > COALESCE((SELECT watermark FROM _watermark WHERE pipeline = '{c['name']}'), {floor})\n"
        f"ON CONFLICT ({', '.join(c['key'])}) {action};\n"
        f"INSERT OR REPLACE INTO _watermark (pipeline, watermark)\n"
        f"SELECT '{c['name']}', MAX({c['wm']}) FROM {c['tgt']} HAVING MAX({c['wm']}) IS NOT NULL;\n"
    )


def _quality(spec, c):
    out = []
    for q in spec.get("quality", []):
        col, rule = q["column"], q["rule"]
        if rule == "not_null":
            sql = f"SELECT COUNT(*) FROM {c['tgt']} WHERE {col} IS NULL;"
        else:  # unique
            sql = f"SELECT COUNT(*) FROM (SELECT {col} FROM {c['tgt']} GROUP BY {col} HAVING COUNT(*) > 1);"
        out.append(f"-- check: {rule}({col})\n{sql}\n")
    return "\n".join(out) or "-- no quality checks declared\n"


REGISTRY = {
    "full_load": {"version": "1.0.0", "load": _full_load, "incremental": False},
    "incremental_load": {"version": "1.0.0", "load": _incremental_load, "incremental": True},
}


def render(spec):
    """Return ({path: text}, template_version). Pure and deterministic."""
    t = REGISTRY[spec["pipeline"]["template"]]
    c = _ctx(spec)
    files = {
        "sql/ddl.sql": _ddl(c, t["incremental"]),
        "sql/load.sql": t["load"](c),
        "sql/quality.sql": _quality(spec, c),
    }
    return files, t["version"]
