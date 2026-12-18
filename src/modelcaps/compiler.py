"""Deterministic offline compiler for dist/capabilities.json (Phase 4)."""

from __future__ import annotations

import hashlib
import json
import logging
import tomllib
from pathlib import Path
from typing import Any

import yaml

from modelcaps.licensing import DATA_LICENSE
from modelcaps.ranker.operational import base_cost_tier, score_fast_grunt, speed_bucket
from modelcaps.ranker.tiers import assign_irt_tier, assign_model_confidence
from modelcaps.schema import (
    LAYER_A_DOMAINS,
    LAYER_B_EXECUTION,
    TAXONOMY_VERSION,
    CalibrationState,
    CapabilitiesDocument,
    CardFile,
    Confidence,
    CostTier,
    GradedEffort,
    ModelEntry,
    OverrideFile,
    SpeedBucket,
    Tier,
    Traits,
)

logger = logging.getLogger(__name__)

_COST_ORDER: tuple[CostTier, ...] = ("$", "$$", "$$$", "$$$$")
_VALID_TIERS = frozenset({"S", "A", "B", "C"})
_VALID_SOURCES = frozenset(
    {
        "models-dev",
        "epoch-ai",
        "terminal-bench",
        "aider-polyglot",
        "intelligence-ai",
        "open-evals",
        "qualitative-synthesis",
        "curated-override",
    }
)


def _truncate_utf8(text: str, max_bytes: int) -> str:
    raw = text.encode("utf-8")
    if len(raw) <= max_bytes:
        return text
    return raw[:max_bytes].decode("utf-8", errors="ignore").rstrip()


