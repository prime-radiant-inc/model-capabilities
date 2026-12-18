"""Tests for deterministic compilation, validation gates, prose hygiene, and drift guard."""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path

import pytest

from modelcaps.cli import main as cli_main
from modelcaps.compiler import compile_capabilities, compute_rank_projection_sha256
from modelcaps.licensing import data_license_payload
from modelcaps.schema import (
    CalibrationState,
    CapabilitiesDocument,
    FastGruntCalibration,
    ScopeCalibration,
    load_calibration_state,
    save_calibration_state,
)
from modelcaps.validator import validate_repo


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _make_scope(
    scope: str,
    estimates: dict[str, tuple[str, float, float, int]],
    cutoffs: dict[str, float],
    leader: dict[str, float] | None = None,
) -> ScopeCalibration:
    est_map = {}
    graded = {}
    membership = []
    for cid, (eff, c_hat, se, n_unsat) in estimates.items():
        membership.append(cid)
        graded[cid] = eff
        est_map[f"{cid}|{eff}"] = {
            "canonical_model_id": cid,
            "effort": eff,
            "c_hat": c_hat,
            "se": se,
            "n_unsaturated": n_unsat,
        }
    return ScopeCalibration(
        scope=scope,
        status="calibrated",
        anchored=True,
        estimates=est_map,
        fitted_membership=sorted(membership),
        graded_efforts=graded,
        cutoffs=cutoffs,
        leader=leader,
    )


def _write_validated_card(
    repo_root: Path,
    cal_state: CalibrationState,
    cid: str,
    card_data: dict,
    *,
    validator_model: str = "anthropic/claude-opus-4-6",
    validator_family: str = "anthropic",
    target_family: str | None = None,
    corrupt_card_sha: bool = False,
    stale_rank_sha: bool = False,
) -> Path:
    vendor, model = cid.split("/", 1)
    card_dir = repo_root / "cards" / vendor / model
    card_dir.mkdir(parents=True, exist_ok=True)

    card_path = card_dir / "card.json"
    prov_path = card_dir / "provenance.json"
    val_path = card_dir / "validation.json"

    card_bytes = json.dumps(card_data, indent=2, sort_keys=True).encode("utf-8")
    card_path.write_bytes(card_bytes)

    prov_data = {
        "canonical_model_id": cid,
        "sources": [
            {
                "source_url": "https://models.dev/models.json",
                "source_type": "catalog",
                "fetched_at": "2026-12-08T22:00:00Z",
                "license_class": "open-metadata",
                "notes": "Used for model identity and release metadata.",
            }
        ],
    }
    prov_bytes = json.dumps(prov_data, indent=2, sort_keys=True).encode("utf-8")
    prov_path.write_bytes(prov_bytes)

    rank_sha = (
        "0" * 64 if stale_rank_sha else compute_rank_projection_sha256(cal_state, cid)
    )
    val_data = {
        "canonical_model_id": cid,
        "card_sha256": ("f" * 64) if corrupt_card_sha else _sha256_bytes(card_bytes),
        "provenance_sha256": _sha256_bytes(prov_bytes),
        "rank_projection_sha256": rank_sha,
        "prose_check_status": "pass",
        "validator_model": validator_model,
        "validator_family": validator_family,
        "target_family": target_family or vendor,
        "status": "pass",
        "checked_at": "2026-12-08T22:05:00Z",
        "issues": [],
    }
    val_path.write_text(json.dumps(val_data, indent=2, sort_keys=True), encoding="utf-8")
    return card_dir


