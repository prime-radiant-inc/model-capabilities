from copy import deepcopy
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from modelcaps.licensing import data_license_payload
from modelcaps.schema import (
    CalibrationState,
    CapabilitiesDocument,
    CardFile,
    ChromeCaptureRecord,
    FastGruntCalibration,
    ModelEntry,
    ObservationRecord,
    OverrideFile,
    ProvenanceFile,
    ScopeCalibration,
    Traits,
    ValidationFile,
    load_taxonomy,
    load_vendor_families,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def sample_valid_doc() -> dict:
    return {
        "schema_version": 1,
        "generated_at": "2026-12-08T22:00:00Z",
        "taxonomy_version": "2026-12",
        "models_dev_etag": '"abc123"',
        "aliases": {
            "openai/gpt-6.2-astra-latest": "openai/gpt-6.2-astra",
        },
        "models": {
            "openai/gpt-6.2-astra": {
                "name": "GPT-6.2 Astra",
                "confidence": "established",
                "graded_effort": "high",
                "updated_at": "2026-12-08T22:00:00Z",
                "domains": {
                    "software_eng": "S",
                    "terminal_ops": "S",
                    "architecture": "S",
                    "code_review": "A",
                    "perf_opt": "A",
                    "research_synthesis": "A",
                    "science_math": "A",
                    "cybersecurity": "A",
                    "ui_visual": "B",
                    "writing_creative": "B",
                    "fast_grunt": "C",
                },
                "execution": {
                    "tool_use": "S",
                    "long_horizon": "S",
                    "long_context": "A",
                    "orchestration": "A",
                    "vision_docs": "B",
                },
                "provisional_domains": ["cybersecurity"],
                "qualitative_domains": ["code_review", "architecture", "orchestration"],
                "traits": {
                    "speed": "medium",
                    "cost_tier": "$$$",
                    "verbosity": "moderate",
                    "ergonomics": ["surgical"],
                    "calibration": ["well_calibrated", "high_obedience"],
                },
                "recommended_efforts": {
                    "default": "medium",
                    "architecture": "high",
                    "perf_opt": "medium",
                },
                "effort_notes": (
                    "Medium hits the cost/quality sweet spot for coding and perf_opt at roughly half "
                    "the tokens; step up to high/xhigh for architecture and hard debugging."
                ),
                "summary": (
                    "Top-tier systems coder and planner with strong tool discipline. Utilitarian UI "
                    "taste compared to top visual models, and prone to over-engineering small edits at xhigh/max."
                ),
                "sources_summary": [
                    "models-dev",
                    "epoch-ai",
                    "terminal-bench",
                    "intelligence-ai",
                    "qualitative-synthesis",
                ],
            }
        },
    }


def test_valid_capabilities_document_passes(sample_valid_doc: dict):
    doc = CapabilitiesDocument.model_validate(sample_valid_doc)
    assert doc.schema_version == 1
    assert "openai/gpt-6.2-astra" in doc.models


def test_rejects_utf8_byte_overflow_in_summary_and_effort_notes(sample_valid_doc: dict):
    # 110 multi-byte emojis = 110 chars, 440 UTF-8 bytes > 320 byte limit
    sample_valid_doc["models"]["openai/gpt-6.2-astra"]["summary"] = "🚀" * 110
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(sample_valid_doc)

    sample_valid_doc["models"]["openai/gpt-6.2-astra"]["summary"] = "ok"
    sample_valid_doc["models"]["openai/gpt-6.2-astra"]["effort_notes"] = "é" * 115  # 230 bytes > 220
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(sample_valid_doc)


def test_rejects_utf8_byte_overflow_in_name_and_keys(sample_valid_doc: dict):
    bad_name = deepcopy(sample_valid_doc)
    bad_name["models"]["openai/gpt-6.2-astra"]["name"] = "é" * 45  # 90 UTF-8 bytes > 80
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(bad_name)

    bad_key = deepcopy(sample_valid_doc)
    long_id = "openai/" + ("a" * 154)  # 161 UTF-8 bytes > 160
    bad_key["models"][long_id] = bad_key["models"].pop("openai/gpt-6.2-astra")
    bad_key["aliases"] = {"openai/gpt-6.2-astra-latest": long_id}
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(bad_key)


def test_rejects_alias_collision_and_dangling_alias(sample_valid_doc: dict):
    sample_valid_doc["aliases"] = {"openai/gpt-6.2-astra": "openai/gpt-6.2-astra"}
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(sample_valid_doc)

    sample_valid_doc["aliases"] = {"openai/missing-alias": "openai/does-not-exist"}
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(sample_valid_doc)


def test_rejects_overlapping_provisional_and_qualitative_domains(sample_valid_doc: dict):
    entry = sample_valid_doc["models"]["openai/gpt-6.2-astra"]
    entry["provisional_domains"] = ["code_review"]
    entry["qualitative_domains"] = ["code_review"]
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(sample_valid_doc)


def test_rejects_provisional_or_qualitative_domain_missing_tier(sample_valid_doc: dict):
    entry = sample_valid_doc["models"]["openai/gpt-6.2-astra"]
    entry["provisional_domains"] = ["computer_use"]  # not present in execution
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(sample_valid_doc)

    entry["provisional_domains"] = []
    entry["qualitative_domains"] = ["office_deliverables"]  # not present in domains
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(sample_valid_doc)


def test_rejects_off_effort_and_unprofiled_confidence(sample_valid_doc: dict):
    entry = sample_valid_doc["models"]["openai/gpt-6.2-astra"]
    entry["recommended_efforts"] = {"default": "off"}
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(sample_valid_doc)

    entry["recommended_efforts"] = {"default": "medium"}
    entry["confidence"] = "unprofiled"
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(sample_valid_doc)


def test_rejects_invalid_timestamps_schema_version_and_empty_models(sample_valid_doc: dict):
    bad_ver = deepcopy(sample_valid_doc)
    bad_ver["schema_version"] = 2
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(bad_ver)

    bad_ts = deepcopy(sample_valid_doc)
    bad_ts["generated_at"] = "2026-13-40T22:00:00Z"
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(bad_ts)

    bad_offset = deepcopy(sample_valid_doc)
    bad_offset["models"]["openai/gpt-6.2-astra"]["updated_at"] = "2026-12-08T22:00:00+02:00"
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(bad_offset)

    empty_models = deepcopy(sample_valid_doc)
    empty_models["models"] = {}
    empty_models["aliases"] = {}
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(empty_models)


def test_rejects_invalid_model_key_format_and_closed_enums(sample_valid_doc: dict):
    bad_id = deepcopy(sample_valid_doc)
    bad_id["models"]["OpenAI/bad"] = bad_id["models"].pop("openai/gpt-6.2-astra")
    bad_id["aliases"] = {}
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(bad_id)

    bad_domain = deepcopy(sample_valid_doc)
    bad_domain["models"]["openai/gpt-6.2-astra"]["domains"]["multi_agent"] = "S"
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(bad_domain)

    bad_src = deepcopy(sample_valid_doc)
    bad_src["models"]["openai/gpt-6.2-astra"]["sources_summary"] = ["unknown-source"]
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(bad_src)

    dup_erg = deepcopy(sample_valid_doc)
    dup_erg["models"]["openai/gpt-6.2-astra"]["traits"]["ergonomics"] = ["surgical", "surgical"]
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(dup_erg)


def test_internal_pipeline_models_round_trip():
    obs = ObservationRecord(
        raw_model_id="openai/gpt-5",
        canonical_model_id="openai/gpt-5",
        benchmark="Terminal-Bench",
        version="4.1",
        dataset="default",
        metric="resolved_rate",
        variant_condition="default",
        harness="Codex",
        effort="high",
        score=0.72,
        source="terminal-bench",
    )
    assert obs.score == 0.72

    chrome = ChromeCaptureRecord(
        canonical_model_id="anthropic/claude-fable-5-2",
        source_slug="artificial-analysis",
        source_url="https://artificialanalysis.ai/models/claude-fable-5-2",
        captured_at="2026-12-08T22:00:00Z",
        raw_markdown_path="sources/chrome/artificial-analysis/anthropic__claude-fable-5-2.md",
        effort_observations=[{"effort": "high", "tokens_per_sec": 74.0}],
        qualitative_notes=["Strong tool reliability"],
    )
    assert chrome.source_slug == "artificial-analysis"

    cal = CalibrationState(
        calibrated_at="2026-12-08T22:00:00Z",
        scopes={
            "software_eng": ScopeCalibration(
                scope="software_eng",
                status="calibrated",
                anchored=True,
                mu_prior=140.0,
                sigma_prior=10.0,
                items={"b1": {"d": 135.0, "log_alpha": 0.1, "log_phi": 3.0}},
                l_theta=[[0.1, 0.0, 0.0], [0.0, 0.1, 0.0], [0.0, 0.0, 0.1]],
                item_order=["b1"],
                fitted_membership=["openai/gpt-5"],
                graded_efforts={"openai/gpt-5": "high"},
                cutoffs={"S": 152.0, "A": 143.0, "B": 134.0},
                leader={"c_hat": 156.0, "se": 1.8},
            )
        },
        fast_grunt=FastGruntCalibration(
            price_cdf=[-1.0, 0.0, 1.0],
            speed_cdf=None,
            floor_cdf=[130.0, 140.0, 150.0],
            cutoffs={"S": 0.85, "A": 0.60, "B": 0.25},
        ),
    )
    assert cal.scopes["software_eng"].anchored is True

    card = CardFile(
        canonical_model_id="openai/gpt-6.2-astra",
        verbosity="moderate",
        ergonomics=["surgical"],
        calibration=["well_calibrated"],
        recommended_efforts={"default": "medium"},
        effort_notes="Medium hits the sweet spot.",
        summary="Strong systems coder.",
        domains={"code_review": "A"},
        execution={"orchestration": "A"},
        qualitative_domains=["code_review", "orchestration"],
        sources_summary=["qualitative-synthesis"],
    )
    assert card.verbosity == "moderate"

    prov = ProvenanceFile(
        canonical_model_id="openai/gpt-6.2-astra",
        sources=[
            {
                "source_url": "https://openai.com/index/gpt-6-2-astra",
                "source_type": "release_notes",
                "fetched_at": "2026-12-08T22:00:00Z",
                "license_class": "public_web",
            }
        ],
    )
    assert len(prov.sources) == 1

    val = ValidationFile(
        canonical_model_id="openai/gpt-6.2-astra",
        card_sha256="a" * 64,
        provenance_sha256="b" * 64,
        rank_projection_sha256="c" * 64,
        prose_check_status="pass",
        validator_model="anthropic/claude-opus-5",
        validator_family="anthropic",
        target_family="openai",
        status="pass",
        checked_at="2026-12-08T22:00:00Z",
        issues=[],
    )
    assert val.validator_family != val.target_family

    ovr = OverrideFile(
        canonical_model_id="openai/gpt-6.2-astra",
        reason="Verified throughput regression after provider quantization fix",
        traits=Traits(speed="fast"),
    )
    assert ovr.traits is not None and ovr.traits.speed == "fast"

    with pytest.raises(ValidationError):
        OverrideFile(canonical_model_id="openai/gpt-6.2-astra", reason="   ")


def test_load_taxonomy_and_load_vendor_families_from_rubric():
    taxonomy = load_taxonomy(REPO_ROOT / "rubric" / "taxonomy.yaml")
    assert taxonomy["taxonomy_version"] == "2026-12"
    assert len(taxonomy["domains"]) == 14
    assert len(taxonomy["execution"]) == 6
    assert "orchestration" in taxonomy["execution"]
    assert "long_horizon" in taxonomy["execution"]

    families = load_vendor_families(REPO_ROOT / "rubric" / "vendor_families.yaml")
    for expected_vendor in [
        "anthropic",
        "openai",
        "google",
        "xai",
        "deepseek",
        "alibaba",
        "meta",
        "mistral",
        "zhipu",
        "moonshot",
        "minimax",
        "amazon",
        "stepfun",
        "cohere",
        "nvidia",
    ]:
        assert expected_vendor in families
    assert families["moonshotai"] == families["moonshot"]
    assert families["zhipuai"] == families["zhipu"]


def test_card_file_rejects_fast_grunt_and_unlisted_qualitative_domain():
    with pytest.raises(ValidationError):
        CardFile(
            canonical_model_id="openai/gpt-6.2-astra",
            domains={"fast_grunt": "A"},
            qualitative_domains=["fast_grunt"],
        )
    with pytest.raises(ValidationError):
        CardFile(
            canonical_model_id="openai/gpt-6.2-astra",
            domains={"code_review": "A"},
            qualitative_domains=[],
        )


def test_rubric_yamls_conform_to_closed_sets():
    taxonomy = load_taxonomy(REPO_ROOT / "rubric" / "taxonomy.yaml")
    valid_irt_domains = (set(taxonomy["domains"]) - {"fast_grunt"}) | set(taxonomy["execution"]) | {"global"}
    effort_vocab = set(taxonomy["effort_levels"])

    bmap = yaml.safe_load((REPO_ROOT / "rubric" / "benchmark_map.yaml").read_text(encoding="utf-8"))
    assert bmap["benchmarks"]
    for bench_name, cfg in bmap["benchmarks"].items():
        assert cfg["domains"], f"{bench_name} has no domains"
        assert set(cfg["domains"]).issubset(valid_irt_domains), f"{bench_name} invalid domains"
        assert cfg["scale_type"] in {"accuracy", "elo", "index"}
        assert isinstance(cfg["harness_sensitive"], bool)
        assert 0.0 <= cfg["floor"] < 1.0

    aliases = yaml.safe_load((REPO_ROOT / "rubric" / "aliases.yaml").read_text(encoding="utf-8"))["aliases"]
    for alias_id, canon_id in aliases.items():
        assert alias_id != canon_id
        assert "/" in alias_id and "/" in canon_id

    eff_defaults = yaml.safe_load((REPO_ROOT / "rubric" / "effort_defaults.yaml").read_text(encoding="utf-8"))["effort_defaults"]
    for model_id, eff in eff_defaults.items():
        assert "/" in model_id
        assert eff in effort_vocab


def test_benchmark_map_preserves_distinct_versions_and_variants():
    bmap = yaml.safe_load((REPO_ROOT / "rubric" / "benchmark_map.yaml").read_text(encoding="utf-8"))[
        "benchmarks"
    ]
    assert "Terminal-Bench 4.1" in bmap

    def identity_tuple(key: str) -> tuple[str, str, str]:
        cfg = bmap[key]
        return (
            cfg.get("canonical_name", key),
            str(cfg.get("default_version", "default")),
            str(cfg.get("default_variant", "default")),
        )

    tbench_identities = {
        identity_tuple("Terminal-Bench"),
        identity_tuple("Terminal Bench 2.0"),
        identity_tuple("Terminal Bench 2.1"),
        identity_tuple("Terminal-Bench 4.1"),
    }
    assert len(tbench_identities) == 4
    assert identity_tuple("Terminal Bench 2.1") == identity_tuple("Terminal-Bench 2.1")

    assert identity_tuple("Toolathlon") != identity_tuple("Toolathlon-Verified")
    assert identity_tuple("OSWorld") != identity_tuple("OSWorld-Verified")

    seen: dict[tuple[str, str, str], list[str]] = {}
    for key in bmap:
        seen.setdefault(identity_tuple(key), []).append(key)
    for ident, keys in seen.items():
        if len(keys) > 1:
            # Only pure punctuation/case aliases or explicit abbreviation SWE-MM may share an identity tuple.
            norm = {"".join(ch for ch in k.lower() if ch.isalnum()) for k in keys}
            assert len(norm) == 1 or set(keys) == {"SWE-Bench Multimodal", "SWE-MM"}, (
                f"Distinct benchmarks collapsed onto {ident}: {keys}"
            )


def test_capabilities_document_accepts_optional_data_license(sample_valid_doc) -> None:
    old_doc = CapabilitiesDocument.model_validate(sample_valid_doc)
    assert old_doc.license is None

    licensed = {**sample_valid_doc, "license": data_license_payload()}
    new_doc = CapabilitiesDocument.model_validate(licensed)
    assert new_doc.license is not None
    assert new_doc.license.spdx == "CC-BY-4.0"
    dumped = new_doc.model_dump(mode="json", exclude_none=True)
    assert dumped["license"] == data_license_payload()


def test_capabilities_document_rejects_unknown_license_field(sample_valid_doc) -> None:
    bad = {
        **sample_valid_doc,
        "license": {**data_license_payload(), "extra": "not-allowed"},
    }
    with pytest.raises(ValidationError):
        CapabilitiesDocument.model_validate(bad)