def _dedup_sources(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item in _VALID_SOURCES and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def compute_phase2_projection(cal_state: CalibrationState, cid: str) -> dict[str, Any]:
    """Compute a model's discrete Phase 2 projection + operational metadata from CalibrationState."""
    op = cal_state.operational.get(cid) or {}
    global_sc = cal_state.scopes.get("global")

    graded_effort: str = str(op.get("graded_effort") or "").strip()
    if not graded_effort and global_sc is not None:
        graded_effort = str(global_sc.graded_efforts.get(cid) or "").strip()
    if not graded_effort:
        for sc in cal_state.scopes.values():
            if cid in sc.graded_efforts:
                graded_effort = str(sc.graded_efforts[cid]).strip()
                break
    if not graded_effort:
        graded_effort = "default"

    confidence: Confidence = "provisional"
    irt_scores: dict[str, float] = {}
    if global_sc is not None and global_sc.status == "calibrated":
        g_eff = global_sc.graded_efforts.get(cid, graded_effort)
        g_est = global_sc.estimates.get(f"{cid}|{g_eff}")
        if isinstance(g_est, dict):
            confidence = assign_model_confidence(
                g_est.get("se"), int(g_est.get("n_unsaturated", 0))
            )
            if isinstance(g_est.get("c_hat"), (int, float)):
                irt_scores["global"] = float(g_est["c_hat"])

    domains: dict[str, Tier] = {}
    execution: dict[str, Tier] = {}
    provisional: list[str] = []

    for scope_key, target_map in (
        *((k, domains) for k in LAYER_A_DOMAINS if k != "fast_grunt"),
        *((k, execution) for k in LAYER_B_EXECUTION),
    ):
        sc = cal_state.scopes.get(scope_key)
        if sc is None or sc.status != "calibrated" or sc.cutoffs is None:
            continue
        eff = sc.graded_efforts.get(cid, graded_effort)
        est = sc.estimates.get(f"{cid}|{eff}")
        if not isinstance(est, dict):
            continue
        c_hat = float(est["c_hat"])
        tier, is_prov = assign_irt_tier(
            c_hat, float(est["se"]), int(est.get("n_unsaturated", 0)), sc
        )
        target_map[scope_key] = tier
        if is_prov:
            provisional.append(scope_key)
        irt_scores[scope_key] = c_hat

    if cal_state.fast_grunt is not None and cal_state.fast_grunt.cutoffs is not None:
        fg_inputs = dict(op)
        existing_irt = fg_inputs.get("irt_scores")
        merged_irt = {**irt_scores, **(existing_irt if isinstance(existing_irt, dict) else {})}
        fg_inputs["irt_scores"] = merged_irt
        fg_tier, fg_prov = score_fast_grunt(fg_inputs, cal_state.fast_grunt)
        if fg_tier is not None:
            domains["fast_grunt"] = fg_tier
            if fg_prov:
                provisional.append("fast_grunt")
    elif op.get("fast_grunt") in _VALID_TIERS:
        domains["fast_grunt"] = op["fast_grunt"]
        if op.get("fast_grunt_provisional"):
            provisional.append("fast_grunt")

    cost_tier: CostTier | None = op.get("cost_tier") or base_cost_tier(op.get("blended_price"))
    speed: SpeedBucket | None = op.get("speed") or speed_bucket(
        op.get("tok_per_sec") if "tok_per_sec" in op else op.get("tokens_per_sec")
    )

    return {
        "name": _truncate_utf8(str(op.get("name") or cid).strip() or cid, 80),
        "updated_at": str(op.get("updated_at") or cal_state.calibrated_at),
        "graded_effort": graded_effort,
        "confidence": confidence,
        "domains": dict(sorted(domains.items())),
        "execution": dict(sorted(execution.items())),
        "provisional_domains": sorted(set(provisional)),
        "cost_tier": cost_tier,
        "speed": speed,
        "sources_summary": _dedup_sources(list(op.get("sources_summary") or [])),
    }


def compute_rank_projection_sha256(cal_state: CalibrationState, cid: str) -> str:
    """Compute SHA-256 of canonical sorted JSON for a model's discrete Phase 2 tier projection."""
    proj = compute_phase2_projection(cal_state, cid)
    discrete = {
        "confidence": proj["confidence"],
        "domains": proj["domains"],
        "execution": proj["execution"],
        "graded_effort": proj["graded_effort"],
        "provisional_domains": proj["provisional_domains"],
    }
    encoded = json.dumps(discrete, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def load_cards(cards_dir: Path) -> dict[str, CardFile]:
    """Load and validate all checked-in cards/<vendor>/<model>/card.json files."""
    cards: dict[str, CardFile] = {}
    if not cards_dir.exists():
        return cards
    for card_path in sorted(cards_dir.rglob("card.json")):
        card = CardFile.model_validate_json(card_path.read_text(encoding="utf-8"))
        if card.canonical_model_id in cards:
            raise ValueError(f"duplicate card for {card.canonical_model_id!r} at {card_path}")
        cards[card.canonical_model_id] = card
    return cards


def _parse_structured_file(path: Path) -> dict[str, Any]:
    suffix = path.suffix.lower()
    text = path.read_text(encoding="utf-8")
    if suffix in (".yaml", ".yml"):
        data = yaml.safe_load(text)
    elif suffix == ".toml":
        data = tomllib.loads(text)
    elif suffix == ".json":
        data = json.loads(text)
    else:
        raise ValueError(f"unsupported override file extension: {path}")
    if not isinstance(data, dict):
        raise ValueError(f"override file must contain a mapping/object: {path}")
    return data


def load_overrides(overrides_dir: Path) -> dict[str, OverrideFile]:
    """Load and validate all overrides/* (.yaml, .yml, .toml, .json) files."""
    overrides: dict[str, OverrideFile] = {}
    if not overrides_dir.exists():
        return overrides
    for path in sorted(overrides_dir.rglob("*")):
        if not path.is_file() or path.name.startswith("."):
            continue
        if path.suffix.lower() not in (".yaml", ".yml", ".toml", ".json"):
            continue
        ov = OverrideFile.model_validate(_parse_structured_file(path))
        if ov.canonical_model_id in overrides:
            raise ValueError(f"duplicate override for {ov.canonical_model_id!r} at {path}")
        overrides[ov.canonical_model_id] = ov
    return overrides


def _bump_cost_tier(cost_tier: CostTier | None) -> CostTier | None:
    if cost_tier is None:
        return None
    idx = _COST_ORDER.index(cost_tier)
    return _COST_ORDER[min(len(_COST_ORDER) - 1, idx + 1)]


def _compile_entry(
    cid: str,
    cal_state: CalibrationState,
    card: CardFile | None,
    override: OverrideFile | None,
) -> ModelEntry | None:
    p2 = compute_phase2_projection(cal_state, cid)
    domains: dict[str, Tier] = dict(p2["domains"])
    execution: dict[str, Tier] = dict(p2["execution"])
    provisional_set: set[str] = set(p2["provisional_domains"])
    qualitative_set: set[str] = set()
    phase2_owned: set[str] = set(domains.keys()) | set(execution.keys())

    name: str = p2["name"]
    confidence: Confidence = p2["confidence"]
    graded_effort: GradedEffort = p2["graded_effort"]
    updated_at: str = p2["updated_at"]
    cost_tier: CostTier | None = p2["cost_tier"]
    speed: SpeedBucket | None = p2["speed"]
    sources: list[str] = list(p2["sources_summary"])

    verbosity = None
    ergonomics: list[str] = []
    calibration: list[str] = []
    recommended_efforts: dict[str, str] = {}
    effort_notes: str | None = None
    summary: str | None = None

    # Phase 3 card merge (never overrides Phase-2-owned domains or operational fields)
    if card is not None:
        verbosity = card.verbosity
        ergonomics = list(card.ergonomics)
        calibration = list(card.calibration)
        recommended_efforts = dict(card.recommended_efforts)
        effort_notes = card.effort_notes
        summary = card.summary
        sources.extend(card.sources_summary)

        for key, tier in card.domains.items():
            if key in phase2_owned:
                logger.info("Stripping Phase-2-owned key %s from %s qualitative_domains", key, cid)
                continue
            domains[key] = tier
            qualitative_set.add(key)

        for key, tier in card.execution.items():
            if key in phase2_owned:
                logger.info("Stripping Phase-2-owned key %s from %s qualitative_domains", key, cid)
                continue
            execution[key] = tier
            qualitative_set.add(key)

    # Apply override verbosity BEFORE the verbose -> +1 cost_tier bump
    if override is not None and override.traits is not None:
        if override.traits.verbosity is not None:
            verbosity = override.traits.verbosity

    # Verbosity cost bump (verbose -> +1 cost_tier, capped at $$$$)
    if verbosity == "verbose":
        cost_tier = _bump_cost_tier(cost_tier)

    # Apply overrides cost_tier / speed AFTER verbosity bump and BEFORE fast_grunt C-cap
    if override is not None and override.traits is not None:
        if override.traits.cost_tier is not None:
            cost_tier = override.traits.cost_tier
        if override.traits.speed is not None:
            speed = override.traits.speed

    # Final fast_grunt C-cap for $$$$ or slow models (unless override explicitly sets fast_grunt)
    explicit_fg_override = override is not None and "fast_grunt" in override.domains
    if "fast_grunt" in domains and not explicit_fg_override:
        if cost_tier == "$$$$" or speed == "slow":
            domains["fast_grunt"] = "C"

    # Apply remaining override fields last
    if override is not None:
        if override.name is not None:
            name = override.name
        if override.confidence is not None:
            confidence = override.confidence
        if override.graded_effort is not None:
            graded_effort = override.graded_effort
        if override.effort_notes is not None:
            effort_notes = override.effort_notes
        if override.summary is not None:
            summary = override.summary
        if override.domains:
            domains.update(override.domains)
        if override.execution:
            execution.update(override.execution)
        if override.provisional_domains is not None:
            provisional_set = set(override.provisional_domains)
            qualitative_set -= provisional_set
        if override.qualitative_domains is not None:
            qualitative_set = set(override.qualitative_domains)
            provisional_set -= qualitative_set
        if override.recommended_efforts:
            recommended_efforts.update(override.recommended_efforts)
        if override.traits is not None:
            if override.traits.ergonomics is not None:
                ergonomics = list(override.traits.ergonomics)
            if override.traits.calibration is not None:
                calibration = list(override.traits.calibration)
        if override.sources_summary is not None:
            sources = list(override.sources_summary)
        else:
            sources.append("curated-override")

    # Skip completely empty unprofiled shells with no domains, execution, traits, card, or override
    has_signal = bool(
        domains or execution or cost_tier or speed or card is not None or override is not None
    )
    if not has_signal:
        return None

    traits_obj: Traits | None = None
    if any(
        (
            speed is not None,
            cost_tier is not None,
            verbosity is not None,
            bool(ergonomics),
            bool(calibration),
        )
    ):
        traits_obj = Traits(
            speed=speed,
            cost_tier=cost_tier,
            verbosity=verbosity,
            ergonomics=ergonomics or None,
            calibration=calibration or None,
        )

    assigned = set(domains.keys()) | set(execution.keys())
    prov_list = sorted(provisional_set & assigned)
    qual_list = sorted((qualitative_set & assigned) - set(prov_list))

    return ModelEntry(
        name=name,
        confidence=confidence,
        graded_effort=graded_effort,
        updated_at=updated_at,
        domains=dict(sorted(domains.items())),
        execution=dict(sorted(execution.items())),
        provisional_domains=prov_list,
        qualitative_domains=qual_list,
        traits=traits_obj,
        recommended_efforts=dict(sorted(recommended_efforts.items())),
        effort_notes=effort_notes,
        summary=summary,
        sources_summary=_dedup_sources(sources),
    )


def compile_capabilities(
    cal_state: CalibrationState,
    cards_dir: Path,
    overrides_dir: Path,
    aliases: dict[str, str],
    out_path: Path,
    *,
    models_dev_etag: str | None = None,
    generated_at: str | None = None,
) -> CapabilitiesDocument:
    """Deterministically compile dist/capabilities.json from calibration_state, cards, and overrides."""
    cards = load_cards(cards_dir)
    overrides = load_overrides(overrides_dir)

    candidate_ids: set[str] = set(cal_state.operational.keys()) | set(cards.keys()) | set(overrides.keys())
    for sc in cal_state.scopes.values():
        if sc.status == "calibrated":
            candidate_ids.update(sc.graded_efforts.keys())
            for est in sc.estimates.values():
                if isinstance(est, dict) and isinstance(est.get("canonical_model_id"), str):
                    candidate_ids.add(est["canonical_model_id"])

    models: dict[str, ModelEntry] = {}
    for cid in sorted(candidate_ids):
        if cid in aliases and cid not in cards and cid not in overrides:
            continue
        entry = _compile_entry(cid, cal_state, cards.get(cid), overrides.get(cid))
        if entry is not None:
            models[cid] = entry

    clean_aliases = {
        alias_id: target_id
        for alias_id, target_id in sorted(aliases.items())
        if target_id in models and alias_id not in models
    }

    doc = CapabilitiesDocument(
        schema_version=1,
        generated_at=generated_at or cal_state.calibrated_at,
        taxonomy_version=cal_state.taxonomy_version or TAXONOMY_VERSION,
        license=DATA_LICENSE,
        models_dev_etag=models_dev_etag,
        aliases=clean_aliases,
        models=models,
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = doc.model_dump(mode="json", exclude_none=True)
    out_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return doc
