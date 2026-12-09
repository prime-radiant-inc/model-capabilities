from pathlib import Path

import pytest

from modelcaps.entity import (
    EntityResolver,
    load_aliases,
    load_benchmark_map,
    load_effort_defaults,
    make_item_key,
    normalize_observations,
    resolve_graded_effort,
)
from modelcaps.schema import ObservationRecord

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_rubric():
    bmap = load_benchmark_map(REPO_ROOT / "rubric" / "benchmark_map.yaml")
    aliases = load_aliases(REPO_ROOT / "rubric" / "aliases.yaml")
    efforts = load_effort_defaults(REPO_ROOT / "rubric" / "effort_defaults.yaml")
    return bmap, aliases, efforts


def test_distinct_dated_checkpoints_stay_separate():
    _, aliases, _ = _load_rubric()
    canonical_models = {
        "openai/gpt-4o": {"id": "openai/gpt-4o", "name": "GPT-4o"},
        "openai/gpt-4o-2024-08-06": {"id": "openai/gpt-4o-2024-08-06", "name": "GPT-4o (2024-08-06)"},
        "openai/gpt-4o-2024-11-20": {"id": "openai/gpt-4o-2024-11-20", "name": "GPT-4o (2024-11-20)"},
        "anthropic/claude-opus-4-5": {"id": "anthropic/claude-opus-4-5", "name": "Claude Opus 4.5"},
        "qwen/qwen-max": {"id": "qwen/qwen-max", "name": "Qwen Max"},
        "qwen/qwen": {"id": "qwen/qwen", "name": "Qwen"},
    }
    resolver = EntityResolver(canonical_models=canonical_models, aliases=aliases)

    id_aug = resolver.resolve("openai/gpt-4o-2024-08-06")
    id_nov = resolver.resolve("openai/gpt-4o-2024-11-20")
    assert id_aug == "openai/gpt-4o-2024-08-06"
    assert id_nov == "openai/gpt-4o-2024-11-20"
    assert id_aug != id_nov

    # Unprefixed dated checkpoints stay separated and never collapse onto base gpt-4o.
    assert resolver.resolve("gpt-4o-2024-08-06") == "openai/gpt-4o-2024-08-06"
    assert resolver.resolve("gpt-4o-2024-11-20") == "openai/gpt-4o-2024-11-20"
    assert resolver.resolve("gpt-4o-2024-08-06_high") == "openai/gpt-4o-2024-08-06"

    # Unknown dated checkpoint must not collapse onto base model.
    assert resolver.resolve("openai/gpt-4o-2024-05-13") is None

    # Explicit alias in rubric/aliases.yaml collapses as configured.
    assert resolver.resolve("anthropic/claude-opus-4-5-20251101") == "anthropic/claude-opus-4-5"
    assert resolver.resolve("claude-opus-4-5-20251101") == "anthropic/claude-opus-4-5"

    # Model whose name ends with -max must not have -max stripped into qwen/qwen.
    assert resolver.resolve("qwen/qwen-max") == "qwen/qwen-max"
    assert resolver.resolve("qwen-max") == "qwen/qwen-max"

    # Shared display name must not shadow an exact model slug.
    shared_name_resolver = EntityResolver(
        canonical_models={
            "openai/gpt-4o": {"id": "openai/gpt-4o", "name": "GPT-4o"},
            "openai/gpt-4o-2024-08-06": {"id": "openai/gpt-4o-2024-08-06", "name": "GPT-4o"},
        },
        aliases={},
    )
    assert shared_name_resolver.resolve("gpt-4o") == "openai/gpt-4o"
    assert shared_name_resolver.resolve("gpt-4o-2024-08-06") == "openai/gpt-4o-2024-08-06"

    # Generic family-prefix and preview fallbacks resolve short leaderboard names automatically.
    short_name_resolver = EntityResolver(
        canonical_models={
            "anthropic/claude-opus-5-5": {"id": "anthropic/claude-opus-5-5", "name": "Claude Opus 5.5"},
            "anthropic/claude-fable-5-2": {"id": "anthropic/claude-fable-5-2", "name": "Claude Fable 5.2"},
            "google/gemini-3.1-pro-preview": {
                "id": "google/gemini-3.1-pro-preview",
                "name": "Gemini 3.1 Pro Preview",
            },
        },
        aliases={},
    )
    assert short_name_resolver.resolve("Opus 5.5") == "anthropic/claude-opus-5-5"
    assert short_name_resolver.resolve("Fable 5.2 (max)") == "anthropic/claude-fable-5-2"
    assert short_name_resolver.resolve("Gemini 3.1 Pro") == "google/gemini-3.1-pro-preview"


