"""Fetcher and parser for OSWorld-V2 official leaderboard JSON (Apache-2.0)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx

from modelcaps.fetchers import fetch_with_meta
from modelcaps.schema import ObservationRecord

OSWORLD_RESULTS_URL = "https://osworld-v2.xlang.ai/static/data/leaderboard/official-results.json"
OSWORLD_SITE_URL = "https://osworld-v2.xlang.ai/"
_KNOWN_EFFORTS = frozenset({"none", "minimal", "low", "medium", "high", "xhigh", "max", "thinking"})


def fetch_osworld(sources_dir: Path, client: httpx.Client | None = None) -> Path:
    """Download OSWorld-V2 official-results.json into sources/osworld/official_results.json."""
    return fetch_with_meta(
        OSWORLD_RESULTS_URL,
        sources_dir / "osworld" / "official_results.json",
        client=client,
    )


def parse_osworld_results(payload: dict[str, Any]) -> list[ObservationRecord]:
    """Parse OSWorld-V2 official results JSON (full dataset, 500-step end-to-end model rows)."""
    results = payload.get("results") if isinstance(payload, dict) else []
    if not isinstance(results, list):
        return []

    observations: list[ObservationRecord] = []
    for row in results:
        if not isinstance(row, dict):
            continue
        if str(row.get("datasetScope") or "").strip().lower() != "full":
            continue
        if row.get("stepBudget") not in (None, 500):
            continue
        raw_model = str(row.get("model") or "").strip()
        if not raw_model or " w/ " in raw_model.lower():
            continue

        bin_acc = row.get("binaryAccuracy")
        if not isinstance(bin_acc, (int, float)):
            continue
        score = float(bin_acc) / 100.0 if float(bin_acc) > 1.0 else float(bin_acc)
        if not (0.0 <= score <= 1.0):
            continue

        raw_eff = str(row.get("reasoning") or "").strip().lower()
        effort = raw_eff if raw_eff in _KNOWN_EFFORTS else "default"
        version = str(row.get("releaseVersion") or "2.0").strip() or "2.0"

        observations.append(
            ObservationRecord(
                raw_model_id=raw_model,
                benchmark="OSWorld",
                version=version,
                metric="binary_accuracy",
                effort=effort,
                score=score,
                source="open-evals",
                source_url=OSWORLD_SITE_URL,
                metadata={
                    k: row[k]
                    for k in ("partialScore", "toolSetting", "stepBudget", "releaseVersion")
                    if row.get(k) is not None
                },
            )
        )
    return observations
