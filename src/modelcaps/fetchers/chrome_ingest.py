"""Local Chrome capture ingestion for sources/chrome/."""

from __future__ import annotations

import json
from pathlib import Path

from modelcaps.schema import ChromeCaptureRecord


def load_chrome_captures(chrome_dir: Path) -> list[ChromeCaptureRecord]:
    """Load and validate all local Chrome capture JSON files under `chrome_dir`."""
    if not chrome_dir.exists():
        return []

    records: list[ChromeCaptureRecord] = []
    for path in sorted(chrome_dir.rglob("*.json")):
        if path.name.endswith(".meta.json"):
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError(f"expected JSON object in Chrome capture file: {path}")
        if "source_slug" not in payload and path.parent != chrome_dir:
            payload["source_slug"] = path.parent.name
        if "canonical_model_id" not in payload and "__" in path.stem:
            payload["canonical_model_id"] = path.stem.replace("__", "/", 1)
        records.append(ChromeCaptureRecord.model_validate(payload))
    return records
