"""Fetcher and parser for models.dev/models.json and models.dev/api.json."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from pydantic import TypeAdapter, ValidationError

from modelcaps.fetchers import fetch_with_meta
from modelcaps.schema import ModelID, ObservationRecord

MODELS_URL = "https://models.dev/models.json"
API_URL = "https://models.dev/api.json"
_MODEL_ID_ADAPTER = TypeAdapter(ModelID)

_VENDOR_DOMAINS: dict[str, tuple[str, ...]] = {
    "openai": ("openai.com",),
    "anthropic": ("anthropic.com", "claude.com"),
    "google": ("deepmind.google", "blog.google", "ai.google.dev"),
    "xai": ("x.ai",),
    "deepseek": ("deepseek.com",),
    "alibaba": ("qwen.ai", "qwenlm.github.io", "alibabacloud.com"),
    "qwen": ("qwen.ai", "qwenlm.github.io", "alibabacloud.com"),
    "moonshotai": ("kimi.com", "moonshot.cn", "moonshot.ai"),
    "z-ai": ("z.ai", "zhipuai.cn"),
    "minimax": ("minimax.io", "minimaxi.com"),
    "meta": ("meta.com", "llama.com"),
    "mistral": ("mistral.ai",),
    "stepfun": ("stepfun.com",),
    "nvidia": ("nvidia.com",),
    "cohere": ("cohere.com",),
    "amazon": ("amazon.com", "aboutamazon.com", "aws.amazon.com"),
}


def _is_vendor_self_report(canon_id: str, source_url: str | None) -> bool:
    if not source_url or "/" not in canon_id:
        return False
    vendor = canon_id.split("/", 1)[0].lower()
    host = urlparse(source_url).netloc.lower().removeprefix("www.")
    if any(host == d or host.endswith("." + d) for d in _VENDOR_DOMAINS.get(vendor, ())):
        return True
    if host == "huggingface.co":
        parts = [p.lower() for p in urlparse(source_url).path.split("/") if p]
        return bool(parts and parts[0] == vendor)
    return False


def _valid_canon_id(model_id: str) -> str | None:
    try:
        return _MODEL_ID_ADAPTER.validate_python(model_id)
    except ValidationError:
        return None


def fetch_models_dev(sources_dir: Path, client: httpx.Client | None = None) -> tuple[Path, Path]:
    """Download models.dev/models.json and models.dev/api.json into sources/models_dev/."""
    out_dir = sources_dir / "models_dev"
    return (
        fetch_with_meta(MODELS_URL, out_dir / "models.json", client=client),
        fetch_with_meta(API_URL, out_dir / "api.json", client=client),
    )


def parse_models_dev(
    models_json: dict[str, Any], api_json: dict[str, Any]
) -> tuple[dict[str, dict[str, Any]], list[ObservationRecord]]:
    """Parse models.dev canonical catalog, provider pricing, and benchmark rows."""
    providers_by_canon: dict[str, list[dict[str, Any]]] = {}
    for pid, pdata in (api_json or {}).items():
        if not isinstance(pdata, dict):
            continue
        for rid, row in (pdata.get("models") or {}).items():
            if not isinstance(row, dict):
                continue
            canon = row.get("canonical_model_id") or (rid if "/" in str(rid) else f"{pid}/{rid}")
            if canon not in models_json and not row.get("canonical_model_id"):
                continue
            providers_by_canon.setdefault(canon, []).append({
                "provider_id": pdata.get("id") or pid,
                "provider_name": str(pdata.get("name") or pdata.get("id") or pid),
                "provider_model_id": row.get("id") or rid,
                "canonical_model_id": canon,
                "cost": row.get("cost"),
                "limit": row.get("limit"),
                "reasoning_options": row.get("reasoning_options"),
                "status": row.get("status"),
            })

    catalog: dict[str, dict[str, Any]] = {}
    observations: list[ObservationRecord] = []
    for canon_id, mdata in (models_json or {}).items():
        if not isinstance(mdata, dict):
            continue
        valid_canon = _valid_canon_id(canon_id)
        weights_url: str | None = None
        for w in mdata.get("weights") or []:
            if isinstance(w, dict) and isinstance(w.get("url"), str) and w["url"].startswith(("http://", "https://")):
                weights_url = w["url"]
                break
        catalog[canon_id] = {
            "id": mdata.get("id") or canon_id,
            "name": mdata.get("name") or canon_id,
            "description": mdata.get("description") or "",
            "family": mdata.get("family"),
            "release_date": mdata.get("release_date"),
            "last_updated": mdata.get("last_updated"),
            "reasoning": bool(mdata.get("reasoning", False)),
            "tool_call": bool(mdata.get("tool_call", False)),
            "open_weights": bool(mdata.get("open_weights", False)),
            "license": mdata.get("license"),
            "weights_url": weights_url,
            "limit": mdata.get("limit") or {},
            "modalities": mdata.get("modalities") or {},
            "providers": providers_by_canon.get(canon_id, []),
        }
        for bench in mdata.get("benchmarks") or []:
            if not isinstance(bench, dict):
                continue
            name = str(bench.get("name") or "").strip()
            if not name or bench.get("score") is None:
                continue
            try:
                num_val = float(bench["score"])
            except (TypeError, ValueError):
                continue
            metric = str(bench.get("metric") or "").strip()
            source_url = bench.get("source")
            is_elo = metric.lower() == "elo" or name == "GDPval-AA"
            observations.append(ObservationRecord(
                raw_model_id=canon_id,
                canonical_model_id=valid_canon,
                benchmark=name,
                version=str(bench.get("version") or "default").strip() or "default",
                dataset=str(bench.get("dataset") or "default").strip() or "default",
                metric=metric,
                variant_condition=str(bench.get("variant") or "default").strip() or "default",
                harness=str(bench.get("harness") or "none").strip() or "none",
                effort=str(bench.get("effort") or "default").strip() or "default",
                score=None if is_elo else num_val,
                elo=num_val if is_elo else None,
                source="models-dev",
                source_url=str(source_url) if source_url else None,
                is_vendor_self_report=_is_vendor_self_report(canon_id, source_url),
                metadata={"date": bench["date"]} if bench.get("date") is not None else {},
            ))
    return catalog, observations
