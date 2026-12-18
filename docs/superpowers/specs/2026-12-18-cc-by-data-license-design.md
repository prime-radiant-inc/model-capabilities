# CC BY 4.0 Data License and MIT Code License

Date: 2026-12-18
Status: proposed, awaiting approval

## Intent

License the project's generated data and original synthesis under CC BY 4.0 with credit to Prime Radiant and a link back to `https://primeradiant.com/model-capabilities/`, while licensing the project's code under MIT. Explicitly state that Prime Radiant claims no ownership of third-party source data and licenses only its own synthesis.

## Goals

- Root-level license files that GitHub and humans can find: `LICENSE` (MIT code) and `LICENSE-DATA` (CC BY 4.0 data and synthesis).
- Deployed `dist/LICENSE.txt` at `https://primeradiant.com/model-capabilities/LICENSE.txt`, generated deterministically by `compile_site`.
- In-band attribution and license links in every generated JSON, Markdown, and HTML artifact.
- Permanent no-ownership disclaimer and upstream-source notice.
- Existing validation, determinism, output-shape, and copy-hygiene tests continue to pass.

## Non-goals

- Tracking individual upstream data licenses per observation or per model in JSON.
- Fetching or committing raw captures (`sources/**`, `cards/**/evidence.json` stay gitignored).
- Changing per-model weights licenses (`card.json` / `ModelEntry.license`). Those describe model weights and remain third-party metadata.
- Adding license headers to every source file.

## Legal check: is it legal under US law?

This is not legal advice. It is a plain-language summary of the relevant US rules and the CC BY 4.0 text; have counsel review if this becomes commercially important.

- US copyright does not protect facts or ideas. 17 U.S.C. § 102(b). In *Feist Publications, Inc. v. Rural Telephone Service Co.*, 499 U.S. 340 (1991), the Supreme Court held that facts are not copyrightable and that a compilation is protected only to the extent of its original selection, coordination, or arrangement; effort alone ("sweat of the brow") does not create protection.
- The US has no sui generis database right. CC BY 4.0 Section 4 covers sui generis database rights only where such rights exist.
- CC BY 4.0 can validly license only rights the licensor has authority to license. "Licensed Rights" is defined as Copyright and Similar Rights "that the Licensor has authority to license." Section 2(a) grants rights only in the Licensed Material as so defined. Section 5 disclaims warranties, including title and non-infringement, and limits liability.
- Therefore, saying "Prime Radiant claims no ownership of source data and licenses only its original synthesis" is coherent: CC BY 4.0 grants only Prime Radiant's own rights, if any, in its selection, arrangement, taxonomy, derived ratings, summaries, and annotations. It does not purport to grant upstream rights.
- Limits: (1) factual outputs may be thin or unprotected, so the grant may be broader in appearance than the enforceable right; (2) if any compiled output reproduces protectable expression from a source (for example verbatim descriptions or benchmark items), that expression remains under the upstream owner's rights and is not sublicensed by our CC BY grant; (3) website terms of service or contracts can restrict fetching or redistribution independently of copyright. Data pages for OpenRouter, Aider, Terminal-Bench, and OSWorld-V2 state no data license; their terms of service were not reviewed for this design.

Good practice that follows from this: publish only derived synthesis, keep raw captures gitignored, identify upstream sources and their known licenses in `LICENSE-DATA`, and include the no-ownership disclaimer in the repo and in each generated artifact's attribution.

## Approaches considered

1. **Repo-level only.** Add `LICENSE`, `LICENSE-DATA`, and README language. Simple, but downloaded JSON/Markdown files would carry no attribution or license link.
2. **In-band only.** Embed metadata in artifacts without root license files. Machine-readable, but GitHub and humans would not see the license, and the repo would appear unlicensed.
3. **Both repo-level and in-band (chosen).** Root license files plus generated `dist/LICENSE.txt` and embedded metadata. Slightly more code and test churn, but every artifact is self-describing and the repo is unambiguous.

## Design

### 1. Repo-level license files

