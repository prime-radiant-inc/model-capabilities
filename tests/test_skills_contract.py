"""Contract tests for rubric/synthesis_rubric.md and bundled agent skills."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml

from modelcaps.schema import (
    CardFile,
    ChromeCaptureRecord,
    ProvenanceFile,
    ValidationFile,
    load_taxonomy,
    load_vendor_families,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
RUBRIC_PATH = REPO_ROOT / "rubric" / "synthesis_rubric.md"
TAXONOMY_PATH = REPO_ROOT / "rubric" / "taxonomy.yaml"
VENDOR_FAMILIES_PATH = REPO_ROOT / "rubric" / "vendor_families.yaml"

SKILL_NAMES = ("fetch-qualitative", "synthesize-card", "validate-card")
SKILL_PATHS = {name: REPO_ROOT / "skills" / name / "SKILL.md" for name in SKILL_NAMES}


def _parse_frontmatter(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n(.*)$", text, flags=re.DOTALL)
    assert match is not None, f"{path} must begin with YAML frontmatter delimited by ---"
    fm = yaml.safe_load(match.group(1))
    assert isinstance(fm, dict), f"{path} frontmatter must parse as a YAML mapping"
    return fm, match.group(2)


def _extract_json_blocks(markdown_text: str) -> list[dict]:
    blocks = re.findall(r"```json\n(.*?)\n```", markdown_text, flags=re.DOTALL)
    parsed: list[dict] = []
    for raw in blocks:
        obj = json.loads(raw)
        if isinstance(obj, dict):
            parsed.append(obj)
    return parsed


@pytest.mark.parametrize("skill_name", SKILL_NAMES)
def test_skill_exists_with_valid_frontmatter(skill_name: str):
    path = SKILL_PATHS[skill_name]
    assert path.exists(), f"missing skill file: {path}"
    fm, body = _parse_frontmatter(path)
    assert fm.get("name") == skill_name
    desc = fm.get("description")
    assert isinstance(desc, str) and len(desc.strip()) >= 20
    assert body.strip(), f"{path} must contain skill instructions"


def test_synthesis_rubric_covers_all_taxonomy_keys():
    assert RUBRIC_PATH.exists(), f"missing synthesis rubric: {RUBRIC_PATH}"
    text = RUBRIC_PATH.read_text(encoding="utf-8")
    taxonomy = load_taxonomy(TAXONOMY_PATH)

    domain_keys = list(taxonomy["domains"].keys())
    execution_keys = list(taxonomy["execution"].keys())
    assert len(domain_keys) == 14
    assert len(execution_keys) == 6

    for key in domain_keys:
        assert re.search(rf"\b{re.escape(key)}\b", text), f"rubric missing Layer A key: {key}"
    for key in execution_keys:
        assert re.search(rf"\b{re.escape(key)}\b", text), f"rubric missing Layer B key: {key}"

    for tag in (
        *taxonomy["traits"]["speed"],
        *taxonomy["traits"]["cost_tier"],
        *taxonomy["traits"]["verbosity"],
        *taxonomy["traits"]["ergonomics"],
        *taxonomy["traits"]["calibration"],
        *taxonomy["effort_levels"],
        *taxonomy["sources_summary"],
    ):
        assert tag in text, f"rubric missing Layer C / taxonomy value: {tag}"

    # Late-2026 taxonomy and authoring guardrails
    assert "unverified" in text.lower()
    assert "qualitative_domains" in text
    assert "provisional_domains" in text
    assert "100-500+" in text or "multi-hour" in text.lower()


def test_fetch_qualitative_skill_contract():
    _, body = _parse_frontmatter(SKILL_PATHS["fetch-qualitative"])
    assert "sources/chrome/<source_slug>/<vendor>__<model>.json" in body
    assert "gitignored" in body.lower()

    for field in ChromeCaptureRecord.model_fields:
        assert field in body, f"fetch-qualitative skill missing ChromeCaptureRecord field: {field}"

    json_blocks = _extract_json_blocks(body)
    assert json_blocks, "fetch-qualitative skill must include a valid ChromeCaptureRecord JSON example"
    for block in json_blocks:
        ChromeCaptureRecord.model_validate(block)


def test_synthesize_card_skill_contract():
    _, body = _parse_frontmatter(SKILL_PATHS["synthesize-card"])
    assert "cards/<vendor>/<model>/card.json" in body
    assert "cards/<vendor>/<model>/provenance.json" in body
    assert "cards/<vendor>/<model>/evidence.json" in body
    assert "unverified" in body.lower()
    assert "fast_grunt" in body
    assert "cost_tier" in body
    assert "speed" in body

    for field in CardFile.model_fields:
        assert field in body, f"synthesize-card skill missing CardFile field: {field}"
    for field in ProvenanceFile.model_fields:
        assert field in body, f"synthesize-card skill missing ProvenanceFile field: {field}"

    json_blocks = _extract_json_blocks(body)
    card_validated = False
    prov_validated = False
    for block in json_blocks:
        if "sources" in block:
            ProvenanceFile.model_validate(block)
            prov_validated = True
        else:
            CardFile.model_validate(block)
            card_validated = True
    assert card_validated, "synthesize-card skill must include a valid CardFile JSON example"
    assert prov_validated, "synthesize-card skill must include a valid ProvenanceFile JSON example"


def test_validate_card_skill_contract():
    _, body = _parse_frontmatter(SKILL_PATHS["validate-card"])
    assert "rubric/vendor_families.yaml" in body
    assert "cards/<vendor>/<model>/validation.json" in body
    assert "validator_family" in body
    assert "target_family" in body
    assert "rank_projection_sha256" in body
    assert "prose_check_status" in body
    assert "evidence.json" in body

    # Ensure vendor_families.yaml loads cleanly as part of the contract check
    families = load_vendor_families(VENDOR_FAMILIES_PATH)
    assert families["anthropic"] == "anthropic"
    assert families["openai"] == "openai"

    for field in ValidationFile.model_fields:
        assert field in body, f"validate-card skill missing ValidationFile field: {field}"

    json_blocks = _extract_json_blocks(body)
    assert json_blocks, "validate-card skill must include a valid ValidationFile JSON example"
    for block in json_blocks:
        ValidationFile.model_validate(block)
