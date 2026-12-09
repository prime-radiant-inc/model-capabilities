"""Fetcher and parser for OpenRouter /api/v1/models."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx

from modelcaps.fetchers import fetch_with_meta
from modelcaps.schema import ObservationRecord

OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"


def fetch_openrouter_models(sources_dir: Path, client: httpx.Client | None = None) -> Path:
    """Download openrouter.ai/api/v1/models into sources/openrouter/models.json."""
    return fetch_with_meta(OPENROUTER_MODELS_URL, sources_dir / "openrouter" / "models.json", client=client)


def parse_openrouter_models(
    payload: dict[str, Any],
) -> tuple[dict[str, dict[str, Any]], list[ObservationRecord]]:
    """Extract reasoning.default_effort, pricing, and DesignArena/AA observations."""
    models_meta: dict[str, dict[str, Any]] = {}
    observations: list[ObservationRecord] = []

    for row in payload.get("data") or []:
        if not isinstance(row, dict) or not (model_id := str(row.get("id") or "").strip()):
            continue
        reasoning = row.get("reasoning") or {}
        models_meta[model_id] = {
            "id": model_id,
            "canonical_slug": row.get("canonical_slug"),
            "name": row.get("name") or model_id,
            "context_length": row.get("context_length"),
            "is_open_weight": row.get("is_open_weight"),
            "pricing": row.get("pricing") or {},
            "default_effort": reasoning.get("default_effort"),
            "supported_efforts": list(reasoning.get("supported_efforts") or []),
            "reasoning": reasoning,
        }
        benchmarks = row.get("benchmarks") or {}
        for item in benchmarks.get("design_arena") or []:
            if not isinstance(item, dict) or not (cat := str(item.get("category") or "").strip()):
                continue
            raw_elo, raw_win = item.get("elo"), item.get("win_rate")
            if raw_elo is None and raw_win is None:
                continue
            wr = float(raw_win) if raw_win is not None else None
            observations.append(ObservationRecord(
                raw_model_id=model_id,
                benchmark=f"DesignArena {cat}",
                metric="elo",
                variant_condition=str(item.get("arena") or "default").strip() or "default",
                elo=float(raw_elo) if raw_elo is not None else None,
                win_rate=(wr / 100.0 if wr > 1.0 else wr) if wr is not None else None,
                source="openrouter",
                source_url=OPENROUTER_MODELS_URL,
                metadata={k: item[k] for k in ("arena", "category", "rank") if item.get(k) is not None},
            ))
        aa = benchmarks.get("artificial_analysis") or {}
        if isinstance(aa, dict):
            for key, val in aa.items():
                if val is None or isinstance(val, bool):
                    continue
                try:
                    num = float(val)
                except (TypeError, ValueError):
                    continue
                observations.append(ObservationRecord(
                    raw_model_id=model_id,
                    benchmark=f"Artificial Analysis {key}",
                    metric="index",
                    score=num,
                    source="openrouter",
                    source_url=OPENROUTER_MODELS_URL,
                ))
    return models_meta, observations