def test_virtual_item_key_separates_subsets_and_harnesses():
    fm_t13 = ObservationRecord(
        raw_model_id="openai/gpt-5",
        benchmark="FrontierMath",
        dataset="Tier 1-3",
        metric="accuracy",
        source="epoch-ai",
    )
    fm_t4 = ObservationRecord(
        raw_model_id="openai/gpt-5",
        benchmark="FrontierMath",
        dataset="Tier 4",
        metric="accuracy",
        source="epoch-ai",
    )
    assert make_item_key(fm_t13, harness_sensitive=False) != make_item_key(fm_t4, harness_sensitive=False)

    mrcr_small = ObservationRecord(
        raw_model_id="google/gemini-3-pro-preview",
        benchmark="MRCR",
        dataset="64K-128K",
        metric="accuracy",
        source="models-dev",
    )
    mrcr_mid = ObservationRecord(
        raw_model_id="google/gemini-3-pro-preview",
        benchmark="MRCR",
        dataset="128K-256K",
        metric="accuracy",
        source="models-dev",
    )
    assert make_item_key(mrcr_small, harness_sensitive=False) != make_item_key(
        mrcr_mid, harness_sensitive=False
    )

    tb_claude = ObservationRecord(
        raw_model_id="anthropic/claude-opus-5",
        benchmark="Terminal-Bench",
        version="4.1",
        metric="resolution_rate",
        harness="Claude Code",
        source="terminal-bench",
    )
    tb_codex = ObservationRecord(
        raw_model_id="anthropic/claude-opus-5",
        benchmark="Terminal-Bench",
        version="4.1",
        metric="resolution_rate",
        harness="Codex",
        source="terminal-bench",
    )
    k_claude = make_item_key(tb_claude, harness_sensitive=True)
    k_codex = make_item_key(tb_codex, harness_sensitive=True)
    assert k_claude != k_codex
    assert k_claude.endswith("|Claude Code")
    assert k_codex.endswith("|Codex")

    # Non-harness-sensitive items force harness="none".
    gpqa_a = ObservationRecord(
        raw_model_id="openai/gpt-5",
        benchmark="GPQA Diamond",
        metric="accuracy",
        harness="Codex",
        source="epoch-ai",
    )
    gpqa_b = ObservationRecord(
        raw_model_id="openai/gpt-5",
        benchmark="GPQA Diamond",
        metric="accuracy",
        harness="none",
        source="epoch-ai",
    )
    assert make_item_key(gpqa_a, harness_sensitive=False) == make_item_key(gpqa_b, harness_sensitive=False)
    assert make_item_key(gpqa_a, harness_sensitive=False).endswith("|none")

    # Empty or ambiguous metric is rejected.
    bad_metric = ObservationRecord(
        raw_model_id="openai/gpt-5",
        benchmark="GPQA Diamond",
        metric="",
        source="models-dev",
    )
    with pytest.raises(ValueError):
        make_item_key(bad_metric, harness_sensitive=False)

    ambiguous_metric = ObservationRecord(
        raw_model_id="openai/gpt-5",
        benchmark="GPQA Diamond",
        metric="unknown",
        source="models-dev",
    )
    with pytest.raises(ValueError):
        make_item_key(ambiguous_metric, harness_sensitive=False)


