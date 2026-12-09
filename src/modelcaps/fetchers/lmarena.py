"""Fetcher and parser for LMArena's official CC-BY 4.0 Hugging Face leaderboard dataset."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from contextlib import nullcontext
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from modelcaps.schema import ObservationRecord

logger = logging.getLogger(__name__)

LMARENA_DATASET = "lmarena-ai/leaderboard-dataset"
LMARENA_FILTER_URL = "https://datasets-server.huggingface.co/filter"
LMARENA_PAGE_URL = f"https://huggingface.co/datasets/{LMARENA_DATASET}"
_RETRYABLE = frozenset({408, 425, 429, 500, 502, 503, 504})
_PAGE_SIZE = 100
_MAX_ROWS_PER_BOARD = 1000
_TRAILING_PARENS_RE = re.compile(r"\s*\(([^()]+)\)\s*$")
_EFFORT_WORDS = frozenset({"none", "minimal", "low", "medium", "high", "xhigh", "max", "thinking"})


def _split_model_qualifiers(raw_label: str) -> tuple[str, str, str]:
    """Extract (base_model_name, effort, harness) from trailing parenthetical qualifiers.

    Only strips trailing parentheses when they contain an effort or harness tag
    (e.g. `(Max)`, `(High, 20260813)`, `(xHigh, Codex Harness)`, `(Search, Non-Reasoning)`),
    leaving pure date-only checkpoint suffixes like `(20240620)` untouched.
    """
    m = _TRAILING_PARENS_RE.search(raw_label)
    if not m:
        return raw_label, "default", "default"
    parts = [p.strip() for p in m.group(1).split(",") if p.strip()]
    effort = "default"
    harness = "default"
    recognized_qualifier = False
    for part in parts:
        low = part.lower()
        if low in _EFFORT_WORDS:
            effort = low
            recognized_qualifier = True
        elif low == "non-reasoning":
            effort = "none"
            recognized_qualifier = True
        elif low.startswith("thinking "):
            effort = "thinking"
            recognized_qualifier = True
        elif low == "search":
            harness = "search"
            recognized_qualifier = True
        elif "codex" in low and "harness" in low:
            harness = "codex"
            recognized_qualifier = True
    if not recognized_qualifier:
        return raw_label, "default", "default"
    base = _TRAILING_PARENS_RE.sub("", raw_label).strip()
    return base, effort, harness

# (hf_config, category) -> canonical benchmark name
LMARENA_BOARDS: tuple[tuple[str, str, str], ...] = (
    ("text_style_control", "creative_writing", "LMArena creative_writing"),
    ("text_style_control", "instruction_following", "LMArena instruction_following"),
    ("text_style_control", "industry_writing_and_literature_and_language", "LMArena writing_literature"),
    ("text_style_control", "non_english", "LMArena non_english"),
    ("text_style_control", "coding", "LMArena coding"),
    ("text_style_control", "math", "LMArena math"),
    ("text_style_control", "hard_prompts", "LMArena hard_prompts"),
    ("text_style_control", "industry_legal_and_government", "LMArena legal"),
    ("text_style_control", "industry_medicine_and_healthcare", "LMArena healthcare"),
    ("text_style_control", "industry_business_and_management_and_financial_operations", "LMArena finance_business"),
    ("agent", "overall", "LMArena agent"),
    ("agent_tool_hallucination", "overall", "LMArena agent_tool_hallucination"),
    ("agent_bash_reliability", "overall", "LMArena agent_bash_reliability"),
    ("agent_steerability", "overall", "LMArena agent_steerability"),
    ("vision_style_control", "overall", "LMArena vision"),
    ("vision_style_control", "ocr", "LMArena vision_ocr"),
    ("vision_style_control", "diagram", "LMArena vision_diagram"),
    ("document_style_control", "overall", "LMArena document"),
    ("search_style_control", "overall", "LMArena search"),
    ("webdev", "overall", "LMArena webdev"),
)

_BOARD_KEY_TO_BENCH: dict[str, str] = {
    **{f"{cfg}:{cat}": bench for cfg, cat, bench in LMARENA_BOARDS},
    "agent_tool_efficiency:overall": "LMArena agent_tool_efficiency",
}
_INVERTED_LOWER_IS_BETTER = frozenset({"agent_tool_hallucination:overall"})


def _fetch_board_rows(http: httpx.Client, config: str, category: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    offset = 0
    while offset < _MAX_ROWS_PER_BOARD:
        params = {
            "dataset": LMARENA_DATASET,
            "config": config,
            "split": "latest",
            "where": f"\"category\"='{category}'",
            "offset": str(offset),
            "length": str(_PAGE_SIZE),
        }
        resp: httpx.Response | None = None
        for attempt in range(1, 4):
            try:
                resp = http.get(LMARENA_FILTER_URL, params=params)
            except httpx.HTTPError:
                if attempt < 3:
                    time.sleep(1.5 * attempt)
                    continue
                raise
            if resp.status_code in _RETRYABLE and attempt < 3:
                time.sleep(1.5 * attempt)
                continue
            break
        if resp is None:
            break
        resp.raise_for_status()
        payload = resp.json()
        page_rows = [item["row"] for item in payload.get("rows") or [] if isinstance(item, dict) and isinstance(item.get("row"), dict)]
        if not page_rows:
            break
        rows.extend(page_rows)
        total = payload.get("num_rows_total")
        offset += len(page_rows)
        if not isinstance(total, int) or offset >= total or len(page_rows) < _PAGE_SIZE:
            break
    return rows


def fetch_lmarena(sources_dir: Path, client: httpx.Client | None = None) -> Path:
    """Fetch latest LMArena CC-BY 4.0 boards via HF datasets-server into sources/lmarena/boards.json."""
    dest = sources_dir / "lmarena" / "boards.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    boards: dict[str, list[dict[str, Any]]] = {}

    cm = nullcontext(client) if client is not None else httpx.Client(timeout=45.0, follow_redirects=True)
    with cm as http:
        for config, category, _bench in LMARENA_BOARDS:
            key = f"{config}:{category}"
            try:
                boards[key] = _fetch_board_rows(http, config, category)
            except (httpx.HTTPError, ValueError) as exc:
                logger.warning("LMArena board %s failed; continuing: %s", key, exc)

    if not any(boards.values()):
        raise httpx.HTTPError("LMArena fetch returned no board rows")

    raw_bytes = (json.dumps({"dataset": LMARENA_DATASET, "boards": boards}, indent=2, sort_keys=True) + "\n").encode("utf-8")
    dest.write_bytes(raw_bytes)
    meta = {
        "url": LMARENA_PAGE_URL,
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "boards_count": sum(1 for v in boards.values() if v),
    }
    dest.with_name("boards.json.meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True), encoding="utf-8")
    return dest


def parse_lmarena_boards(payload: dict[str, Any]) -> list[ObservationRecord]:
    """Parse consolidated LMArena HF boards JSON into ObservationRecord rows."""
    boards = payload.get("boards") if isinstance(payload, dict) else {}
    if not isinstance(boards, dict):
        return []

    observations: list[ObservationRecord] = []
    for board_key, rows in sorted(boards.items()):
        bench_name = _BOARD_KEY_TO_BENCH.get(board_key)
        if not bench_name or not isinstance(rows, list):
            continue
        invert = board_key in _INVERTED_LOWER_IS_BETTER
        for row in rows:
            if not isinstance(row, dict):
                continue
            raw_label = str(row.get("model_name") or row.get("model") or "").strip()
            if not raw_label:
                continue
            raw_model_id, effort, harness = _split_model_qualifiers(raw_label)

            elo: float | None = None
            score: float | None = None
            metric = ""
            if isinstance(row.get("rating"), (int, float)):
                elo = float(row["rating"])
                metric = "elo"
            elif isinstance(row.get("index_score"), (int, float)):
                elo = float(row["index_score"])
                metric = "index_score"
            elif isinstance(row.get("score"), (int, float)):
                val = float(row["score"])
                if val > 1.0 and val <= 100.0:
                    val /= 100.0
                if not (0.0 <= val <= 1.0):
                    continue
                score = (1.0 - val) if invert else val
                metric = "fidelity" if invert else "score"
            else:
                continue

            meta: dict[str, Any] = {"raw_model_label": raw_label}
            if row.get("leaderboard_publish_date"):
                meta["publish_date"] = str(row["leaderboard_publish_date"])
            if row.get("vote_count") is not None:
                meta["vote_count"] = row["vote_count"]

            observations.append(
                ObservationRecord(
                    raw_model_id=raw_model_id,
                    benchmark=bench_name,
                    metric=metric,
                    harness=harness,
                    effort=effort,
                    score=score,
                    elo=elo,
                    source="open-evals",
                    source_url=LMARENA_PAGE_URL,
                    metadata=meta,
                )
            )
    return observations
