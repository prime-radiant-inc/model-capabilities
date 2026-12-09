import math

import pytest

from modelcaps.ranker.operational import (
    base_cost_tier,
    calibrate_fast_grunt,
    classify_local_tier,
    compute_effort_deltas,
    estimate_params_b,
    score_fast_grunt,
    select_canonical_price,
    speed_bucket,
)
from modelcaps.ranker.tiers import assign_irt_tier, assign_model_confidence
from modelcaps.schema import FastGruntCalibration, ObservationRecord, ScopeCalibration


def test_canonical_price_uses_real_paid_api_and_leaves_zero_or_local_unpriced():
    # Null cost across all rows (including open-weights hosted model) stays unknown (None).
    unknown_rows = [
        {"provider_id": "cohere", "open_weights": True, "cost": None},
        {"provider_id": "openrouter", "open_weights": True, "cost": None},
    ]
    assert select_canonical_price("cohere/c4ai-aya-vision-32b", unknown_rows) is None
    assert base_cost_tier(None) is None

    # Third-party subscription/free wrapper without paid API pricing stays unknown.
    third_party_zero = [
        {"provider_id": "github-copilot", "cost": {"input": 0.0, "output": 0.0}},
    ]
    assert select_canonical_price("openai/gpt-5", third_party_zero) is None

    # First-party $0/$0 placeholder or weights-only catalog entry with NO paid providers stays None.
    fp_zero_only = [{"provider_id": "poolside", "open_weights": True, "cost": {"input": 0.0, "output": 0.0}}]
    assert select_canonical_price("poolside/laguna-m.1", fp_zero_only) is None

    # First-party $0/$0 placeholder MUST NOT override real paid API pricing on hosting providers (Beam regression).
    beam_rows = [
        {"provider_id": "reflection", "open_weights": True, "cost": {"input": 0.0, "output": 0.0}},
        {"provider_id": "openrouter", "open_weights": True, "cost": {"input": 0.3, "output": 1.0}},
        {"provider_id": "togetherai", "open_weights": True, "cost": {"input": 0.4, "output": 1.2}},
        {"provider_id": "huggingface", "open_weights": True, "cost": {"input": 0.25, "output": 1.0}},
    ]
    # Blended: openrouter=0.475, togetherai=0.60, huggingface=0.4375 -> median=0.475
    assert select_canonical_price("reflection/beam-1.0-501b-a23b", beam_rows) == pytest.approx(0.475)
    assert base_cost_tier(0.475) == "$"

    # Local-only / zero-priced open-weights rows without paid API pricing stay None (unpriced, not $0).
    ow_zero = [{"provider_id": "ollama", "open_weights": True, "cost": {"input": 0.0, "output": 0.0}}]
    assert select_canonical_price("qwen/qwen3-32b", ow_zero) is None
    assert select_canonical_price("qwen/qwen3-32b", [{"provider_id": "ollama", "local_only": True, "cost": None}]) is None
    assert base_cost_tier(0.0) is None

    # First-party positive row beats reseller median; 3:1 blended price (3*in + out)/4.
    mixed_rows = [
        {"provider_id": "openrouter", "cost": {"input": 10.0, "output": 30.0}},
        {"provider_id": "openai", "cost": {"input": 2.0, "output": 6.0}},
    ]
    assert select_canonical_price("openai/gpt-5-mini", mixed_rows) == pytest.approx(3.0)
    assert base_cost_tier(3.0) == "$$"

    # Without first-party positive row, uses median across positive provider rows.
    reseller_rows = [
        {"provider_id": "cohere", "cost": None},
        {"provider_id": "together", "cost": {"input": 1.0, "output": 1.0}},
        {"provider_id": "fireworks", "cost": {"input": 4.0, "output": 4.0}},
        {"provider_id": "deepinfra", "cost": {"input": 2.0, "output": 2.0}},
    ]
    assert select_canonical_price("cohere/command-a", reseller_rows) == pytest.approx(2.0)

    # Cost and speed bucket boundaries.
    assert base_cost_tier(0.49) == "$"
    assert base_cost_tier(0.50) == "$$"
    assert base_cost_tier(3.00) == "$$"
    assert base_cost_tier(3.01) == "$$$"
    assert base_cost_tier(15.00) == "$$$"
    assert base_cost_tier(15.01) == "$$$$"

    assert speed_bucket(None) is None
    assert speed_bucket(100.0) == "fast"
    assert speed_bucket(99.9) == "medium"
    assert speed_bucket(40.0) == "medium"
    assert speed_bucket(39.9) == "slow"

    # Explicit free 0.0 stays finite under -log(max(price, 0.01)).
    cal = calibrate_fast_grunt([
        {"blended_price": 0.0, "tok_per_sec": 120.0, "software_eng": 145.0, "tool_use": 145.0},
        {"blended_price": 1.0, "tok_per_sec": 80.0, "software_eng": 140.0, "tool_use": 140.0},
        {"blended_price": 5.0, "tok_per_sec": 50.0, "software_eng": 135.0, "tool_use": 135.0},
        {"blended_price": 12.0, "tok_per_sec": 30.0, "software_eng": 130.0, "tool_use": 130.0},
    ])
    assert cal.price_cdf is not None
    assert all(math.isfinite(x) for x in cal.price_cdf)
    assert cal.price_cdf[-1] == pytest.approx(-math.log(0.01))
    tier, is_prov = score_fast_grunt(
        {"blended_price": 0.0, "tok_per_sec": 130.0, "software_eng": 146.0, "tool_use": 146.0},
        cal,
    )
    assert tier == "S"
    assert is_prov is False