def test_normalize_applies_benchmark_defaults_and_accuracy_scaling():
    bmap, aliases, _ = _load_rubric()
    canonical_models = {
        "anthropic/claude-opus-5": {"id": "anthropic/claude-opus-5", "name": "Claude Opus 5"},
    }
    resolver = EntityResolver(canonical_models=canonical_models, aliases=aliases)

    raw = [
        # Terminal Bench version separation via benchmark_map defaults
        ObservationRecord(
            raw_model_id="anthropic/claude-opus-5",
            benchmark="Terminal Bench 2.0",
            metric="pass@1",
            harness="Claude Code",
            score=61.5,
            source="models-dev",
        ),
        ObservationRecord(
            raw_model_id="anthropic/claude-opus-5",
            benchmark="Terminal-Bench 2.1",
            metric="pass@1",
            harness="Claude Code",
            score=64.0,
            source="models-dev",
        ),
        ObservationRecord(
            raw_model_id="anthropic/claude-opus-5",
            benchmark="Terminal-Bench 4.1",
            metric="pass@1",
            harness="Claude Code",
            score=0.68,
            source="terminal-bench",
        ),
        # OSWorld vs OSWorld-Verified variant separation
        ObservationRecord(
            raw_model_id="anthropic/claude-opus-5",
            benchmark="OSWorld",
            metric="accuracy",
            harness="Agent",
            score=50.0,
            source="models-dev",
        ),
        ObservationRecord(
            raw_model_id="anthropic/claude-opus-5",
            benchmark="OSWorld-Verified",
            metric="accuracy",
            harness="Agent",
            score=66.4,
            source="models-dev",
        ),
        # Elo benchmark stays in elo
        ObservationRecord(
            raw_model_id="anthropic/claude-opus-5",
            benchmark="GDPval-AA",
            metric="elo",
            elo=1554.0,
            source="models-dev",
        ),
        # Dropped: empty metric, unmapped benchmark, unresolved model
        ObservationRecord(
            raw_model_id="anthropic/claude-opus-5",
            benchmark="GPQA Diamond",
            metric="",
            score=80.0,
            source="models-dev",
        ),
        ObservationRecord(
            raw_model_id="anthropic/claude-opus-5",
            benchmark="Artificial Analysis Intelligence Index",
            metric="index",
            score=62.0,
            source="models-dev",
        ),
        ObservationRecord(
            raw_model_id="unknown/ghost-model",
            benchmark="GPQA Diamond",
            metric="accuracy",
            score=0.80,
            source="epoch-ai",
        ),
    ]

    norm = normalize_observations(raw, resolver=resolver, benchmark_map=bmap)
    assert len(norm) == 6
    assert all(obs.canonical_model_id == "anthropic/claude-opus-5" for obs in norm)

    tb_keys = {obs.item_key: obs for obs in norm if obs.benchmark == "Terminal-Bench"}
    assert len(tb_keys) == 3
    assert {obs.version for obs in tb_keys.values()} == {"2.0", "2.1", "4.1"}
    scores_by_ver = {obs.version: obs.score for obs in tb_keys.values()}
    assert scores_by_ver["2.0"] == pytest.approx(0.615)
    assert scores_by_ver["2.1"] == pytest.approx(0.64)
    assert scores_by_ver["4.1"] == pytest.approx(0.68)

    osw = [obs for obs in norm if obs.benchmark == "OSWorld"]
    assert len(osw) == 2
    assert {obs.item_key for obs in osw} == {
        "OSWorld|default|default|accuracy|default|Agent",
        "OSWorld|default|default|accuracy|verified|Agent",
    }
    osw_verified = next(o for o in osw if o.variant_condition == "verified")
    assert osw_verified.score == pytest.approx(0.664)

    gdp = next(obs for obs in norm if obs.benchmark == "GDPval-AA")
    assert gdp.elo == pytest.approx(1554.0)
    assert gdp.score is None


def test_resolve_graded_effort_precedence():
    _, _, curated_defaults = _load_rubric()

    def mk(bench: str, effort: str, canon: str = "google/gemini-4-hydrogen") -> ObservationRecord:
        return ObservationRecord(
            raw_model_id=canon,
            canonical_model_id=canon,
            benchmark=bench,
            metric="accuracy",
            effort=effort,
            score=0.8,
            source="epoch-ai",
        )

    # (1) OpenRouter default_effort with >= 2 benchmarks beats high with >= 2 benchmarks.
    obs_or = [
        mk("GPQA Diamond", "medium"),
        mk("AIME 2026", "medium"),
        mk("SWE-bench Verified", "high"),
        mk("Terminal-Bench", "high"),
    ]
    assert resolve_graded_effort("google/gemini-4-hydrogen", obs_or, "medium", curated_defaults) == "medium"

    # (1b) Curated fallback applies when openrouter_default is None and curated effort has >= 2 benchmarks.
    # google/gemini-4-carbon has curated default "medium".
    obs_curated = [
        mk("GPQA Diamond", "medium", "google/gemini-4-carbon"),
        mk("AIME 2026", "medium", "google/gemini-4-carbon"),
        mk("SWE-bench Verified", "high", "google/gemini-4-carbon"),
        mk("Terminal-Bench", "high", "google/gemini-4-carbon"),
    ]
    assert resolve_graded_effort("google/gemini-4-carbon", obs_curated, None, curated_defaults) == "medium"

    # (1 -> 2) Default effort with < 2 benchmarks falls back to high with >= 2 benchmarks.
    obs_sparse_default = [
        mk("GPQA Diamond", "medium"),
        mk("SWE-bench Verified", "high"),
        mk("Terminal-Bench", "high"),
    ]
    assert (
        resolve_graded_effort("google/gemini-4-hydrogen", obs_sparse_default, "medium", curated_defaults)
        == "high"
    )

    # (2) High with >= 2 benchmarks beats medium with >= 2 benchmarks and single-benchmark xhigh.
    obs_high = [
        mk("GPQA Diamond", "high", "xai/grok-4"),
        mk("AIME 2026", "high", "xai/grok-4"),
        mk("SWE-bench Verified", "medium", "xai/grok-4"),
        mk("Terminal-Bench", "medium", "xai/grok-4"),
        mk("FrontierMath", "xhigh", "xai/grok-4"),
    ]
    assert resolve_graded_effort("xai/grok-4", obs_high, None, curated_defaults) == "high"

    # (3) Medium with >= 2 benchmarks when high has < 2 benchmarks.
    obs_med = [
        mk("GPQA Diamond", "medium", "xai/grok-4"),
        mk("AIME 2026", "medium", "xai/grok-4"),
        mk("FrontierMath", "high", "xai/grok-4"),
    ]
    assert resolve_graded_effort("xai/grok-4", obs_med, None, curated_defaults) == "medium"

    # (4a) Highest evaluated effort when no effort reaches >= 2 benchmarks.
    obs_single = [
        mk("GPQA Diamond", "low", "xai/grok-4"),
        mk("FrontierMath", "xhigh", "xai/grok-4"),
    ]
    assert resolve_graded_effort("xai/grok-4", obs_single, None, curated_defaults) == "xhigh"

    # (4b) "default" when benchmarks carry no explicit effort label.
    obs_unlabeled = [
        mk("GPQA Diamond", "default", "meta/llama-4"),
        mk("MMLU-Pro", "default", "meta/llama-4"),
    ]
    assert resolve_graded_effort("meta/llama-4", obs_unlabeled, None, curated_defaults) == "default"

    # (5) Broader benchmark coverage beats a 2-benchmark default effort so frontier models do not drop suites.
    obs_modal = [
        mk("ARC-AGI-1", "medium", "openai/gpt-6.2-astra"),
        mk("ARC-AGI-2", "medium", "openai/gpt-6.2-astra"),
        mk("FrontierMath", "max", "openai/gpt-6.2-astra"),
        mk("GPQA Diamond", "max", "openai/gpt-6.2-astra"),
        mk("APEX-Agents", "max", "openai/gpt-6.2-astra"),
        mk("Terminal-Bench", "max", "openai/gpt-6.2-astra"),
        mk("SimpleQA-Verified", "max", "openai/gpt-6.2-astra"),
    ]
    assert resolve_graded_effort("openai/gpt-6.2-astra", obs_modal, "medium", curated_defaults) == "max"


