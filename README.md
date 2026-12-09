# model-capabilities

Canonical model capability database, Bayesian Beta-IRT ranker, and cross-family qualitative synthesis pipeline for [Evener](https://github.com/prime-radiant-inc/evener).

Published web explorer and rubric: `https://primeradiant.com/model-capabilities/`
Published JSON artifact: `https://primeradiant.com/model-capabilities/capabilities.json` (compiled from `dist/capabilities.json` under `schema_version: 1`, `taxonomy_version: "2026-12"`).

## Architecture

1. **Phase 1 (`fetch` / `normalize`):** Fetches upstream catalogs and benchmarks (`models.dev`, Epoch AI, OpenRouter DesignArena / Artificial Analysis, Aider Polyglot, Terminal-Bench) plus local Chrome captures into gitignored `sources/`, resolving canonical model IDs (`models.dev` + `rubric/aliases.yaml`) and 6-part virtual item keys.
2. **Phase 2 (`rank`):** Fits per-scope standardized Z-space Bayesian Beta-IRT models with Schur-complement Laplace covariance and frozen calibration state (`data/calibration_state.json.gz`), computes `fast_grunt` frozen empirical CDFs, and slots new models in without shifting historical estimates until `--recalibrate`.
3. **Phase 3 (`skills/synthesize-card`, `skills/validate-card`):** Authors per-model behavioral traits, effort guidance, and strictly unbenchmarked domain tiers in `cards/<vendor>/<model>/card.json` and `provenance.json` (keeping `evidence.json` local and gitignored), audited by a different vendor family into `validation.json`.
4. **Phase 4 (`compile` / `validate`):** Deterministically compiles `dist/capabilities.json` and the static explorer/rubric site (`dist/index.html`, `dist/styles.css`, `dist/app.js`) offline from `data/calibration_state.json.gz`, `rubric/`, `cards/`, and `overrides/`, enforcing schema invariants, cross-family attestation, prose hygiene, and base-ref drift limits.

## Usage

```bash
uv sync
uv run pytest -v

# Full local pipeline
uv run modelcaps fetch
uv run modelcaps normalize
uv run modelcaps rank --recalibrate
uv run modelcaps compile
uv run modelcaps validate
```

Day-1 slot-in (without disturbing historical frozen estimates):

```bash
uv run modelcaps fetch
uv run modelcaps normalize
uv run modelcaps rank
uv run modelcaps compile
uv run modelcaps validate --baseline <(git show origin/main:dist/capabilities.json)
```

## Public vs. Local Files

- Checked in: `rubric/`, `src/`, `skills/`, `data/calibration_state.json.gz`, `cards/**/card.json`, `cards/**/provenance.json`, `cards/**/validation.json`, `overrides/`, `dist/capabilities.json`, `dist/index.html`, `dist/styles.css`, `dist/app.js`.
- Gitignored (never committed): `sources/` (raw fetched tables and Chrome captures) and `cards/**/evidence.json` (verbatim authoring excerpts).