def test_fast_grunt_frozen_cdf_handles_null_speed_axis_and_omits_both_unknown():
    # Active cohort with zero speed telemetry -> speed_cdf=None.
    active_no_speed = [
        {"blended_price": 0.10, "tok_per_sec": None, "software_eng": 148.0, "tool_use": 152.0},
        {"blended_price": 0.50, "tok_per_sec": None, "software_eng": 144.0, "tool_use": 144.0},
        {"blended_price": 2.00, "tok_per_sec": None, "global": 140.0},
        {"blended_price": 8.00, "tok_per_sec": None, "global": 134.0},
        {"blended_price": 20.0, "tok_per_sec": None, "global": 128.0},
    ]
    cal = calibrate_fast_grunt(active_no_speed)
    FastGruntCalibration.model_validate(cal.model_dump())
    assert cal.speed_cdf is None
    assert cal.price_cdf is not None
    assert cal.floor_cdf is not None
    assert cal.cutoffs is not None

    # Scoring when speed_cdf is None imputes speed at 0.5 and marks fast_grunt provisional.
    tier, is_prov = score_fast_grunt(
        {"blended_price": 0.10, "tok_per_sec": 150.0, "software_eng": 150.0, "tool_use": 150.0},
        cal,
    )
    assert tier in {"S", "A"}
    assert is_prov is True

    # Both price and speed unknown -> (None, False).
    assert score_fast_grunt({"blended_price": None, "tok_per_sec": None, "global": 155.0}, cal) == (None, False)

    # Full 3-axis calibration to test F_floor < 0.25 cap at "B" and missing-single-input provisionality.
    full_cal = calibrate_fast_grunt([
        {"blended_price": 0.10, "tok_per_sec": 180.0, "floor": 120.0},
        {"blended_price": 0.40, "tok_per_sec": 140.0, "floor": 130.0},
        {"blended_price": 1.50, "tok_per_sec": 90.0, "floor": 140.0},
        {"blended_price": 5.00, "tok_per_sec": 60.0, "floor": 150.0},
        {"blended_price": 15.0, "tok_per_sec": 25.0, "floor": 160.0},
    ])
    # Very cheap & very fast, so raw score = 0.40*1.0 + 0.35*1.0 + 0.25*0.0 = 0.75 (would be S/A),
    # but F_floor < 0.25 caps at "B".
    capped_tier, capped_prov = score_fast_grunt(
        {"blended_price": 0.05, "tok_per_sec": 220.0, "floor": 110.0},
        full_cal,
    )
    assert capped_tier == "B"
    assert capped_prov is False

    # Missing single input (speed=None) on full_cal -> provisional=True.
    miss_tier, miss_prov = score_fast_grunt(
        {"blended_price": 0.10, "tok_per_sec": None, "floor": 150.0},
        full_cal,
    )
    assert miss_tier is not None
    assert miss_prov is True


