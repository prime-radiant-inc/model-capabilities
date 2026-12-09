"""Fetcher and HTML parser for Terminal-Bench (tbench.ai)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import httpx
from bs4 import BeautifulSoup

from modelcaps.fetchers import fetch_with_meta
from modelcaps.schema import ObservationRecord

TBENCH_URL = "https://www.tbench.ai/"
_PARENS_RE = re.compile(r"\s*\(\s*([^()]+?)\s*\)\s*$")
_RATE_RE = re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*%(?:\s*±\s*([0-9]+(?:\.[0-9]+)?)\s*%)?")
_VERSION_RE = re.compile(r"Terminal-Bench\s+(\d+\.\d+)", re.IGNORECASE)
_EFFORT_WORDS = {"none", "minimal", "low", "medium", "high", "xhigh", "max", "thinking"}


def fetch_tbench(sources_dir: Path, client: httpx.Client | None = None) -> Path:
    """Download www.tbench.ai leaderboard HTML into sources/tbench/leaderboard.html."""
    return fetch_with_meta(TBENCH_URL, sources_dir / "tbench" / "leaderboard.html", client=client)


def parse_tbench_html(html: str) -> list[ObservationRecord]:
    """Parse Terminal-Bench HTML leaderboard rows preserving harness per row."""
    soup = BeautifulSoup(html, "html.parser")
    vm = _VERSION_RE.search(soup.get_text(" ", strip=True))
    version = vm.group(1) if vm else "default"

    container = soup.select_one("#terminal-bench-leaderboard-export")
    tables = container.select("table") if container is not None else soup.select("table")
    if not tables:
        return []

    target, headers = tables[0], []
    for tbl in tables:
        hdr = [th.get_text(" ", strip=True).upper() for th in tbl.select("thead th")]
        if "MODEL" in hdr and "AGENT" in hdr:
            target, headers = tbl, hdr
            break
    if not headers:
        headers = [th.get_text(" ", strip=True).upper() for th in target.select("thead th")]

    col = {name: i for i, name in enumerate(headers) if name}
    mi, ai, ri = col.get("MODEL", 1), col.get("AGENT", 2), col.get("RESOLUTION RATE", 3)

    observations: list[ObservationRecord] = []
    for tr in target.select("tbody tr"):
        cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if len(cells) <= max(mi, ai, ri):
            continue
        raw_label = cells[mi].strip()
        rate_match = _RATE_RE.search(cells[ri])
        if not raw_label or not rate_match:
            continue

        effort_match = _PARENS_RE.search(raw_label)
        tag = effort_match.group(1).strip().lower() if effort_match else ""
        is_effort = tag in _EFFORT_WORDS
        raw_model_id = _PARENS_RE.sub("", raw_label).strip() if is_effort else raw_label
        effort = tag if is_effort else "default"
        metadata: dict[str, Any] = {"raw_model_label": raw_label}
        if rate_match.group(2) is not None:
            metadata["ci_half_width"] = float(rate_match.group(2)) / 100.0
        for key, cname, default_i in (("rank", "RANK", 0), ("release_date", "RELEASE DATE", 4), ("tokens", "TOKENS", 5), ("cost", "COST", 6)):
            idx = col.get(cname, default_i)
            if idx < len(cells) and cells[idx].strip():
                metadata[key] = cells[idx].strip()

        observations.append(ObservationRecord(
            raw_model_id=raw_model_id,
            benchmark="Terminal-Bench",
            version=version,
            metric="resolution_rate",
            harness=cells[ai].strip() or "none",
            effort=effort,
            score=float(rate_match.group(1)) / 100.0,
            source="terminal-bench",
            source_url=TBENCH_URL,
            metadata=metadata,
        ))
    return observations
