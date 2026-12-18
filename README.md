# model-capabilities

Canonical model capability database, Bayesian Beta-IRT ranker, and cross-family qualitative synthesis pipeline for [Evener](https://github.com/prime-radiant-inc/evener).

Published web explorer and rubric: `https://primeradiant.com/model-capabilities/`
Published agent entrypoint (`llms.txt`): `https://primeradiant.com/model-capabilities/llms.txt`
Published agent routing guide (Markdown): `https://primeradiant.com/model-capabilities/capabilities.md`
Published agent issue-reporting guide: `https://primeradiant.com/model-capabilities/agents.md`
Published JSON artifact: `https://primeradiant.com/model-capabilities/capabilities.json` (compiled from `dist/capabilities.json` under `schema_version: 1`, `taxonomy_version: "2026-12"`).

## Architecture

1. **Phase 1 (`fetch` / `normalize`):** Fetches upstream catalogs and active benchmark feeds (`models.dev`, Epoch AI, OpenRouter DesignArena and capability indices, LMArena official CC-BY 4.0 Hugging Face dataset, Terminal-Bench, Sierra `tau2-bench`, OSWorld-V2, Aider Polyglot) plus local Chrome captures into gitignored `sources/`, resolving canonical model IDs (`models.dev` + `rubric/aliases.yaml`) and 6-part virtual item keys.
2. **Phase 2 (`rank`):** Fits per-scope standardized Z-space Bayesian Beta-IRT models with Expected Fisher Information covariance on the rolling 6-month (180-day) active cohort, preferring independent third-party benchmark suites over vendor self-reports, dropping single-model and retired items automatically, and applying tight-frontier S cutoffs (`max(P90, robust_top - 4.0)`). Computes `fast_grunt` frozen empirical CDFs and saves `data/calibration_state.json.gz`.
3. **Phase 3 (`skills/synthesize-card`, `skills/validate-card`):** Authors per-model behavioral traits, effort guidance, and strictly unbenchmarked domain tiers in `cards/<vendor>/<model>/card.json` and `provenance.json` (keeping `evidence.json` local and gitignored), audited by a different vendor family into `validation.json`.
4. **Phase 4 (`compile` / `validate`):** Deterministically compiles `dist/capabilities.json`, derived cost-vs-capability frontier data (`dist/frontier.json`), derived explorer/eval standings (`dist/explorer.json`), day-to-day change history (`dist/updates.json` backed by `data/updates_history.json.gz`), and the static explorer/frontier/updates/rubric site (`dist/index.html`, `dist/styles.css`, `dist/app.js`) offline from `data/calibration_state.json.gz`, `rubric/`, `cards/`, and `overrides/`, enforcing schema invariants, cross-family attestation, prose hygiene, and base-ref drift limits.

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

## Automated Daily Refresh

`.github/workflows/daily-refresh.yml` runs unattended every day at `06:17 UTC` (and via `workflow_dispatch`):

1. Fetches fresh `models.dev`, Epoch AI, OpenRouter, Aider, and Terminal-Bench feeds with retries (tolerating transient secondary-feed outages).
2. Runs `modelcaps normalize`, `modelcaps rank --recalibrate`, and `modelcaps compile`.
3. Enforces `modelcaps validate --baseline` against the previous `dist/capabilities.json` so a broken upstream feed cannot overwrite live data.
4. Commits `data/calibration_state.json.gz` and `dist/*` only when semantic model or alias content changes, then deploys GitHub Pages.

## Public vs. Local Files

- Checked in: `AGENTS.md`, `LICENSE`, `LICENSE-DATA`, `rubric/`, `src/`, `skills/`, `data/calibration_state.json.gz`, `data/updates_history.json.gz`, `cards/**/card.json`, `cards/**/provenance.json`, `cards/**/validation.json`, `overrides/`, `dist/capabilities.json`, `dist/capabilities.md`, `dist/llms.txt`, `dist/agents.md`, `dist/frontier.json`, `dist/explorer.json`, `dist/updates.json`, `dist/index.html`, `dist/styles.css`, `dist/app.js`, `dist/LICENSE.txt`.
- Gitignored (never committed): `sources/` (raw fetched tables and Chrome captures) and `cards/**/evidence.json` (verbatim authoring excerpts).

## License

Source code, site templates, build tooling, tests, skills, and documentation are licensed under the [MIT License](LICENSE). Generated data and Prime Radiant's original synthesis are licensed under the [Creative Commons Attribution 4.0 International License](https://creativecommons.org/licenses/by/4.0/), with credit to Prime Radiant and a link to <https://primeradiant.com/model-capabilities/>. Prime Radiant claims no ownership of third-party source data and licenses only its original synthesis; see [LICENSE-DATA](LICENSE-DATA) for scope, upstream sources, and exclusions.
