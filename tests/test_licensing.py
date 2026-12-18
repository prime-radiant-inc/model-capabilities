import re
import tomllib
from pathlib import Path

from modelcaps.licensing import (
    ATTRIBUTION,
    DATA_LICENSE_TEXT,
    NOTICE,
    data_license_payload,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
BANNED_COPY_RE = re.compile(
    r"(?:—|\bhonest(?:ly)?\b|\bcrisp\b|\bseamless(?:ly)?\b|\beffortless(?:ly)?\b|\bwhenever you want\b)",
    re.IGNORECASE,
)


def test_data_license_payload_has_exact_metadata() -> None:
    payload = data_license_payload()
    assert payload == {
        "spdx": "CC-BY-4.0",
        "name": "Creative Commons Attribution 4.0 International",
        "url": "https://creativecommons.org/licenses/by/4.0/",
        "source": "https://primeradiant.com/model-capabilities/",
        "attribution": ATTRIBUTION,
        "notice": NOTICE,
    }
    assert "https://primeradiant.com/model-capabilities/LICENSE.txt" in NOTICE
    assert "claims no ownership of third-party source data" in NOTICE
    assert "Changes were made" in ATTRIBUTION
    assert BANNED_COPY_RE.search(DATA_LICENSE_TEXT) is None


def test_root_license_files() -> None:
    mit = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert mit.startswith("MIT License")
    assert "Copyright (c) 2026 Prime Radiant, Inc." in mit
    data = (REPO_ROOT / "LICENSE-DATA").read_text(encoding="utf-8")
    assert data == DATA_LICENSE_TEXT
    for required in (
        "https://creativecommons.org/licenses/by/4.0/",
        "https://primeradiant.com/model-capabilities/",
        "dist/capabilities.json",
        "cards/**/card.json",
        "rubric/**",
        "overrides/**",
        "sources/**",
        "cards/**/evidence.json",
        "Prime Radiant claims no ownership of third-party benchmark data",
        "LMArena",
        "Epoch AI",
        "models.dev",
    ):
        assert required in data


def test_pyproject_declares_mit_code_license() -> None:
    project = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["license"] == "MIT"
    assert project["project"]["license-files"] == ["LICENSE"]
    assert project["build-system"]["requires"] == ["hatchling>=1.27"]