def test_compile_strips_phase2_owned_key_from_qualitative_domains(tmp_path: Path):
    cid = "openai/gpt-6"
    cal_state = CalibrationState(
        calibrated_at="2026-12-08T22:00:00Z",
        scopes={
            "global": _make_scope(
                "global",
                {cid: ("high", 145.0, 2.0, 5)},
                {"S": 150.0, "A": 142.0, "B": 134.0},
            ),
            # code_review has < 2 unsat -> provisional_domains includes "code_review" with tier "B"
            "code_review": _make_scope(
                "code_review",
                {cid: ("high", 136.0, 3.0, 1)},
                {"S": 150.0, "A": 142.0, "B": 134.0},
            ),
        },
        operational={
            cid: {
                "name": "GPT-6",
                "graded_effort": "high",
                "blended_price": 5.0,
                "sources_summary": ["models-dev", "epoch-ai"],
            }
        },
    )

    _write_validated_card(
        tmp_path,
        cal_state,
        cid,
        {
            "canonical_model_id": cid,
            "verbosity": "moderate",
            "ergonomics": ["surgical"],
            "calibration": ["well_calibrated"],
            "domains": {"code_review": "A"},
            "qualitative_domains": ["code_review"],
            "summary": "Balanced coding model with steady instruction following.",
            "sources_summary": ["qualitative-synthesis"],
        },
    )

    out_path = tmp_path / "dist" / "capabilities.json"
    doc = compile_capabilities(
        cal_state=cal_state,
        cards_dir=tmp_path / "cards",
        overrides_dir=tmp_path / "overrides",
        aliases={},
        out_path=out_path,
    )

    entry = doc.models[cid]
    assert entry.domains["code_review"] == "B"
    assert entry.provisional_domains == ["code_review"]
    assert entry.qualitative_domains == []

    # Validate repo passes with zero errors
    errors = validate_repo(tmp_path)
    assert errors == []


def test_compile_applies_verbosity_bump_and_override_before_fast_grunt_cap(tmp_path: Path):
    cal_state = CalibrationState(
        calibrated_at="2026-12-08T22:00:00Z",
        scopes={
            "global": _make_scope(
                "global",
                {
                    "openai/model-a": ("medium", 145.0, 2.0, 5),
                    "openai/model-b": ("medium", 145.0, 2.0, 5),
                    "openai/model-c": ("medium", 145.0, 2.0, 5),
                },
                {"S": 150.0, "A": 142.0, "B": 134.0},
            ),
            "software_eng": _make_scope(
                "software_eng",
                {
                    "openai/model-a": ("medium", 146.0, 2.0, 3),
                    "openai/model-b": ("medium", 146.0, 2.0, 3),
                    "openai/model-c": ("medium", 146.0, 2.0, 3),
                },
                {"S": 150.0, "A": 142.0, "B": 134.0},
            ),
        },
        fast_grunt=FastGruntCalibration(
            price_cdf=[-2.5, -1.5, -0.5, 1.0],
            speed_cdf=[30.0, 60.0, 110.0, 160.0],
            floor_cdf=[130.0, 140.0, 145.0, 150.0],
            cutoffs={"S": 0.80, "A": 0.60, "B": 0.35},
        ),
        operational={
            # (a) $$$ ($10) + fast (140 tok/s) -> Phase 2 fast_grunt is B/A, but verbose bumps $$$ -> $$$$ -> capped at C
            "openai/model-a": {
                "name": "Model A",
                "graded_effort": "medium",
                "blended_price": 10.0,
                "tok_per_sec": 140.0,
                "sources_summary": ["models-dev"],
            },
            # (b) $$ ($2) + fast (140 tok/s) -> Phase 2 fast_grunt is A/S, override sets cost_tier="$$$$" -> capped at C
            "openai/model-b": {
                "name": "Model B",
                "graded_effort": "medium",
                "blended_price": 2.0,
                "tok_per_sec": 140.0,
                "sources_summary": ["models-dev"],
            },
            # (c) $$$ ($10) + verbose -> $$$$, plus override explicitly sets fast_grunt="A" -> override wins
            "openai/model-c": {
                "name": "Model C",
                "graded_effort": "medium",
                "blended_price": 10.0,
                "tok_per_sec": 140.0,
                "sources_summary": ["models-dev"],
            },
        },
    )

    _write_validated_card(
        tmp_path,
        cal_state,
        "openai/model-a",
        {
            "canonical_model_id": "openai/model-a",
            "verbosity": "verbose",
            "summary": "Thorough model with detailed explanations.",
            "sources_summary": ["qualitative-synthesis"],
        },
    )
    _write_validated_card(
        tmp_path,
        cal_state,
        "openai/model-b",
        {
            "canonical_model_id": "openai/model-b",
            "verbosity": "moderate",
            "summary": "Fast mid-priced model before billing tier override.",
            "sources_summary": ["qualitative-synthesis"],
        },
    )
    _write_validated_card(
        tmp_path,
        cal_state,
        "openai/model-c",
        {
            "canonical_model_id": "openai/model-c",
            "verbosity": "verbose",
            "summary": "Verbose model explicitly tuned for triage via override.",
            "sources_summary": ["qualitative-synthesis"],
        },
    )

    overrides_dir = tmp_path / "overrides"
    overrides_dir.mkdir(parents=True, exist_ok=True)
    (overrides_dir / "model-b.yaml").write_text(
        "\n".join(
            [
                "canonical_model_id: openai/model-b",
                'reason: "Enterprise tier pricing puts effective spend in $$$$."',
                "traits:",
                '  cost_tier: "$$$$"',
            ]
        ),
        encoding="utf-8",
    )
    (overrides_dir / "model-c.yaml").write_text(
        "\n".join(
            [
                "canonical_model_id: openai/model-c",
                'reason: "Verified fast triage throughput with concise system wrapper."',
                "domains:",
                '  fast_grunt: "A"',
            ]
        ),
        encoding="utf-8",
    )

    doc = compile_capabilities(
        cal_state=cal_state,
        cards_dir=tmp_path / "cards",
        overrides_dir=overrides_dir,
        aliases={},
        out_path=tmp_path / "dist" / "capabilities.json",
    )

    assert doc.models["openai/model-a"].traits is not None
    assert doc.models["openai/model-a"].traits.cost_tier == "$$$$"
    assert doc.models["openai/model-a"].domains["fast_grunt"] == "C"

    assert doc.models["openai/model-b"].traits is not None
    assert doc.models["openai/model-b"].traits.cost_tier == "$$$$"
    assert doc.models["openai/model-b"].domains["fast_grunt"] == "C"

    assert doc.models["openai/model-c"].traits is not None
    assert doc.models["openai/model-c"].traits.cost_tier == "$$$$"
    assert doc.models["openai/model-c"].domains["fast_grunt"] == "A"

    assert validate_repo(tmp_path) == []


