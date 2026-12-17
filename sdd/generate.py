"""Generate an immutable, traceable artifact package from a validated spec."""
import json
import os

from . import spec as S
from . import templates

LAYERS = {"sql/ddl.sql": 0, "sql/load.sql": 1, "sql/quality.sql": 2}


def build(spec):
    """Pure function: spec -> {relative_path: text}. No clocks, no randomness."""
    files, tpl_version = templates.render(spec)
    files["spec.json"] = S.canonical(spec)  # the exact spec that produced this

    artifacts = [
        {"path": p, "layer": LAYERS.get(p, -1), "sha256": S.sha256(t)}
        for p, t in sorted(files.items())
    ]
    # Version id derives from content: change anything -> new version.
    version = S.sha256("".join(a["sha256"] for a in artifacts))[:12]
    manifest = {
        "pipeline": spec["pipeline"]["name"],
        "owner": spec["pipeline"]["owner"],
        "artifact_version": version,
        "spec_version": spec["spec_version"],
        "spec_sha256": S.sha256(files["spec.json"]),
        "template": {"name": spec["pipeline"]["template"], "version": tpl_version},
        "run_order": ["sql/ddl.sql", "sql/load.sql", "sql/quality.sql"],
        "artifacts": artifacts,
    }
    files["manifest.json"] = S.canonical(manifest)
    return files


def write(files, outdir):
    for rel, text in files.items():
        path = os.path.join(outdir, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)


def verify(outdir):
    """Drift check: do files on disk still match the manifest and the spec?

    Catches hand-edits to generated code and specs changed without regenerating.
    """
    problems = []
    with open(os.path.join(outdir, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    for a in manifest["artifacts"]:
        with open(os.path.join(outdir, a["path"]), encoding="utf-8", newline="") as f:
            if S.sha256(f.read()) != a["sha256"]:
                problems.append(f"{a['path']}: modified after generation (hand-edit?)")
    with open(os.path.join(outdir, "spec.json"), encoding="utf-8", newline="") as f:
        expected = build(json.loads(f.read()))
    if expected["manifest.json"] != open(os.path.join(outdir, "manifest.json"), encoding="utf-8", newline="").read():
        problems.append("manifest does not match what the spec + template generate today")
    return problems
