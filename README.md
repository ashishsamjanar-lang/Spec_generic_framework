# Spec-Driven Development for Data Engineering — a tiny, runnable demo

**Idea:** engineers write a short, engine-neutral *spec* describing the pipeline they want. Tooling validates it, generates the code, stamps it with a manifest, and can prove later that nothing drifted.

```
 spec.json ──validate──▶ template ──generate──▶ sql/ + manifest.json ──verify──▶ run
 (what)                  (how)                  (immutable, traceable)   (no drift)
```

Zero dependencies — Python 3.9+ only. SQLite plays the "execution engine" so it runs anywhere.

## 60-second showcase

```bash
# 1. A bad spec gives field-level, actionable errors
python -m sdd validate specs/invalid_example.json

# 2. A good spec generates artifacts + manifest
python -m sdd generate specs/customer_incremental.json
cat build/customer_incremental/manifest.json

# 3. Run it end to end: initial load, then an incremental delta
python -m sdd demo specs/customer_incremental.json

# 4. Prove no drift ... then hand-edit generated SQL and watch it get caught
python -m sdd verify build/customer_incremental
echo "-- sneaky edit" >> build/customer_incremental/sql/load.sql
python -m sdd verify build/customer_incremental      # DRIFT DETECTED

# 5. Tests (determinism, drift, incremental correctness, quality gates)
python -m unittest discover -s tests
```

## What to point out

| Concept | Where |
|---|---|
| The spec is the product | [specs/customer_incremental.json](specs/customer_incremental.json) (20 lines → 3 SQL files) |
| Validation with field paths | [sdd/spec.py](sdd/spec.py) |
| Templates = the "how", versioned | [sdd/templates.py](sdd/templates.py) |
| Deterministic build + manifest + drift check | [sdd/generate.py](sdd/generate.py) |
| Rules for humans *and* AI agents | [AGENTS.md](AGENTS.md) |

## Agent skills

Reusable skills for Claude Code live in [.claude/skills/](.claude/skills/), one per step of the workflow:

| Skill | Use it to |
|---|---|
| `sdd-new-spec` | turn a business description into a validated spec |
| `sdd-generate` | validate → generate → verify → test |
| `sdd-verify-drift` | detect hand-edited or stale artifacts |
| `sdd-add-template` | add a template or engine renderer (only when needed) |
| `sdd-review` | review a spec, template change or package |

They are plain markdown, so they are easy to port to other agent tools.

## Engine-neutrality

The spec never mentions SQLite. Swapping the target engine (Snowflake, Databricks, ADF, Airflow…) means adding a renderer in `templates.py`; specs and the workflow stay unchanged.

## Deliberately not included

UI, database, auth, Git/CI integration, secrets management, multi-environment promotion. They're real needs at scale, but they'd hide the core idea. Natural next steps: add a `merge`/`scd2` template, per-environment config files, and a CI job running `validate` + `generate` + `verify`.