def test_validator_rejects_same_family_or_stale_card_digest_but_warns_on_rank_drift(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
):
    cid = "openai/gpt-6"
    cal_state = CalibrationState(
        calibrated_at="2026-12-08T22:00:00Z",
        scopes={
            "global": _make_scope(
                "global",
                {cid: ("high", 145.0, 2.0, 5)},
                {"S": 150.0, "A": 142.0, "B": 134.0},
            )
        },
        operational={cid: {"name": "GPT-6", "graded_effort": "high"}},
    )
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "calibration_state.json").write_text(
        cal_state.model_dump_json(indent=2), encoding="utf-8"
    )

    card_payload = {
        "canonical_model_id": cid,
        "verbosity": "moderate",
        "summary": "Reliable coding model with consistent tool calling.",
        "sources_summary": ["qualitative-synthesis"],
    }

    # Case 1: rank_projection_sha256 drift -> warning only, zero errors
    _write_validated_card(
        tmp_path,
        cal_state,
        cid,
        card_payload,
        validator_model="anthropic/claude-opus-4-6",
        validator_family="anthropic",
        stale_rank_sha=True,
    )
    compile_capabilities(
        cal_state,
        tmp_path / "cards",
        tmp_path / "overrides",
        {},
        tmp_path / "dist" / "capabilities.json",
    )
    with caplog.at_level(logging.WARNING):
        errors = validate_repo(tmp_path)
    assert errors == []
    assert any("rank_projection_sha256" in rec.message for rec in caplog.records)

    # Case 2: same vendor family -> hard failure
    _write_validated_card(
        tmp_path,
        cal_state,
        cid,
        card_payload,
        validator_model="openai/gpt-5",
        validator_family="openai",
    )
    same_family_errors = validate_repo(tmp_path)
    assert same_family_errors
    assert any("family" in err.lower() for err in same_family_errors)

    # Case 3: stale card_sha256 -> hard failure
    _write_validated_card(
        tmp_path,
        cal_state,
        cid,
        card_payload,
        validator_model="anthropic/claude-opus-4-6",
        validator_family="anthropic",
        corrupt_card_sha=True,
    )
    digest_errors = validate_repo(tmp_path)
    assert digest_errors
    assert any("card_sha256" in err for err in digest_errors)


