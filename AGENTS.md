# AGENTS.md — Spec-Driven Development for Data Engineering (generic)

Rules for any AI agent or human working in this repo.

## The contract

```
Spec (what)  →  Template (how)  →  Generated artifacts  →  Manifest (proof)
```

1. **The spec is the source of truth.** Pipeline behaviour changes by editing a spec in `specs/`, never by editing generated files.
2. **Specs are engine-neutral.** No engine-specific SQL/JSON in a spec. Engine details live in templates.
3. **Generation is pure and deterministic.** Same spec + same template version = byte-identical output. No timestamps, no randomness.
4. **Every artifact is traceable.** `manifest.json` records the spec hash, template name/version, per-file hashes and a content-derived artifact version.
5. **Validate before generate.** Invalid specs never reach generation. Errors name the field path (`target.key`) and say how to fix it.
6. **Detect drift.** `verify` must fail if generated files were hand-edited or no longer match spec + template.
7. **Quality rules are part of the spec** and are generated into the pipeline, not bolted on afterwards.
8. **No secrets** in specs, templates, artifacts or logs. Reference a secret manager instead.
9. **Promote artifacts, don't regenerate them.** What passed in dev is exactly what ships to prod; only environment config differs.

## Workflow for a change

1. Edit or add a spec in `specs/`.
2. `python -m sdd validate specs/<name>.json`
3. `python -m sdd generate specs/<name>.json`
4. `python -m sdd verify build/<name>`
5. Add/adjust a test in `tests/`, run `python -m unittest discover -s tests`.

## Adding a template

Add an entry to `REGISTRY` in `sdd/templates.py` (version it), add validation rules in `sdd/spec.py`, add a test for determinism and behaviour. Don't add templates speculatively.

## Don'ts

- Don't edit anything under `build/`.
- Don't leak engine details into the spec.
- Don't add dependencies or infrastructure without a concrete need.