def test_dedup_prefers_independent_over_vendor_self_report():
    bmap, aliases, _ = _load_rubric()
    canonical_models = {
        "openai/gpt-5": {"id": "openai/gpt-5", "name": "GPT-5"},
    }
    resolver = EntityResolver(canonical_models=canonical_models, aliases=aliases)

    vendor_row = ObservationRecord(
        raw_model_id="openai/gpt-5",
        benchmark="GPQA Diamond",
        metric="accuracy",
        effort="high",
        score=88.0,
        source="models-dev",
        source_url="https://openai.com/index/gpt-5/",
        is_vendor_self_report=True,
    )
    independent_row = ObservationRecord(
        raw_model_id="openai/gpt-5",
        benchmark="GPQA Diamond",
        metric="accuracy",
        effort="high",
        score=0.854,
        source="epoch-ai",
        source_url="https://epoch.ai/benchmarks/gpqa",
        is_vendor_self_report=False,
    )
    # Different effort on same item must be preserved.
    medium_row = ObservationRecord(
        raw_model_id="openai/gpt-5",
        benchmark="GPQA Diamond",
        metric="accuracy",
        effort="medium",
        score=0.810,
        source="epoch-ai",
        is_vendor_self_report=False,
    )

    # Independent must win regardless of input ordering.
    for ordering in ([vendor_row, independent_row, medium_row], [independent_row, vendor_row, medium_row]):
        norm = normalize_observations(ordering, resolver=resolver, benchmark_map=bmap)
        assert len(norm) == 2
        high_obs = next(o for o in norm if o.effort == "high")
        assert high_obs.is_vendor_self_report is False
        assert high_obs.source == "epoch-ai"
        assert high_obs.score == pytest.approx(0.854)

    # Between two independent feeds for the same item, dedicated primary beats aggregator mirror.
    mirror_tbench = ObservationRecord(
        raw_model_id="openai/gpt-5",
        benchmark="Terminal-Bench",
        version="4.1",
        metric="resolution_rate",
        harness="Codex",
        effort="high",
        score=61.0,
        source="models-dev",
        is_vendor_self_report=False,
    )
    primary_tbench = ObservationRecord(
        raw_model_id="openai/gpt-5",
        benchmark="Terminal-Bench",
        version="4.1",
        metric="resolution_rate",
        harness="Codex",
        effort="high",
        score=0.621,
        source="terminal-bench",
        source_url="https://www.tbench.ai/",
        is_vendor_self_report=False,
    )
    deduped = normalize_observations([mirror_tbench, primary_tbench], resolver=resolver, benchmark_map=bmap)
    assert len(deduped) == 1
    assert deduped[0].source == "terminal-bench"
    assert deduped[0].score == pytest.approx(0.621)
