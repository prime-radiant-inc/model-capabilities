"""Fetcher and HTML parser for Aider Polyglot leaderboard."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import httpx
from bs4 import BeautifulSoup

from modelcaps.fetchers import fetch_with_meta
from modelcaps.schema import ObservationRecord

AIDER_URL = "https://aider.chat/docs/leaderboards/"
_PARENS_RE = re.compile(r"\s*\(([^()]+)\)\s*$")
_CMD_MODEL_RE = re.compile(r"--model\s+([^\s]+)")
_EFFORT_WORDS = {"none", "minimal", "low", "medium", "high", "xhigh", "max"}


def _parse_num(text: str, *, pct: bool = False) -> float | None:
    cleaned = text.strip().lstrip("$").rstrip("%").replace(",", "").strip()
    if not cleaned:
        return None
    try:
        val = float(cleaned)
        return val / 100.0 if pct else val
    except ValueError:
        return None


def fetch_aider(sources_dir: Path, client: httpx.Client | None = None) -> Path:
    """Download aider.chat leaderboard HTML into sources/aider/leaderboard.html."""
    return fetch_with_meta(AIDER_URL, sources_dir / "aider" / "leaderboard.html", client=client)


def parse_aider_html(html: str) -> list[ObservationRecord]:
    """Parse Aider leaderboard HTML rows preserving effort variants and cost."""
    soup = BeautifulSoup(html, "html.parser")
    if (table := soup.find("table")) is None:
        return []

    headers = [th.get_text(" ", strip=True).lower() for th in table.select("thead th")]
    col = {name: i for i, name in enumerate(headers) if name}
    rows = table.select('tr[id^="main-row-"]') or [
        tr for tr in table.select("tbody tr") if "details-row" not in (tr.get("class") or [])
    ]

    observations: list[ObservationRecord] = []
    for row in rows:
        cells = [td.get_text(" ", strip=True) for td in row.find_all("td")]
        if len(cells) < 3:
            continue
        mi = col.get("model", 1 if len(cells) >= 6 else 0)
        pi, ci = col.get("percent correct", mi + 1), col.get("cost", mi + 2)
        cmdi, cfi, fi = col.get("command", mi + 3), col.get("correct edit format", mi + 4), col.get("edit format", mi + 5)

        display_name = cells[mi] if mi < len(cells) else ""
        score = _parse_num(cells[pi], pct=True) if pi < len(cells) else None
        if not display_name or score is None:
            continue

        cmd_match = _CMD_MODEL_RE.search(cells[cmdi] if cmdi < len(cells) else "")
        raw_model_id = cmd_match.group(1) if cmd_match else _PARENS_RE.sub("", display_name).strip()

        details: dict[str, str] = {}
        if (rid := row.get("id") or "").startswith("main-row-"):
            if (drow := table.find("tr", id=f"details-{rid.removeprefix('main-row-')}")) is not None:
                for li in drow.find_all("li"):
                    if ":" in (raw := li.get_text(" ", strip=True)):
                        k, v = raw.split(":", 1)
                        details[k.strip().lower()] = v.strip()

        paren = _PARENS_RE.search(display_name)
        tag = paren.group(1).strip() if paren else ""
        effort = (details.get("reasoning effort") or "").strip().lower() or (
            tag.lower() if tag.lower() in _EFFORT_WORDS else "default"
        )
        edit_fmt = ((cells[fi] if fi < len(cells) else "") or details.get("edit format") or "").strip()
        variant_parts = [p for p in (edit_fmt, tag if tag.lower() != effort else "") if p]

        metadata: dict[str, Any] = {"display_name": display_name}
        if ci < len(cells) and (cost := _parse_num(cells[ci])) is not None:
            metadata["cost_usd"] = cost
        if cfi < len(cells) and (conf := _parse_num(cells[cfi], pct=True)) is not None:
            metadata["correct_edit_format"] = conf
        if edit_fmt:
            metadata["edit_format"] = edit_fmt
        if "seconds per case" in details and (spc := _parse_num(details["seconds per case"])) is not None:
            metadata["seconds_per_case"] = spc
        if "date" in details:
            metadata["date"] = details["date"]

        observations.append(ObservationRecord(
            raw_model_id=raw_model_id,
            benchmark="Aider Polyglot",
            metric="percent_correct",
            variant_condition="; ".join(variant_parts) if variant_parts else "default",
            harness="aider",
            effort=effort,
            score=score,
            source="aider-polyglot",
            source_url=AIDER_URL,
            metadata=metadata,
        ))
    return observations
