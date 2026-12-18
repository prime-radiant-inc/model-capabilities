# CC BY Data License and MIT Code License Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** License Prime Radiant's generated data and synthesis under CC BY 4.0 and the project's code under MIT, with repo-level license files and in-band attribution in every generated artifact.

**Architecture:** A new `modelcaps.licensing` module is the single source of truth for the CC BY metadata, attribution text, and license text. The compiler adds an optional `license` field to `CapabilitiesDocument`; the site compiler adds it to `frontier.json`, `explorer.json`, and `updates.json`, emits `dist/LICENSE.txt`, and adds attribution to Markdown/HTML artifacts. Root `LICENSE` and `LICENSE-DATA` complete the repo-level licensing.

**Tech Stack:** Python 3.12, Pydantic v2, pytest, hatchling, static HTML/CSS/JS templates.

**Spec:** `docs/superpowers/specs/2026-12-18-cc-by-data-license-design.md`

## Global Constraints

- `capabilities.json` stays `schema_version: 1`; `CapabilitiesDocument` keeps `extra="forbid"` and gains optional `license: DataLicense | None = None`.
- `DATA_SOURCE_URL = "https://primeradiant.com/model-capabilities/"`, `DATA_LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"`, SPDX `"CC-BY-4.0"`.
- Holder string in `LICENSE` and `LICENSE-DATA`: `Copyright (c) 2026 Prime Radiant, Inc.`
- Generated text must not match `BANNED_COPY_RE = re.compile(r"(?:—|\bhonest(?:ly)?\b|\bcrisp\b|\bseamless(?:ly)?\b|\beffortless(?:ly)?\b|\bwhenever you want\b)", re.IGNORECASE)`.
- `capabilities.md` stays between 3000 and 32000 bytes; generated outputs stay byte-for-byte deterministic.
- Keep `dist/app.js` and `dist/styles.css` under MIT; raw `sources/**` and `cards/**/evidence.json` remain excluded from the data license.
- Commit messages end with `Co-authored-by: Evener 15a4cbe (lunaroute/deepseek-4.1-flash-1214) <035GyDHiMvwUKyug0bRPCX@magic-kingdom>`.

## Review Focus

- An existing `dist/capabilities.json` from `main` without a `license` key must validate as a baseline against a new candidate carrying `license`.
- Recompiling must produce identical bytes for every `dist` artifact; no timestamp or date may enter `LICENSE.txt` or attribution prose.
- `LICENSE-DATA` in the repo root and generated `dist/LICENSE.txt` must not drift.
- The deployed `index.html` license link (`./LICENSE.txt`) must resolve to the emitted `dist/LICENSE.txt`, and the `rel="license"` head link must point to CC BY 4.0.
- Every generated JSON artifact must carry the full no-ownership notice, not only a license name or URL.

---

### Task 1: Licensing module, root license files, packaging, README

**Files:**
- Create: `src/modelcaps/licensing.py`
- Create: `LICENSE`
- Create: `LICENSE-DATA`
- Create: `tests/test_licensing.py`
- Modify: `pyproject.toml`
- Modify: `README.md`

**Interfaces:**
- Produces constants: `DATA_LICENSE_URL`, `DATA_LICENSE_NAME`, `DATA_LICENSE_SPDX`, `DATA_SOURCE_URL`, `DATA_LICENSE_ARTIFACT_URL`, `ATTRIBUTION`, `NOTICE`, `DATA_LICENSE_TEXT`.
- Produces Pydantic model `DataLicense` (`extra="forbid"`; fields `spdx`, `name`, `url`, `source`, `attribution`, `notice`: all `str`) and constant `DATA_LICENSE: DataLicense`.
- Produces `data_license_payload() -> dict[str, str]` returning the six fields with the values below.

- [ ] **Step 1: Write the failing tests in `tests/test_licensing.py`**