- `LICENSE`: standard MIT license text with `Copyright (c) 2026 Prime Radiant, Inc.` (matches the holder style used in `prime-radiant-inc/llm-proxy`; easy to change before commit). Applies to source code, tests, site templates/assets (`dist/app.js`, `dist/styles.css`), build tooling, skills, and documentation.
- `LICENSE-DATA`: the single authoritative data license and notice file. It states:
  - CC BY 4.0 grant for the project's generated data and original synthesis, with the license link `https://creativecommons.org/licenses/by/4.0/` and source link `https://primeradiant.com/model-capabilities/`.
  - Scope: `dist/capabilities.json`, `dist/capabilities.md`, `dist/frontier.json`, `dist/explorer.json`, `dist/updates.json`, `dist/llms.txt`, `dist/agents.md`, `dist/index.html`; `cards/**/card.json`, `cards/**/provenance.json`, `cards/**/validation.json`; `data/**`; `rubric/**`; `overrides/**`.
  - Exclusions: source code and site assets under MIT (see `LICENSE`); gitignored raw captures `sources/**` and `cards/**/evidence.json` are not redistributed or licensed.
  - No-ownership disclaimer: Prime Radiant claims no ownership of third-party benchmark data, model metadata, names, or other source material; the license covers only Prime Radiant's original synthesis to the extent it is protected by copyright. Per-model weights licenses remain those of their respective rights holders. `dist/index.html` page content/data is CC BY 4.0; the templates and site code that produce it are MIT.
  - Suggested attribution and change indication: "Model Capabilities by Prime Radiant (https://primeradiant.com/model-capabilities/), licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Changes were made: values are aggregated, normalized, calibrated, and summarized."
  - Upstream source list with links and verified license status: LMArena (CC BY 4.0), Epoch AI (CC BY 4.0; benchmark questions/answers remain their creators' property), models.dev (MIT), Sierra tau2-bench (MIT), Terminal-Bench (repo Apache-2.0; site leaderboard data license not stated), OSWorld-V2 (site license not stated), Aider (site license not stated), OpenRouter models API (no data license stated).
- **Call made:** fold `NOTICE.md` into `LICENSE-DATA` so there is one authoritative file and `dist/LICENSE.txt` is self-contained. No separate `NOTICE.md`.
- `pyproject.toml`: add PEP 639 metadata `license = "MIT"` and `license-files = ["LICENSE"]`; bump the hatchling floor if needed for PEP 639 support.
- `README.md`: add a License section summarizing MIT code, CC BY 4.0 data, both links, and the no-ownership disclaimer.

### 2. Generated `dist/LICENSE.txt`

- `compile_site()` always writes `dist/LICENSE.txt` with the same text as `LICENSE-DATA` (no timestamps, so determinism holds).
- Single source of truth: put the license text and metadata constants in `src/modelcaps/licensing.py`. `compile_site` writes `DATA_LICENSE_TEXT`; a test asserts root `LICENSE-DATA` equals `DATA_LICENSE_TEXT` so the two cannot drift.
- Update the pinned output lists in `tests/test_site.py`: append `LICENSE.txt` after `agents.md` (before optional calibration-state outputs). Update both compile paths.

### 3. In-band license metadata

New `src/modelcaps/licensing.py` holds constants and a `DataLicense` Pydantic model (`extra="forbid"`):

- `spdx`: `"CC-BY-4.0"`
- `name`: `"Creative Commons Attribution 4.0 International"`
- `url`: `"https://creativecommons.org/licenses/by/4.0/"`
- `source`: `"https://primeradiant.com/model-capabilities/"`
- `attribution`: `"Model Capabilities by Prime Radiant (https://primeradiant.com/model-capabilities/), licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Changes were made: values are aggregated, normalized, calibrated, and summarized."`
- `notice`: `"Prime Radiant claims no ownership of third-party source data and licenses only its original synthesis. See https://primeradiant.com/model-capabilities/LICENSE.txt for scope and upstream notices."`

JSON artifacts get a top-level `"license"` object with those fields:

- `capabilities.json`: add `license: DataLicense | None = None` to `CapabilitiesDocument` in `src/modelcaps/schema.py`; set it in `compile_capabilities()` in `src/modelcaps/compiler.py`. Keep `schema_version: 1` because the field is additive and optional, so old baseline documents without it still validate under `modelcaps validate --baseline`. `extra="forbid"` remains.
- `frontier.json`: add `"license"` in `build_frontier_payload` (`src/modelcaps/site.py`).
- `explorer.json`: add `"license"` in `build_explorer_payload` (`src/modelcaps/site.py`).
- `updates.json`: add `"license"` in `build_updates_payload` (`src/modelcaps/history.py`).

Markdown and text artifacts get an attribution line containing the attribution, no-ownership notice, and links to CC BY 4.0 and the deployed `LICENSE.txt`:

- `capabilities.md` (via `build_agent_markdown`), `llms.txt` (`build_llms_txt`), and `agents.md` (`build_agents_md`).
- Use the same wording as the HTML footer. Keep all generated prose free of `BANNED_COPY_RE` matches (no em dash, "honest", "crisp", "seamless", "effortless", "whenever you want") and keep `capabilities.md` within its 3000 to 32000 byte test bound (currently ~25.2 KB).

HTML:

- Add `<link rel="license" href="https://creativecommons.org/licenses/by/4.0/">` to `<head>` in `src/modelcaps/web/index.html.tmpl`.
- Add a footer license line (HTML links to `./LICENSE.txt` and CC BY 4.0, with the no-ownership notice). Keep existing footer links and responsive layout working; add a small CSS rule if needed.

### 4. Tests

- Update pinned `compile_site` output lists for `LICENSE.txt` and keep byte-for-byte determinism assertions.
- Assert `dist/LICENSE.txt` contains the CC BY 4.0 link, source URL, and no-ownership disclaimer.
- Assert top-level `license` fields in `capabilities.json`, `frontier.json`, `explorer.json`, and `updates.json`.
- Assert `index.html` includes the `rel="license"` link, footer attribution/disclaimer, and `./LICENSE.txt` link.
- Assert `capabilities.md`, `llms.txt`, and `agents.md` include the attribution/disclaimer and CC BY/license links, while retaining existing required substrings and size bounds.
- Schema tests: old sample document without `license` still validates; document with `license` validates; unknown fields still rejected.
- Validator/drift tests: baseline without `license` validates against a new candidate with `license`.
- Assert root `LICENSE-DATA` equals `DATA_LICENSE_TEXT`, and root `LICENSE` is MIT.

## Verification

Run `uv run pytest -v`, `uv run modelcaps compile`, and `uv run modelcaps validate`. Confirm `git diff --stat`, generated `dist/LICENSE.txt`, and that recompiling produces no diff.

## Open choices for Jesse

None blocking. The holder string is proposed as `Prime Radiant, Inc.` in `LICENSE`/`LICENSE-DATA`; correct it if a different legal name or contributor wording is required.