def test_drift_guard_catches_tier_jumps_and_removed_established_models(tmp_path: Path):
    # 10 established models in baseline
    baseline_models = {}
    for i in range(10):
        cid = f"openai/m{i}"
        baseline_models[cid] = {
            "name": f"Model {i}",
            "confidence": "established",
            "graded_effort": "high",
            "updated_at": "2026-12-08T22:00:00Z",
            "domains": {"software_eng": "A"},
        }
    baseline_doc = CapabilitiesDocument.model_validate(
        {
            "schema_version": 1,
            "generated_at": "2026-12-08T22:00:00Z",
            "taxonomy_version": "2026-12",
            "models": baseline_models,
        }
    )
    baseline_path = tmp_path / "baseline.json"
    baseline_path.write_text(baseline_doc.model_dump_json(indent=2), encoding="utf-8")

    # Subcase A: 2 of 10 established models (20% > 10%) jump >= 2 tiers (A -> C)
    cand_jump = json.loads(baseline_doc.model_dump_json())
    cand_jump["models"]["openai/m0"]["domains"]["software_eng"] = "C"
    cand_jump["models"]["openai/m1"]["domains"]["software_eng"] = "C"
    (tmp_path / "dist").mkdir(parents=True, exist_ok=True)
    (tmp_path / "dist" / "capabilities.json").write_text(
        json.dumps(cand_jump, indent=2), encoding="utf-8"
    )

    jump_errors = validate_repo(tmp_path, baseline_path=baseline_path, accept_drift=False)
    assert jump_errors
    assert any("drift" in e.lower() or "tier" in e.lower() for e in jump_errors)
    assert validate_repo(tmp_path, baseline_path=baseline_path, accept_drift=True) == []

    # Subcase B: 2 of 10 established models (20% > 10%) are dropped
    cand_drop = json.loads(baseline_doc.model_dump_json())
    del cand_drop["models"]["openai/m8"]
    del cand_drop["models"]["openai/m9"]
    (tmp_path / "dist" / "capabilities.json").write_text(
        json.dumps(cand_drop, indent=2), encoding="utf-8"
    )

    drop_errors = validate_repo(tmp_path, baseline_path=baseline_path, accept_drift=False)
    assert drop_errors
    assert any("drift" in e.lower() or "drop" in e.lower() or "coverage" in e.lower() for e in drop_errors)
    assert validate_repo(tmp_path, baseline_path=baseline_path, accept_drift=True) == []


def test_prose_hygiene_rejects_verbatim_12gram_copy_when_sources_present(tmp_path: Path):
    cid = "openai/gpt-6"
    copied_phrase = (
        "excels at complex multi step repository refactoring while maintaining "
        "strict adherence to existing test suites"
    )
    chrome_dir = tmp_path / "sources" / "chrome" / "artificial-analysis"
    chrome_dir.mkdir(parents=True, exist_ok=True)
    (chrome_dir / "openai__gpt-6.json").write_text(
        json.dumps(
            {
                "canonical_model_id": cid,
                "source_slug": "artificial-analysis",
                "source_url": "https://artificialanalysis.ai/models/gpt-6",
                "captured_at": "2026-12-08T21:00:00Z",
                "qualitative_notes": [
                    f"Reviewer note: this model {copied_phrase} across long sessions."
                ],
            }
        ),
        encoding="utf-8",
    )

    cal_state = CalibrationState(
        calibrated_at="2026-12-08T22:00:00Z",
        scopes={
            "global": _make_scope(
                "global",
                {cid: ("high", 145.0, 2.0, 5)},
                {"S": 150.0, "A": 142.0, "B": 134.0},
            )
        },
        operational={cid: {"name": "GPT-6", "graded_effort": "high"}},
    )
    _write_validated_card(
        tmp_path,
        cal_state,
        cid,
        {
            "canonical_model_id": cid,
            "verbosity": "moderate",
            "summary": f"Strong coder that {copied_phrase} in production.",
            "sources_summary": ["qualitative-synthesis"],
        },
    )
    compile_capabilities(
        cal_state,
        tmp_path / "cards",
        tmp_path / "overrides",
        {},
        tmp_path / "dist" / "capabilities.json",
    )

    errors = validate_repo(tmp_path)
    assert errors
    assert any("12-gram" in e or "verbatim" in e.lower() for e in errors)


