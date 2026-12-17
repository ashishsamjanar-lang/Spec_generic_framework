"""python -m sdd <validate|generate|verify|demo> ..."""
import argparse
import os
import sys

from . import generate as G
from . import run as R
from . import spec as S

OUT = "build"


def _load_valid(path):
    spec = S.load(path)
    errs = S.validate(spec)
    for e in errs:
        print(f"  ✗ {e['path']}: {e['message']}")
    return spec, errs


def cmd_validate(a):
    _, errs = _load_valid(a.spec)
    print("✓ spec is valid" if not errs else f"{len(errs)} error(s)")
    return 1 if errs else 0


def cmd_generate(a):
    spec, errs = _load_valid(a.spec)
    if errs:
        return 1
    files = G.build(spec)
    out = os.path.join(OUT, spec["pipeline"]["name"])
    G.write(files, out)
    print(f"✓ generated {len(files)} files in {out}/")
    for p in sorted(files):
        print("   ", p)
    import json
    print("  artifact_version:", json.loads(files["manifest.json"])["artifact_version"])
    return 0


def cmd_verify(a):
    problems = G.verify(a.dir)
    for p in problems:
        print("  ✗", p)
    print("✓ no drift" if not problems else "DRIFT DETECTED")
    return 1 if problems else 0


def cmd_demo(a):
    spec, errs = _load_valid(a.spec)
    if errs:
        return 1
    out = os.path.join(OUT, spec["pipeline"]["name"])
    G.write(G.build(spec), out)
    conn = R.connect()
    wm = lambda: conn.execute("SELECT watermark FROM _watermark").fetchone()
    count = lambda: conn.execute(f"SELECT COUNT(*) FROM {spec['target']['object']}").fetchone()[0]

    R.seed(conn, [(1, "Ada", "ada@x.com", "2026-01-01"), (2, "Bob", "bob@x.com", "2026-01-02")])
    print("Run 1: 2 source rows")
    print("  checks:", R.run(out, conn), "| target rows:", count(), "| watermark:", wm() and wm()[0])

    conn.execute("INSERT INTO src_customer VALUES (2,'Bob B.','bob@x.com','2026-02-01')")
    conn.execute("INSERT INTO src_customer VALUES (3,'Cy','cy@x.com','2026-02-02')")
    conn.commit()
    print("Run 2: Bob updated, Cy added (old rows must not be reprocessed)")
    print("  checks:", R.run(out, conn), "| target rows:", count(), "| watermark:", wm() and wm()[0])
    for row in conn.execute(f"SELECT * FROM {spec['target']['object']} ORDER BY id"):
        print("   ", row)
    return 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="sdd")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn, arg in [("validate", cmd_validate, "spec"), ("generate", cmd_generate, "spec"),
                          ("verify", cmd_verify, "dir"), ("demo", cmd_demo, "spec")]:
        sp = sub.add_parser(name)
        sp.add_argument(arg)
        sp.set_defaults(fn=fn)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
