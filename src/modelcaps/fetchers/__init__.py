"""Local HTTP fetchers and Chrome capture ingestion for model-capabilities."""

from __future__ import annotations

import hashlib
import json
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_with_meta(url: str, dest: Path, client: httpx.Client | None = None) -> Path:
    """Fetch `url` to `dest` with sibling `.meta.json` (timestamp, SHA-256, ETag)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    meta_path = dest.with_name(f"{dest.name}.meta.json")
    headers: dict[str, str] = {}
    existing: dict[str, Any] = {}
    if meta_path.exists() and dest.exists():
        try:
            existing = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            existing = {}
        if isinstance(existing.get("etag"), str) and existing["etag"]:
            headers["If-None-Match"] = existing["etag"]

    cm = nullcontext(client) if client is not None else httpx.Client(timeout=60.0, follow_redirects=True)
    with cm as http:
        resp = http.get(url, headers=headers)
        if resp.status_code == 304 and dest.exists():
            meta = {
                **existing,
                "url": url,
                "fetched_at": _utc_now(),
                "etag": resp.headers.get("etag") or existing.get("etag"),
                "status_code": 304,
            }
            meta_path.write_text(json.dumps(meta, indent=2, sort_keys=True), encoding="utf-8")
            return dest

        resp.raise_for_status()
        dest.write_bytes(resp.content)
        meta = {
            "url": url,
            "fetched_at": _utc_now(),
            "etag": resp.headers.get("etag"),
            "status_code": resp.status_code,
            "sha256": hashlib.sha256(resp.content).hexdigest(),
        }
        meta_path.write_text(json.dumps(meta, indent=2, sort_keys=True), encoding="utf-8")
        return dest


def fetch_all(sources_dir: Path, client: httpx.Client | None = None) -> dict[str, Path]:
    """Run all automated HTTP fetchers into `sources_dir`."""
    from modelcaps.fetchers.aider import fetch_aider
    from modelcaps.fetchers.epoch_ai import fetch_epoch_ai
    from modelcaps.fetchers.models_dev import fetch_models_dev
    from modelcaps.fetchers.openrouter import fetch_openrouter_models
    from modelcaps.fetchers.tbench import fetch_tbench

    cm = nullcontext(client) if client is not None else httpx.Client(timeout=60.0, follow_redirects=True)
    with cm as http:
        md_models, md_api = fetch_models_dev(sources_dir, client=http)
        return {
            "models_dev_models": md_models,
            "models_dev_api": md_api,
            "epoch_ai": fetch_epoch_ai(sources_dir, client=http),
            "openrouter": fetch_openrouter_models(sources_dir, client=http),
            "aider": fetch_aider(sources_dir, client=http),
            "tbench": fetch_tbench(sources_dir, client=http),
        }


__all__ = ["fetch_all", "fetch_with_meta"]