def test_cli_compile_validate_and_cardless_override(tmp_path: Path):
    cal_state = CalibrationState(
        calibrated_at="2026-12-08T22:00:00Z",
        scopes={
            "global": _make_scope(
                "global",
                {"openai/gpt-6": ("high", 145.0, 2.0, 5)},
                {"S": 150.0, "A": 142.0, "B": 134.0},
            )
        },
        operational={
            "openai/gpt-6": {
                "name": "GPT-6",
                "graded_effort": "high",
                "blended_price": 5.0,
                "sources_summary": ["models-dev"],
            }
        },
    )
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data" / "calibration_state.json").write_text(
        cal_state.model_dump_json(indent=2), encoding="utf-8"
    )
    (tmp_path / "rubric").mkdir(parents=True, exist_ok=True)
    (tmp_path / "rubric" / "aliases.yaml").write_text("aliases: {}\n", encoding="utf-8")

    # Cardless day-1 override model
    (tmp_path / "overrides").mkdir(parents=True, exist_ok=True)
    (tmp_path / "overrides" / "day1.toml").write_text(
        '\n'.join(
            [
                'canonical_model_id = "anthropic/claude-day1-preview"',
                'reason = "Day-1 manual entry prior to benchmark ingestion."',
                'name = "Claude Day-1 Preview"',
                '[domains]',
                'software_eng = "A"',
            ]
        ),
        encoding="utf-8",
    )

    assert cli_main(["--root", str(tmp_path), "compile"]) == 0
    cap_path = tmp_path / "dist" / "capabilities.json"
    cap_payload = json.loads(cap_path.read_text(encoding="utf-8"))
    assert cap_payload["license"] == data_license_payload()
    doc = CapabilitiesDocument.model_validate(cap_payload)
    assert doc.license is not None
    assert "anthropic/claude-day1-preview" in doc.models
    assert doc.models["anthropic/claude-day1-preview"].domains["software_eng"] == "A"
    assert "curated-override" in doc.models["anthropic/claude-day1-preview"].sources_summary

    unlicensed_baseline = {k: v for k, v in cap_payload.items() if k != "license"}
    baseline_path = tmp_path / "unlicensed-baseline.json"
    baseline_path.write_text(json.dumps(unlicensed_baseline, indent=2), encoding="utf-8")

    assert cli_main(["--root", str(tmp_path), "validate"]) == 0
    assert cli_main(
        ["--root", str(tmp_path), "validate", "--baseline", str(baseline_path)]
    ) == 0