```python
import re
import tomllib
from pathlib import Path

from modelcaps.licensing import (
    ATTRIBUTION,
    DATA_LICENSE_TEXT,
    NOTICE,
    data_license_payload,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
BANNED_COPY_RE = re.compile(
    r"(?:—|\bhonest(?:ly)?\b|\bcrisp\b|\bseamless(?:ly)?\b|\beffortless(?:ly)?\b|\bwhenever you want\b)",
    re.IGNORECASE,
)


def test_data_license_payload_has_exact_metadata() -> None:
    payload = data_license_payload()
    assert payload == {
        "spdx": "CC-BY-4.0",
        "name": "Creative Commons Attribution 4.0 International",
        "url": "https://creativecommons.org/licenses/by/4.0/",
        "source": "https://primeradiant.com/model-capabilities/",
        "attribution": ATTRIBUTION,
        "notice": NOTICE,
    }
    assert "https://primeradiant.com/model-capabilities/LICENSE.txt" in NOTICE
    assert "claims no ownership of third-party source data" in NOTICE
    assert "Changes were made" in ATTRIBUTION
    assert BANNED_COPY_RE.search(DATA_LICENSE_TEXT) is None


def test_root_license_files() -> None:
    mit = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert mit.startswith("MIT License")
    assert "Copyright (c) 2026 Prime Radiant, Inc." in mit
    data = (REPO_ROOT / "LICENSE-DATA").read_text(encoding="utf-8")
    assert data == DATA_LICENSE_TEXT
    for required in (
        "https://creativecommons.org/licenses/by/4.0/",
        "https://primeradiant.com/model-capabilities/",
        "dist/capabilities.json",
        "cards/**/card.json",
        "rubric/**",
        "overrides/**",
        "sources/**",
        "cards/**/evidence.json",
        "Prime Radiant claims no ownership of third-party benchmark data",
        "LMArena",
        "Epoch AI",
        "models.dev",
    ):
        assert required in data


def test_pyproject_declares_mit_code_license() -> None:
    project = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["license"] == "MIT"
    assert project["project"]["license-files"] == ["LICENSE"]
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `uv run pytest tests/test_licensing.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'modelcaps.licensing'`.

- [ ] **Step 3: Implement the licensing module and repo files**

Implement `src/modelcaps/licensing.py` with these exact values and strings:

```python
DATA_LICENSE_SPDX = "CC-BY-4.0"
DATA_LICENSE_NAME = "Creative Commons Attribution 4.0 International"
DATA_LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
DATA_SOURCE_URL = "https://primeradiant.com/model-capabilities/"
DATA_LICENSE_ARTIFACT_URL = f"{DATA_SOURCE_URL}LICENSE.txt"
ATTRIBUTION = (
    "Model Capabilities by Prime Radiant "
    f"({DATA_SOURCE_URL}), licensed under CC BY 4.0 "
    f"({DATA_LICENSE_URL}). Changes were made: values are aggregated, "
    "normalized, calibrated, and summarized."
)
NOTICE = (
    "Prime Radiant claims no ownership of third-party source data and "
    "licenses only its original synthesis. See "
    f"{DATA_LICENSE_ARTIFACT_URL} for scope and upstream notices."
)
```

Create `DataLicense(BaseModel)` with `ConfigDict(extra="forbid")` and `str` fields `spdx`, `name`, `url`, `source`, `attribution`, `notice`; define `DATA_LICENSE = DataLicense(...)` from those constants; define `data_license_payload()` returning `DATA_LICENSE.model_dump()`.

Write `DATA_LICENSE_TEXT` / `LICENSE-DATA` with this exact content:

```text
Model Capabilities data and synthesis
Copyright (c) 2026 Prime Radiant, Inc.

Prime Radiant licenses its original synthesis in this repository under the
Creative Commons Attribution 4.0 International License (CC BY 4.0):
https://creativecommons.org/licenses/by/4.0/

You are free to share and adapt the licensed material for any purpose,
including commercial purposes, provided you give appropriate credit, provide
a link to the license, and indicate if changes were made.

Suggested attribution:
"Model Capabilities" by Prime Radiant
(https://primeradiant.com/model-capabilities/), licensed under CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/). Changes were made: values
are aggregated, normalized, calibrated, and summarized.

Scope
This license applies to the project's generated data and original synthesis:
dist/capabilities.json, dist/capabilities.md, dist/frontier.json,
dist/explorer.json, dist/updates.json, dist/llms.txt, dist/agents.md,
dist/index.html; cards/**/card.json, cards/**/provenance.json,
cards/**/validation.json; data/**; rubric/**; overrides/**.

Source code and site assets (including dist/app.js, dist/styles.css, the
site templates, build tooling, tests, skills, and documentation) are
licensed under the MIT License in LICENSE instead. For dist/index.html, the
page content and data are CC BY 4.0 and the templates and site code that
produce it are MIT. Gitignored raw captures (sources/** and
cards/**/evidence.json) are not redistributed or licensed.

