"""License and attribution metadata for published model-capabilities data."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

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

DATA_LICENSE_TEXT = """Model Capabilities data and synthesis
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
"""


class DataLicense(BaseModel):
    model_config = ConfigDict(extra="forbid")

    spdx: str
    name: str
    url: str
    source: str
    attribution: str
    notice: str


DATA_LICENSE = DataLicense(
    spdx=DATA_LICENSE_SPDX,
    name=DATA_LICENSE_NAME,
    url=DATA_LICENSE_URL,
    source=DATA_SOURCE_URL,
    attribution=ATTRIBUTION,
    notice=NOTICE,
)


def data_license_payload() -> dict[str, str]:
    return DATA_LICENSE.model_dump()