def test_compile_applies_override_verbosity_before_cost_tier_bump(tmp_path: Path):
    cal_state = CalibrationState(
        calibrated_at="2026-12-08T22:00:00Z",
        scopes={
            "global": _make_scope(
                "global",
                {
                    "openai/ov-verbose": ("medium", 145.0, 2.0, 5),
                    "openai/ov-concise": ("medium", 145.0, 2.0, 5),
                    "openai/ov-both": ("medium", 145.0, 2.0, 5),
                },
                {"S": 150.0, "A": 142.0, "B": 134.0},
            ),
            "software_eng": _make_scope(
                "software_eng",
                {
                    "openai/ov-verbose": ("medium", 146.0, 2.0, 3),
                    "openai/ov-concise": ("medium", 146.0, 2.0, 3),
                    "openai/ov-both": ("medium", 146.0, 2.0, 3),
                },
                {"S": 150.0, "A": 142.0, "B": 134.0},
            ),
        },
        fast_grunt=FastGruntCalibration(
            price_cdf=[-2.5, -1.5, -0.5, 1.0],
            speed_cdf=[30.0, 60.0, 110.0, 160.0],
            floor_cdf=[130.0, 140.0, 145.0, 150.0],
            cutoffs={"S": 0.80, "A": 0.60, "B": 0.35},
        ),
        operational={
            "openai/ov-verbose": {
                "name": "OV Verbose",
                "graded_effort": "medium",
                "blended_price": 10.0,
                "tok_per_sec": 140.0,
                "sources_summary": ["models-dev"],
            },
            "openai/ov-concise": {
                "name": "OV Concise",
                "graded_effort": "medium",
                "blended_price": 10.0,
                "tok_per_sec": 140.0,
                "sources_summary": ["models-dev"],
            },
            "openai/ov-both": {
                "name": "OV Both",
                "graded_effort": "medium",
                "blended_price": 10.0,
                "tok_per_sec": 140.0,
                "sources_summary": ["models-dev"],
            },
        },
    )

    _write_validated_card(
        tmp_path,
        cal_state,
        "openai/ov-verbose",
        {
            "canonical_model_id": "openai/ov-verbose",
            "verbosity": "moderate",
            "summary": "Base moderate card before override.",
            "sources_summary": ["qualitative-synthesis"],
        },
    )
    _write_validated_card(
        tmp_path,
        cal_state,
        "openai/ov-concise",
        {
            "canonical_model_id": "openai/ov-concise",
            "verbosity": "verbose",
            "summary": "Base verbose card corrected to concise by override.",
            "sources_summary": ["qualitative-synthesis"],
        },
    )
    _write_validated_card(
        tmp_path,
        cal_state,
        "openai/ov-both",
        {
            "canonical_model_id": "openai/ov-both",
            "verbosity": "moderate",
            "summary": "Override sets both verbosity and explicit cost_tier.",
            "sources_summary": ["qualitative-synthesis"],
        },
    )

    overrides_dir = tmp_path / "overrides"
    overrides_dir.mkdir(parents=True, exist_ok=True)
    (overrides_dir / "ov-verbose.yaml").write_text(
        'canonical_model_id: openai/ov-verbose\nreason: "Verbose output in practice."\ntraits:\n  verbosity: verbose\n',
        encoding="utf-8",
    )
    (overrides_dir / "ov-concise.yaml").write_text(
        'canonical_model_id: openai/ov-concise\nreason: "Concise output in practice."\ntraits:\n  verbosity: concise\n',
        encoding="utf-8",
    )
    (overrides_dir / "ov-both.yaml").write_text(
        'canonical_model_id: openai/ov-both\nreason: "Verbose but discounted pricing."\ntraits:\n  verbosity: verbose\n  cost_tier: "$$"\n',
        encoding="utf-8",
    )

    doc = compile_capabilities(
        cal_state=cal_state,
        cards_dir=tmp_path / "cards",
        overrides_dir=overrides_dir,
        aliases={},
        out_path=tmp_path / "dist" / "capabilities.json",
    )

    assert doc.models["openai/ov-verbose"].traits is not None
    assert doc.models["openai/ov-verbose"].traits.verbosity == "verbose"
    assert doc.models["openai/ov-verbose"].traits.cost_tier == "$$$$"
    assert doc.models["openai/ov-verbose"].domains["fast_grunt"] == "C"

    assert doc.models["openai/ov-concise"].traits is not None
    assert doc.models["openai/ov-concise"].traits.verbosity == "concise"
    assert doc.models["openai/ov-concise"].traits.cost_tier == "$$$"
    assert doc.models["openai/ov-concise"].domains["fast_grunt"] != "C"

    assert doc.models["openai/ov-both"].traits is not None
    assert doc.models["openai/ov-both"].traits.verbosity == "verbose"
    assert doc.models["openai/ov-both"].traits.cost_tier == "$$"
    assert doc.models["openai/ov-both"].domains["fast_grunt"] != "C"


def test_validator_rejects_provenance_sha_prose_check_fail_and_raw_table_or_score_dumps(
    tmp_path: Path,
):
    cid = "openai/gpt-6"
    cal_state = CalibrationState(
        calibrated_at="2026-12-08T22:00:00Z",
        scopes={
            "global": _make_scope(
                "global",
                {cid: ("high", 145.0, 2.0, 5)},
                {"S": 150.0, "A": 142.0, "B": 134.0},
            )
        },
        operational={cid: {"name": "GPT-6", "graded_effort": "high"}},
    )
    base_card = {
        "canonical_model_id": cid,
        "verbosity": "moderate",
        "summary": "Reliable coding model with consistent tool calling.",
        "sources_summary": ["qualitative-synthesis"],
    }
    cdir = _write_validated_card(tmp_path, cal_state, cid, base_card)
    compile_capabilities(
        cal_state, tmp_path / "cards", tmp_path / "overrides", {}, tmp_path / "dist" / "capabilities.json"
    )
    assert validate_repo(tmp_path) == []

    # 1. provenance_sha256 mismatch
    val_path = cdir / "validation.json"
    val_orig = json.loads(val_path.read_text(encoding="utf-8"))
    val_bad_prov = {**val_orig, "provenance_sha256": "e" * 64}
    val_path.write_text(json.dumps(val_bad_prov, indent=2, sort_keys=True), encoding="utf-8")
    prov_errors = validate_repo(tmp_path)
    assert any("provenance_sha256" in err for err in prov_errors)

    # 2. prose_check_status == "fail"
    val_bad_prose = {**val_orig, "prose_check_status": "fail"}
    val_path.write_text(json.dumps(val_bad_prose, indent=2, sort_keys=True), encoding="utf-8")
    prose_status_errors = validate_repo(tmp_path)
    assert any("prose_check_status" in err for err in prose_status_errors)

    # 3. Raw table formatting (pipe table and tab-delimited) and score/Elo dumps in published prose
    for bad_text in (
        "Strong coder. | Benchmark | Score |",
        "Strong coder.\tTop score",
        "Scored SWE-bench: 78.4% on verified tasks.",
        "Ranked at Elo: 1480 across blind comparisons.",
    ):
        bad_card = {**base_card, "summary": bad_text}
        _write_validated_card(tmp_path, cal_state, cid, bad_card)
        compile_capabilities(
            cal_state, tmp_path / "cards", tmp_path / "overrides", {}, tmp_path / "dist" / "capabilities.json"
        )
        errs = validate_repo(tmp_path)
        assert errs, f"expected validator rejection for prose: {bad_text!r}"


