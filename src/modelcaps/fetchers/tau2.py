"""Fetcher and parser for Sierra's official tau2-bench leaderboard submissions (MIT)."""

from __future__ import annotations

import hashlib
import json
import logging
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from modelcaps.schema import ObservationRecord

logger = logging.getLogger(__name__)

TAU2_RAW_BASE = "https://raw.githubusercontent.com/sierra-research/tau2-bench/main/web/leaderboard/public/submissions"
TAU2_MANIFEST_URL = f"{TAU2_RAW_BASE}/manifest.json"
TAU2_REPO_URL = "https://github.com/sierra-research/tau2-bench"
_KNOWN_EFFORTS = frozenset({"none", "minimal", "low", "medium", "high", "xhigh", "max", "thinking"})


def fetch_tau2(sources_dir: Path, client: httpx.Client | None = None) -> Path:
    """Fetch tau2-bench manifest.json and submission.json files into sources/tau2/submissions.json."""
    dest = sources_dir / "tau2" / "submissions.json"
    dest.parent.mkdir(parents=True, exist_ok=True)

    cm = nullcontext(client) if client is not None else httpx.Client(timeout=30.0, follow_redirects=True)
    with cm as http:
        m_resp = http.get(TAU2_MANIFEST_URL)
        m_resp.raise_for_status()
        manifest = m_resp.json()
        sub_ids = manifest.get("submissions") if isinstance(manifest, dict) else manifest
        if not isinstance(sub_ids, list):
            raise ValueError("Unexpected tau2-bench manifest.json format")

        submissions: list[dict[str, Any]] = []
        for sub_id in sub_ids:
            if not isinstance(sub_id, str) or not sub_id.strip():
                continue
            url = f"{TAU2_RAW_BASE}/{sub_id.strip()}/submission.json"
            try:
                r = http.get(url)
                if r.status_code != 200:
                    continue
                data = r.json()
                if isinstance(data, dict):
                    data.setdefault("id", sub_id.strip())
                    submissions.append(data)
            except (httpx.HTTPError, ValueError) as exc:
                logger.warning("tau2-bench submission %s failed: %s", sub_id, exc)

    raw_bytes = (json.dumps({"submissions": submissions}, indent=2, sort_keys=True) + "\n").encode("utf-8")
    dest.write_bytes(raw_bytes)
    meta = {
        "url": TAU2_MANIFEST_URL,
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "submission_count": len(submissions),
    }
    dest.with_name("submissions.json.meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True), encoding="utf-8")
    return dest


def parse_tau2_submissions(payload: dict[str, Any]) -> list[ObservationRecord]:
    """Parse tau2-bench submission JSON rows into ObservationRecord entries per task domain."""
    subs = payload.get("submissions") if isinstance(payload, dict) else []
    if not isinstance(subs, list):
        return []

    observations: list[ObservationRecord] = []
    for sub in subs:
        if not isinstance(sub, dict):
            continue
        if sub.get("modality") and str(sub["modality"]).strip().lower() != "text":
            continue
        raw_model = str(sub.get("model_name") or "").strip()
        if not raw_model:
            continue
        raw_eff = str(sub.get("reasoning_effort") or "").strip().lower()
        effort = raw_eff if raw_eff in _KNOWN_EFFORTS else "default"

        results = sub.get("results") or {}
        if not isinstance(results, dict):
            continue
        for domain_name, metrics in sorted(results.items()):
            if not isinstance(metrics, dict):
                continue
            p1 = metrics.get("pass_1")
            if not isinstance(p1, (int, float)):
                continue
            score = float(p1) / 100.0 if float(p1) > 1.0 else float(p1)
            if not (0.0 <= score <= 1.0):
                continue
            observations.append(
                ObservationRecord(
                    raw_model_id=raw_model,
                    benchmark="tau2-bench",
                    dataset=str(domain_name).strip(),
                    metric="pass@1",
                    effort=effort,
                    score=score,
                    source="open-evals",
                    source_url=TAU2_REPO_URL,
                    metadata={
                        k: sub[k]
                        for k in ("id", "submission_date", "submitting_organization")
                        if sub.get(k)
                    },
                )
            )
    return observations
