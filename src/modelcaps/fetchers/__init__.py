"""Local HTTP fetchers and Chrome capture ingestion for model-capabilities."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

logger = logging.getLogger(__name__)
_RETRYABLE_STATUS = frozenset({408, 425, 429, 500, 502, 503, 504})


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_with_meta(
    url: str,
    dest: Path,
    client: httpx.Client | None = None,
    *,
    max_attempts: int = 3,
) -> Path:
    """Fetch `url` to `dest` with bounded retries and sibling `.meta.json` (timestamp, SHA-256, ETag)."""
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
        last_exc: Exception | None = None
        for attempt in range(1, max(1, max_attempts) + 1):
            try:
                resp = http.get(url, headers=headers)
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt < max_attempts:
                    time.sleep(min(2.0 * attempt, 5.0))
                    continue
                raise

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

            if resp.status_code in _RETRYABLE_STATUS and attempt < max_attempts:
                time.sleep(min(2.0 * attempt, 5.0))
                continue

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

        assert last_exc is not None
        raise last_exc


def fetch_all(sources_dir: Path, client: httpx.Client | None = None) -> dict[str, Path]:
    """Run all automated HTTP fetchers into `sources_dir` (core feeds required; secondary feeds warn on outage)."""
    from modelcaps.fetchers.aider import fetch_aider
    from modelcaps.fetchers.epoch_ai import fetch_epoch_ai
    from modelcaps.fetchers.lmarena import fetch_lmarena
    from modelcaps.fetchers.models_dev import fetch_models_dev
    from modelcaps.fetchers.openrouter import fetch_openrouter_models
    from modelcaps.fetchers.osworld import fetch_osworld
    from modelcaps.fetchers.tau2 import fetch_tau2
    from modelcaps.fetchers.tbench import fetch_tbench

    cm = nullcontext(client) if client is not None else httpx.Client(timeout=60.0, follow_redirects=True)
    with cm as http:
        md_models, md_api = fetch_models_dev(sources_dir, client=http)
        results: dict[str, Path] = {
            "models_dev_models": md_models,
            "models_dev_api": md_api,
            "epoch_ai": fetch_epoch_ai(sources_dir, client=http),
        }
        for name, fn in (
            ("openrouter", fetch_openrouter_models),
            ("aider", fetch_aider),
            ("tbench", fetch_tbench),
            ("lmarena", fetch_lmarena),
            ("tau2", fetch_tau2),
            ("osworld", fetch_osworld),
        ):
            try:
                results[name] = fn(sources_dir, client=http)
            except (httpx.HTTPError, OSError, ValueError) as exc:
                logger.warning("Optional upstream feed %s failed; continuing without refresh: %s", name, exc)
        return results


__all__ = ["fetch_all", "fetch_with_meta"]