def test_s_tier_enforces_tight_frontier_cutoff_without_below_cutoff_promotion():
    cal = ScopeCalibration(
        scope="software_eng",
        status="calibrated",
        cutoffs={"S": 151.0, "A": 144.0, "B": 135.0},
        leader={"c_hat": 152.0, "se": 3.0},
    )

    # Strictly enforces S cutoff: models below cutoffs["S"] stay in A even if established and close to leader.
    assert assign_irt_tier(151.0, se=2.5, n_unsat=3, scope_cal=cal) == ("S", False)
    assert assign_irt_tier(150.9, se=2.5, n_unsat=3, scope_cal=cal) == ("A", False)
    assert assign_irt_tier(144.0, se=2.5, n_unsat=3, scope_cal=cal) == ("A", False)
    assert assign_irt_tier(135.0, se=2.5, n_unsat=3, scope_cal=cal) == ("B", False)
    assert assign_irt_tier(134.9, se=2.5, n_unsat=3, scope_cal=cal) == ("C", False)

    # Thin evidence above S cutoff still gets S but is flagged provisional.
    assert assign_irt_tier(151.5, se=5.0, n_unsat=1, scope_cal=cal) == ("S", True)
    assert assign_irt_tier(149.5, se=5.0, n_unsat=3, scope_cal=cal) == ("A", True)
    assert assign_irt_tier(149.5, se=2.0, n_unsat=1, scope_cal=cal) == ("A", True)

    # Even if leader sits below cutoffs["S"] in a legacy calibration state, below-cutoff rows stay A/B.
    cal_below_cutoff_leader = ScopeCalibration(
        scope="architecture",
        status="calibrated",
        cutoffs={"S": 150.0, "A": 144.0, "B": 135.0},
        leader={"c_hat": 144.1, "se": 3.0},
    )
    assert assign_irt_tier(143.5, se=2.0, n_unsat=5, scope_cal=cal_below_cutoff_leader) == ("B", False)
    assert assign_irt_tier(144.1, se=2.0, n_unsat=5, scope_cal=cal_below_cutoff_leader) == ("A", False)

    # Global model confidence rules: >= 4 unsat and 90% CI half-width <= 6.0 (SE <= 6.0/1.645).
    assert assign_model_confidence(6.0 / 1.645 - 0.01, 4) == "established"
    assert assign_model_confidence(6.0 / 1.645 + 0.05, 6) == "provisional"
    assert assign_model_confidence(2.0, 3) == "provisional"
    assert assign_model_confidence(None, 10) == "provisional"


