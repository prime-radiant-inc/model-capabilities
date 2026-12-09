"""Fetcher and parser for Epoch AI open benchmark CSVs."""

from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path
from typing import Any

import httpx

from modelcaps.fetchers import fetch_with_meta
from modelcaps.schema import ObservationRecord

EPOCH_ZIP_URL = "https://epoch.ai/data/benchmark_data.zip"
_SCORE_COLS = (
    "Best score (across scorers)", "mean_score", "Accuracy mean", "Accuracy",
    "Pass@1 score", "Pass@1", "Score", "Main score", "Average score", "Overall score",
    "Mean capability", "GDP.pdf score", "Overall (no subtitles)", "Overall", "Average", "Performance",
)
_PERCENT_COLS = ("Percent correct", "Win Rate (%)", "Overall pass (%)", "Average (%)", "% Score")
_KNOWN_EFFORTS = {"none", "minimal", "low", "medium", "high", "xhigh", "max", "thinking"}


def _parse_float(value: Any) -> float | None:
    text = str(value).strip().rstrip("%").strip() if value is not None else ""
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _extract_effort(row: dict[str, str], raw_model_id: str) -> str:
    for col in ("Reasoning effort", "Reasoning level", "Reasoning"):
        val = (row.get(col) or "").strip().lower()
        if val and val != "unknown":
            return val
    if "_" in raw_model_id:
        suffix = raw_model_id.rsplit("_", 1)[-1].strip().lower()
        if suffix in _KNOWN_EFFORTS:
            return suffix
    return "default"


def fetch_epoch_ai(sources_dir: Path, client: httpx.Client | None = None) -> Path:
    """Download Epoch AI benchmark_data.zip and extract CSVs under sources/epoch_ai/."""
    out_dir = sources_dir / "epoch_ai"
    zip_path = fetch_with_meta(EPOCH_ZIP_URL, out_dir / "benchmark_data.zip", client=client)
    csv_dir = out_dir / "csvs"
    csv_dir.mkdir(parents=True, exist_ok=True)
    csv_root = csv_dir.resolve()
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.infolist():
            if member.is_dir() or not member.filename.endswith(".csv"):
                continue
            target = (csv_dir / member.filename).resolve()
            if target.is_relative_to(csv_root):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(zf.read(member.filename))
    return zip_path


def parse_epoch_csv(csv_text: str, benchmark_name: str) -> list[ObservationRecord]:
    """Parse a single Epoch AI benchmark CSV string into ObservationRecord rows."""
    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        return []

    observations: list[ObservationRecord] = []
    for row in reader:
        raw_id = (
            row.get("Model version") or row.get("Model") or row.get("model_version") or row.get("model") or ""
        ).strip()
        if not raw_id:
            continue

        elo = _parse_float(row.get("Arena Score"))
        score: float | None = None
        metric = "Arena Score" if elo is not None else ""
        if elo is None:
            for col in _SCORE_COLS:
                if (val := _parse_float(row.get(col))) is not None:
                    score, metric = val, col
                    break
        if elo is None and score is None:
            for col in _PERCENT_COLS:
                if (val := _parse_float(row.get(col))) is not None:
                    score, metric = val / 100.0, col
                    break
        if elo is None and score is None:
            continue

        source_url = (
            row.get("Source link") or row.get("Source Link") or row.get("Log viewer") or row.get("Source") or ""
        ).strip()
        metadata = {
            k.lower().replace(" ", "_"): v
            for k in ("Organization", "Release date", "stderr", "Accuracy SE", "Cost", "Time per case (seconds)")
            if (v := (row.get(k) or "").strip())
        }
        observations.append(ObservationRecord(
            raw_model_id=raw_id,
            benchmark=benchmark_name,
            metric=metric,
            variant_condition=(row.get("Edit format") or "").strip() or "default",
            harness=(row.get("Agent") or row.get("Harness") or row.get("Scaffold") or "none").strip() or "none",
            effort=_extract_effort(row, raw_id),
            score=score,
            elo=elo,
            source="epoch-ai",
            source_url=source_url if source_url.startswith(("http://", "https://")) else None,
            metadata=metadata,
        ))
    return observations
