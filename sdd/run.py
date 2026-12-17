"""Execute a generated package against SQLite (the demo 'execution engine')."""
import json
import os
import sqlite3


def run(outdir, conn):
    """Run ddl -> load -> quality. Returns list of (check, violations)."""
    with open(os.path.join(outdir, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    read = lambda rel: open(os.path.join(outdir, rel), encoding="utf-8").read()
    ddl, load, quality = (read(p) for p in manifest["run_order"])
    conn.executescript(ddl)
    conn.executescript(load)
    conn.commit()
    results = []
    for block in quality.split("-- check:")[1:]:
        name, _, sql = block.partition("\n")
        results.append((name.strip(), conn.execute(sql).fetchone()[0]))
    return results


def seed(conn, rows):
    conn.executescript(
        "DROP TABLE IF EXISTS src_customer;"
        "CREATE TABLE src_customer (id INTEGER, name TEXT, email TEXT, modified_date TEXT);"
    )
    conn.executemany("INSERT INTO src_customer VALUES (?,?,?,?)", rows)
    conn.commit()


def connect(path=":memory:"):
    return sqlite3.connect(path)