def test_calibration_state_gzip_round_trip_and_json_fallback(tmp_path: Path):
    cal_state = CalibrationState(
        calibrated_at="2026-12-08T22:00:00Z",
        models_dev_etag='W/"etag-roundtrip"',
        scopes={
            "global": _make_scope(
                "global",
                {"openai/gpt-6": ("high", 145.0, 2.0, 5)},
                {"S": 150.0, "A": 142.0, "B": 134.0},
            )
        },
        operational={
            "openai/gpt-6": {
                "name": "GPT-6",
                "graded_effort": "high",
                "blended_price": 5.0,
                "sources_summary": ["models-dev"],
            }
        },
    )

    gz_a = tmp_path / "a" / "calibration_state.json.gz"
    gz_b = tmp_path / "b" / "calibration_state.json.gz"
    save_calibration_state(cal_state, gz_a)
    save_calibration_state(cal_state, gz_b)
    raw_a = gz_a.read_bytes()
    assert raw_a == gz_b.read_bytes()
    # Gzip header mtime bytes [4:8] must be zero for deterministic output
    assert raw_a[4:8] == b"\x00\x00\x00\x00"
    assert load_calibration_state(gz_a) == cal_state

    json_path = tmp_path / "calibration_state.json"
    save_calibration_state(cal_state, json_path)
    assert load_calibration_state(json_path) == cal_state


def test_cli_compile_preserves_models_dev_etag_without_sources(tmp_path: Path):
    cal_state = CalibrationState(
        calibrated_at="2026-12-08T22:00:00Z",
        models_dev_etag='W/"9bfd24106e3ddfbf050fdb228cc02a4c"',
        scopes={
            "global": _make_scope(
                "global",
                {"openai/gpt-6": ("high", 145.0, 2.0, 5)},
                {"S": 150.0, "A": 142.0, "B": 134.0},
            )
        },
        operational={
            "openai/gpt-6": {
                "name": "GPT-6",
                "graded_effort": "high",
                "blended_price": 5.0,
                "sources_summary": ["models-dev"],
            }
        },
    )
    save_calibration_state(cal_state, tmp_path / "data" / "calibration_state.json.gz")
    (tmp_path / "rubric").mkdir(parents=True, exist_ok=True)
    (tmp_path / "rubric" / "aliases.yaml").write_text("aliases: {}\n", encoding="utf-8")

    # Compile in CI mode (no sources/)
    assert cli_main(["--root", str(tmp_path), "compile"]) == 0
    ci_bytes = (tmp_path / "dist" / "capabilities.json").read_bytes()
    doc = CapabilitiesDocument.model_validate_json(ci_bytes.decode("utf-8"))
    assert doc.models_dev_etag == 'W/"9bfd24106e3ddfbf050fdb228cc02a4c"'
    assert cli_main(["--root", str(tmp_path), "validate"]) == 0

    # Compile with matching sources/models_dev/models.json.meta.json -> byte-identical output
    meta_dir = tmp_path / "sources" / "models_dev"
    meta_dir.mkdir(parents=True, exist_ok=True)
    (meta_dir / "models.json.meta.json").write_text(
        json.dumps({"etag": 'W/"9bfd24106e3ddfbf050fdb228cc02a4c"'}), encoding="utf-8"
    )
    assert cli_main(["--root", str(tmp_path), "compile"]) == 0
    assert (tmp_path / "dist" / "capabilities.json").read_bytes() == ci_bytes