What is and is not licensed
Prime Radiant claims no ownership of third-party benchmark data, model
metadata, names, or other source material referenced or summarized here.
Underlying facts and source data remain the property of their respective
authors and are not licensed by Prime Radiant. This license covers only
Prime Radiant's original synthesis: selection, arrangement, taxonomy,
derived ratings, summaries, and annotations, to the extent such material is
protected by copyright. Per-model weights licenses reported in model
metadata (for example Apache 2.0 or CC-BY-NC-4.0) describe the model weights
and remain those of their respective rights holders. Prime Radiant makes no
warranty that third-party rights clear any particular reuse.

Upstream sources
- LMArena leaderboard dataset (https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset): CC BY 4.0.
- Epoch AI benchmark data (https://epoch.ai/data/benchmark_data.zip): CC BY 4.0, with attribution to Epoch AI; benchmark questions and answers remain the property of their respective creators.
- models.dev (https://models.dev/): MIT license; per-model weights licenses remain their rights holders' terms.
- Sierra tau2-bench (https://github.com/sierra-research/tau2-bench): MIT license.
- Terminal-Bench (https://www.tbench.ai/): leaderboard data has no stated license; the code repository is Apache-2.0.
- OSWorld-V2 (https://osworld-v2.xlang.ai/): no license stated on the leaderboard page.
- Aider Polyglot leaderboard (https://aider.chat/docs/leaderboards/): no license stated on the leaderboard page.
- OpenRouter models API (https://openrouter.ai/api/v1/models): no data license stated in the API documentation.

Third-party names and marks remain the property of their owners. The
upstream licenses above apply only to the extent their respective rights
holders have authority to license them; Prime Radiant claims no ownership
over third-party source data.
```

Write root `LICENSE` with the standard MIT license text and that copyright line. Add PEP 639 metadata in `pyproject.toml`: `license = "MIT"` and `license-files = ["LICENSE"]`; raise the hatchling build requirement if build validation requires it. Add a README `## License` section with MIT code / CC BY 4.0 data links and the no-ownership disclaimer.

- [ ] **Step 4: Run the test to verify it passes**

Run: `uv run pytest tests/test_licensing.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

Commit `src/modelcaps/licensing.py`, `LICENSE`, `LICENSE-DATA`, `tests/test_licensing.py`, `pyproject.toml`, and `README.md` (with the required trailer).

---

### Task 2: `capabilities.json` schema and compiler metadata

**Files:**
- Modify: `src/modelcaps/schema.py`
- Modify: `src/modelcaps/compiler.py`
- Test: `tests/test_schema.py`

**Interfaces:**
- Consumes: `DataLicense`, `DATA_LICENSE`, `data_license_payload()` from `modelcaps.licensing`.
- Produces: `CapabilitiesDocument.license: DataLicense | None = None`; `compile_capabilities()` sets `license=DATA_LICENSE` so serialized `capabilities.json` has top-level `license`.

- [ ] **Step 1: Write failing tests in `tests/test_schema.py`**

Add tests asserting:

```python
def test_capabilities_document_accepts_optional_data_license(sample_valid_doc) -> None:
    old_doc = CapabilitiesDocument.model_validate(sample_valid_doc)
    assert old_doc.license is None
    licensed = {**sample_valid_doc, "license": data_license_payload()}
    new_doc = CapabilitiesDocument.model_validate(licensed)
    assert new_doc.license is not None
    assert new_doc.license.spdx == "CC-BY-4.0"
    dumped = new_doc.model_dump(mode="json", exclude_none=True)
    assert dumped["license"] == data_license_payload()
```

Also add a rejection test: adding an extra key inside `license` raises `ValidationError`, and the old sample document without `license` still validates.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_schema.py -v`
Expected: FAIL because `CapabilitiesDocument` rejects the unknown `license` key.

- [ ] **Step 3: Implement schema and compiler changes**

In `src/modelcaps/schema.py`, import `DataLicense` from `.licensing` and add `license: DataLicense | None = None` to `CapabilitiesDocument` (keep `extra="forbid"` and `schema_version: Literal[1]`). In `src/modelcaps/compiler.py`, import `DATA_LICENSE` from `.licensing` and pass `license=DATA_LICENSE` when constructing `CapabilitiesDocument`.

- [ ] **Step 4: Run targeted tests**

Run: `uv run pytest tests/test_schema.py tests/test_compiler_and_validator.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

Commit `src/modelcaps/schema.py`, `src/modelcaps/compiler.py`, and `tests/test_schema.py`.

---

### Task 3: Site artifacts, HTML template, and output tests

**Files:**
- Modify: `src/modelcaps/site.py`
- Modify: `src/modelcaps/history.py`
- Modify: `src/modelcaps/web/index.html.tmpl`
- Modify: `src/modelcaps/web/styles.css`
- Test: `tests/test_site.py`
- Test: `tests/test_updates.py`

**Interfaces:**
- Consumes: `ATTRIBUTION`, `DATA_LICENSE_ARTIFACT_URL`, `DATA_LICENSE_TEXT`, `DATA_LICENSE_URL`, `NOTICE`, `data_license_payload()` from `modelcaps.licensing`.
- Produces: `dist/LICENSE.txt` emitted by `compile_site()` after `agents.md`; top-level `license` in `frontier.json`, `explorer.json`, and `updates.json`; attribution/notice footer in `build_agent_markdown`, `build_llms_txt`, and `build_agents_md`; HTML head `rel="license"` and footer license line.

- [ ] **Step 1: Write failing test assertions**

In `tests/test_site.py`, update the pinned lists in both `compile_site` tests to include `"LICENSE.txt"` directly after `"agents.md"`, and add `"LICENSE.txt"` to the `cmd_compile` artifact loop. Add assertions that:

```python
license_text = (out_dir / "LICENSE.txt").read_text(encoding="utf-8")
assert license_text == DATA_LICENSE_TEXT
assert "https://creativecommons.org/licenses/by/4.0/" in license_text
assert "claims no ownership" in license_text
html = (out_dir / "index.html").read_text(encoding="utf-8")
assert '<link rel="license" href="https://creativecommons.org/licenses/by/4.0/">' in html
assert 'href="./LICENSE.txt"' in html
assert "claims no ownership of third-party source data" in html
for name in ("capabilities.md", "llms.txt", "agents.md"):
    text = (out_dir / name).read_text(encoding="utf-8")
    assert "licensed under CC BY 4.0" in text
    assert "https://creativecommons.org/licenses/by/4.0/" in text
    assert "claims no ownership of third-party source data" in text
```

For the calibration-state test, assert `frontier["license"] == data_license_payload()` and `explorer["license"] == data_license_payload()`. In `tests/test_updates.py`, assert `payload["license"] == data_license_payload()` and `updates_doc["license"] == data_license_payload()`.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run pytest tests/test_site.py tests/test_updates.py -v`
Expected: FAIL because `LICENSE.txt` and the `license` keys are missing.

- [ ] **Step 3: Implement site and template changes**

In `src/modelcaps/site.py`: import the licensing constants; add `"license": data_license_payload()` to the return dicts of `build_frontier_payload` and `build_explorer_payload`; append a shared attribution block with `ATTRIBUTION` and `NOTICE` plus CC BY and `DATA_LICENSE_ARTIFACT_URL` links to `build_agent_markdown`, `build_llms_txt`, and `build_agents_md`; in `compile_site`, always write `out_dir / "LICENSE.txt"` with `DATA_LICENSE_TEXT` and append it to `written` immediately after `agents_path`. In `src/modelcaps/history.py`, add `"license": data_license_payload()` to `build_updates_payload`.

In `src/modelcaps/web/index.html.tmpl`, add `<link rel="license" href="https://creativecommons.org/licenses/by/4.0/">` in `<head>` and a footer line with links to CC BY 4.0 and `./LICENSE.txt` containing the attribution and `NOTICE` wording. Add minimal CSS if needed so the footer line wraps cleanly; do not change existing footer links.

- [ ] **Step 4: Run targeted tests**

Run: `uv run pytest tests/test_site.py tests/test_updates.py -v`
Expected: PASS, including banned-copy, determinism, size, and required-substring assertions.

- [ ] **Step 5: Commit**

Commit `src/modelcaps/site.py`, `src/modelcaps/history.py`, `src/modelcaps/web/index.html.tmpl`, `src/modelcaps/web/styles.css`, `tests/test_site.py`, and `tests/test_updates.py`.

---

### Task 4: Regenerate checked-in `dist` artifacts and run full verification

**Files:**
- Modify: `dist/*` (generated)
- Test: full suite

- [ ] **Step 1: Regenerate outputs**

Run: `uv run modelcaps compile`
Expected: `dist/LICENSE.txt` is created and JSON/Markdown/HTML artifacts include the license metadata without changing `data/updates_history.json.gz` or unrelated data.

- [ ] **Step 2: Run full verification**

Run: `uv run pytest -v`
Expected: PASS.

Run: `uv run modelcaps validate`
Expected: PASS (no validation errors).

Run: `git diff --stat` and inspect `dist/` diff; run `uv run modelcaps compile` again and confirm `git diff` for generated files is unchanged (determinism).

- [ ] **Step 3: Commit generated artifacts**

Commit the changed `dist/` files and `dist/LICENSE.txt`.