def test_effort_deltas_compare_matched_item_keys_only():
    obs = [
        # Matched item across medium and high
        ObservationRecord(
            raw_model_id="openai/gpt-5",
            canonical_model_id="openai/gpt-5",
            benchmark="SWE-bench Verified",
            metric="accuracy",
            effort="high",
            score=0.80,
            source="epoch-ai",
            item_key="SWE-bench Verified|default|default|accuracy|default|none",
            metadata={"cost_usd": 10.0, "tokens": 2000},
        ),
        ObservationRecord(
            raw_model_id="openai/gpt-5",
            canonical_model_id="openai/gpt-5",
            benchmark="SWE-bench Verified",
            metric="accuracy",
            effort="medium",
            score=0.76,
            source="epoch-ai",
            item_key="SWE-bench Verified|default|default|accuracy|default|none",
            metadata={"cost_usd": 4.0, "tokens": 1000},
        ),
        # Unmatched item only in high (must NOT skew delta)
        ObservationRecord(
            raw_model_id="openai/gpt-5",
            canonical_model_id="openai/gpt-5",
            benchmark="FrontierMath",
            metric="accuracy",
            effort="high",
            score=0.30,
            source="epoch-ai",
            item_key="FrontierMath|default|default|accuracy|default|none",
            metadata={"cost_usd": 50.0, "tokens": 9000},
        ),
        # Unmatched item only in medium (must NOT skew delta)
        ObservationRecord(
            raw_model_id="openai/gpt-5",
            canonical_model_id="openai/gpt-5",
            benchmark="Aider Polyglot",
            metric="percent_correct",
            effort="medium",
            score=0.95,
            source="aider-polyglot",
            item_key="Aider Polyglot|default|default|percent_correct|default|aider",
            metadata={"cost_usd": 1.0, "tokens": 200},
        ),
        # Disjoint effort with zero matched items against high -> excluded
        ObservationRecord(
            raw_model_id="openai/gpt-5",
            canonical_model_id="openai/gpt-5",
            benchmark="Aider Polyglot",
            metric="percent_correct",
            effort="low",
            score=0.50,
            source="aider-polyglot",
            item_key="Aider Polyglot|default|default|percent_correct|default|aider",
            metadata={"cost_usd": 0.5, "tokens": 100},
        ),
    ]

    deltas = compute_effort_deltas(obs, graded_effort="high")
    assert set(deltas.keys()) == {"medium"}
    med = deltas["medium"]
    assert med["n_matched"] == 1
    assert med["matched_items"] == ["SWE-bench Verified|default|default|accuracy|default|none"]
    assert med["mean_score_delta"] == pytest.approx(-0.04)
    assert med["mean_cost_delta"] == pytest.approx(-6.0)
    assert med["mean_cost_ratio"] == pytest.approx(0.4)
    assert med["mean_token_delta"] == pytest.approx(-1000.0)
    assert med["mean_token_ratio"] == pytest.approx(0.5)


def test_estimate_params_and_local_hardware_tiers():
    # Standard dense and MoE open-weights parameter extraction
    assert estimate_params_b("google/gemma-4-31b-it", "Gemma 4 31B", "") == pytest.approx(31.0)
    assert estimate_params_b("alibaba/qwen3-next-80b-a3b-instruct", "Qwen3 Next 80B A3B", "") == pytest.approx(80.0)
    assert estimate_params_b("openai/gpt-oss-120b", "gpt-oss-120b", "") == pytest.approx(120.0)
    assert estimate_params_b("alibaba/qwen3.8-2.4t-a95b", "Qwen3.8 2.4T A95B", "") == pytest.approx(2400.0)
    assert estimate_params_b("mistral/mixtral-8x7b-instruct", "Mixtral 8x7B", "") == pytest.approx(47.0)
    assert estimate_params_b("meta/llama-4-scout-17b-instruct", "Llama 4 Scout", "") == pytest.approx(109.0)
    assert estimate_params_b("meta/llama-4-maverick-17b-instruct", "Llama 4 Maverick", "") == pytest.approx(400.0)
    # Must NOT treat "2.5B active parameters" or "15T tokens" as total model weights
    assert estimate_params_b("recursive/flint", "Flint", "Sparse MoE with about 2.5B active parameters trained on 15T tokens") is None

    assert classify_local_tier(False, 32.0) is None
    assert classify_local_tier(True, None) == "open_unknown"
    assert classify_local_tier(True, 31.0) == "laptop_24gb"
    assert classify_local_tier(True, 70.0) == "workstation_64gb"
    assert classify_local_tier(True, 120.0) == "desktop_128gb"
    assert classify_local_tier(True, 400.0) == "cluster"
