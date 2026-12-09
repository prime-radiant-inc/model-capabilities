"""Non-IRT operational pricing, speed bucketing, fast_grunt frozen CDFs, and effort deltas."""

from __future__ import annotations

import math
import re
import statistics
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from modelcaps.schema import (
    CostTier,
    FastGruntCalibration,
    ObservationRecord,
    SpeedBucket,
    Tier,
    load_vendor_families,
)

_PRICE_EPS = 0.01
_LOCAL_PROVIDERS = frozenset({"ollama", "lmstudio", "llama.cpp", "vllm", "local"})
_VENDOR_FAMILIES_PATH = Path(__file__).resolve().parents[3] / "rubric" / "vendor_families.yaml"

_MOE_EXPERT_RE = re.compile(r"(?:^|[^a-z0-9])(\d+)\s*x\s*(\d+(?:\.\d+)?)\s*b(?![a-z0-9])", re.IGNORECASE)
_ACTIVE_SLUG_RE = re.compile(r"(?:^|[^a-z0-9])a\d+(?:\.\d+)?\s*b(?![a-z0-9])", re.IGNORECASE)
_ACTIVE_PROSE_RE = re.compile(r"\d+(?:\.\d+)?\s*[bt]\s+active\b", re.IGNORECASE)
_TOKENS_PROSE_RE = re.compile(r"\d+(?:\.\d+)?\s*[bt]\s+(?:tokens?|context)\b", re.IGNORECASE)
_PARAM_TOTAL_RE = re.compile(r"(?:^|[^a-z0-9])(\d+(?:\.\d+)?)\s*([bt])(?![a-z0-9])", re.IGNORECASE)
# Known MoE checkpoints whose slug embeds active expert size (17b) rather than total weights.
_KNOWN_TOTAL_PARAMS_B: dict[str, float] = {
    "llama-4-scout": 109.0,
    "llama-4-maverick": 400.0,
    "mixtral-8x7b": 47.0,
    "mixtral-8x22b": 141.0,
    "wizardlm-2-8x22b": 141.0,
}


def estimate_params_b(canonical_id: str, name: str = "", description: str = "") -> float | None:
    """Estimate total model weights in billions of parameters from ID, name, or description."""
    low_id = canonical_id.lower()
    for token, total_b in _KNOWN_TOTAL_PARAMS_B.items():
        if token in low_id:
            return total_b

    for text in (canonical_id, name or "", description or ""):
        if not text:
            continue
        moe_match = _MOE_EXPERT_RE.search(text)
        if moe_match:
            experts = int(moe_match.group(1))
            per_expert = float(moe_match.group(2))
            if experts == 8 and abs(per_expert - 7.0) < 0.1:
                return 47.0
            if experts == 8 and abs(per_expert - 22.0) < 0.1:
                return 141.0
            return round(experts * per_expert * 0.84, 1)

        cleaned = _ACTIVE_SLUG_RE.sub(" ", text)
        cleaned = _ACTIVE_PROSE_RE.sub(" ", cleaned)
        cleaned = _TOKENS_PROSE_RE.sub(" ", cleaned)
        matches = list(_PARAM_TOTAL_RE.finditer(cleaned))
        if matches:
            vals: list[float] = []
            for m in matches:
                num = float(m.group(1))
                unit = m.group(2).lower()
                billions = num * 1000.0 if unit == "t" else num
                if 0.1 <= billions <= 10000.0:
                    vals.append(billions)
            if vals:
                return round(max(vals), 1)
    return None


def classify_local_tier(open_weights: bool, params_b: float | None) -> str | None:
    """Classify local-computer hardware tier (4-bit quantization + KV cache) for open-weights models."""
    if not open_weights:
        return None
    if params_b is None or not math.isfinite(params_b) or params_b <= 0.0:
        return "open_unknown"
    if params_b <= 32.0:
        return "laptop_24gb"
    if params_b <= 80.0:
        return "workstation_64gb"
    if params_b <= 150.0:
        return "desktop_128gb"
    return "cluster"


@lru_cache(maxsize=1)
def _vendor_family_map() -> dict[str, str]:
    return load_vendor_families(_VENDOR_FAMILIES_PATH) if _VENDOR_FAMILIES_PATH.exists() else {}


def _finite_num(value: Any) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        f = float(value)
        if math.isfinite(f):
            return f
    return None


def _nonneg_num(value: Any) -> float | None:
    f = _finite_num(value)
    return f if f is not None and f >= 0.0 else None


def select_canonical_price(canonical_id: str, api_rows: list[dict[str, Any]]) -> float | None:
    """Select canonical 3:1 blended $/1M token price, distinguishing explicit $0 free from unknown."""
    vendor = canonical_id.split("/", 1)[0].strip().lower() if "/" in canonical_id else ""
    fam_map = _vendor_family_map()
    vendor_fam = fam_map.get(vendor, vendor)

    fp_exact_pos: list[float] = []
    fp_family_pos: list[float] = []
    other_pos: list[float] = []
    fp_free, open_free = False, False

    for row in api_rows:
        if not isinstance(row, dict):
            continue
        if (rc := row.get("canonical_model_id")) is not None and str(rc).strip() != canonical_id:
            continue
        pid = str(row.get("provider_id") or row.get("provider") or "").strip().lower()
        exact_fp = bool(vendor and pid == vendor)
        family_fp = bool(vendor and pid and fam_map.get(pid, pid) == vendor_fam)
        is_open = bool(row.get("open_weights")) or bool(row.get("local_only")) or pid in _LOCAL_PROVIDERS
        if bool(row.get("local_only")):
            open_free = True

        cost = row.get("cost")
        if not isinstance(cost, dict):
            continue
        inp, out = _nonneg_num(cost.get("input")), _nonneg_num(cost.get("output"))
        if inp is None and out is None:
            continue
        if inp == 0.0 and out == 0.0:
            if exact_fp or family_fp:
                fp_free = True
            elif is_open or not pid:
                open_free = True
            continue

        blended = (3.0 * inp + out) / 4.0 if (inp is not None and out is not None) else float(inp if inp is not None else out)
        if blended <= 0.0:
            continue
        (fp_exact_pos if exact_fp else fp_family_pos if family_fp else other_pos).append(blended)

    for bucket in (fp_exact_pos, fp_family_pos):
        if bucket:
            return float(statistics.median(bucket))
    if fp_free:
        return 0.0
    if other_pos:
        return float(statistics.median(other_pos))
    return 0.0 if open_free else None


def base_cost_tier(blended_price: float | None) -> CostTier | None:
    """Bucket a known 3:1 blended price into base cost_tier before verbosity adjustment."""
    if blended_price is None or not math.isfinite(blended_price) or blended_price < 0.0:
        return None
    if blended_price < 0.50:
        return "$"
    if blended_price <= 3.00:
        return "$$"
    return "$$$" if blended_price <= 15.00 else "$$$$"


def speed_bucket(tok_per_sec: float | None) -> SpeedBucket | None:
    """Bucket output throughput (tok/s) into fast/medium/slow, or None when unknown."""
    if tok_per_sec is None or not math.isfinite(tok_per_sec) or tok_per_sec <= 0.0:
        return None
    if tok_per_sec >= 100.0:
        return "fast"
    return "medium" if tok_per_sec >= 40.0 else "slow"


def _extract_price(inputs: dict[str, Any]) -> float | None:
    return _nonneg_num(inputs["blended_price"] if "blended_price" in inputs else inputs.get("price"))


def _extract_speed(inputs: dict[str, Any]) -> float | None:
    for key in ("tok_per_sec", "tokens_per_sec", "speed"):
        if (v := _finite_num(inputs.get(key))) is not None and v > 0.0:
            return v
    return None


def _extract_floor(inputs: dict[str, Any]) -> float | None:
    for key in ("floor", "floor_score"):
        if (v := _finite_num(inputs.get(key))) is not None:
            return v
    scores = inputs.get("irt_scores") if isinstance(inputs.get("irt_scores"), dict) else inputs
    vals = [v for k in ("software_eng", "tool_use") if (v := _finite_num(scores.get(k))) is not None]
    if vals:
        return sum(vals) / len(vals)
    return _finite_num(scores.get("global"))


def _eval_empirical_cdf(x: float | None, sorted_cdf: list[float] | None) -> tuple[float, bool]:
    if x is None or not math.isfinite(x) or not sorted_cdf:
        return 0.5, True
    xs = sorted(float(v) for v in sorted_cdf)
    if xs[0] == xs[-1]:
        return (0.0 if x < xs[0] else 1.0 if x > xs[0] else 0.5), False
    probs = np.linspace(0.0, 1.0, len(xs))
    ux, inv = np.unique(xs, return_inverse=True)
    up = [float(np.mean(probs[inv == k])) for k in range(len(ux))]
    return float(np.interp(x, ux, up)), False


def _score_axes(
    inputs: dict[str, Any],
    price_cdf: list[float] | None,
    speed_cdf: list[float] | None,
    floor_cdf: list[float] | None,
) -> tuple[float, float, bool]:
    price, speed, floor = _extract_price(inputs), _extract_speed(inputs), _extract_floor(inputs)
    price_x = -math.log(max(price, _PRICE_EPS)) if price is not None else None
    f_p, imp_p = _eval_empirical_cdf(price_x, price_cdf)
    f_s, imp_s = _eval_empirical_cdf(speed, speed_cdf)
    f_f, imp_f = _eval_empirical_cdf(floor, floor_cdf)
    return 0.40 * f_p + 0.35 * f_s + 0.25 * f_f, f_f, (imp_p or imp_s or imp_f)


def calibrate_fast_grunt(active_inputs: list[dict[str, Any]]) -> FastGruntCalibration:
    """Freeze empirical CDF breakpoints and [0, 1] S/A/B/C cutoffs for fast_grunt."""
    p_vals = [-math.log(max(p, _PRICE_EPS)) for r in active_inputs if (p := _extract_price(r)) is not None]
    s_vals = [s for r in active_inputs if (s := _extract_speed(r)) is not None]
    f_vals = [f for r in active_inputs if (f := _extract_floor(r)) is not None]
    p_cdf = sorted(p_vals) if p_vals else None
    s_cdf = sorted(s_vals) if s_vals else None
    f_cdf = sorted(f_vals) if f_vals else None

    scores = [
        _score_axes(r, p_cdf, s_cdf, f_cdf)[0]
        for r in active_inputs
        if _extract_price(r) is not None or _extract_speed(r) is not None
    ]
    cutoffs: dict[Tier, float] | None = None
    if scores:
        arr = np.asarray(scores, dtype=float)
        cutoffs = {"S": float(np.percentile(arr, 85)), "A": float(np.percentile(arr, 60)), "B": float(np.percentile(arr, 25))}
    return FastGruntCalibration(price_cdf=p_cdf, speed_cdf=s_cdf, floor_cdf=f_cdf, cutoffs=cutoffs)


def score_fast_grunt(model_inputs: dict[str, Any], cal: FastGruntCalibration) -> tuple[Tier | None, bool]:
    """Score one model against frozen fast_grunt CDFs, returning (tier_or_None, is_provisional)."""
    if (_extract_price(model_inputs) is None and _extract_speed(model_inputs) is None) or cal.cutoffs is None:
        return None, False
    score, f_floor, is_prov = _score_axes(model_inputs, cal.price_cdf, cal.speed_cdf, cal.floor_cdf)
    tier: Tier = "S" if score >= cal.cutoffs["S"] else "A" if score >= cal.cutoffs["A"] else "B" if score >= cal.cutoffs["B"] else "C"
    if f_floor < 0.25 and tier in ("S", "A"):
        tier = "B"
    return tier, is_prov


def compute_effort_deltas(observations: list[ObservationRecord], graded_effort: str) -> dict[str, dict[str, Any]]:
    """Compute quality/cost/token deltas relative to graded_effort strictly on matched item_keys."""
    base_eff = (graded_effort or "default").strip().lower() or "default"
    by_eff: dict[str, dict[str, ObservationRecord]] = {}
    for obs in observations:
        eff = (obs.effort or "default").strip().lower() or "default"
        ikey = obs.item_key or f"{obs.benchmark}|{obs.version}|{obs.dataset}|{obs.metric.strip() or 'score'}|{obs.variant_condition}|{obs.harness}"
        bucket = by_eff.setdefault(eff, {})
        if (prev := bucket.get(ikey)) is None or (prev.is_vendor_self_report and not obs.is_vendor_self_report):
            bucket[ikey] = obs

    if not (base_items := by_eff.get(base_eff)):
        return {}

    def _meta_num(meta: dict[str, Any], keys: tuple[str, ...]) -> float | None:
        return next((v for k in keys if (v := _finite_num(meta.get(k))) is not None), None)

    def _pair_stats(pairs: list[tuple[float, float]]) -> tuple[float | None, float | None]:
        if not pairs:
            return None, None
        ratios = [o / b for b, o in pairs if b > 0.0]
        return float(statistics.fmean(o - b for b, o in pairs)), (float(statistics.fmean(ratios)) if ratios else None)

    deltas: dict[str, dict[str, Any]] = {}
    for eff in sorted(by_eff):
        if eff == base_eff or not (matched := sorted(set(base_items) & set(by_eff[eff]))):
            continue
        q_pairs, c_pairs, t_pairs = [], [], []
        for ikey in matched:
            b, o = base_items[ikey], by_eff[eff][ikey]
            bq = _finite_num(b.score if b.score is not None else b.win_rate)
            oq = _finite_num(o.score if o.score is not None else o.win_rate)
            if bq is not None and oq is not None:
                q_pairs.append((bq, oq))
            if (bc := _meta_num(b.metadata, ("cost_usd", "cost"))) is not None and (oc := _meta_num(o.metadata, ("cost_usd", "cost"))) is not None:
                c_pairs.append((bc, oc))
            if (bt := _meta_num(b.metadata, ("tokens", "total_tokens", "output_tokens"))) is not None and (ot := _meta_num(o.metadata, ("tokens", "total_tokens", "output_tokens"))) is not None:
                t_pairs.append((bt, ot))

        mean_q, _ = _pair_stats(q_pairs)
        mean_cd, mean_cr = _pair_stats(c_pairs)
        mean_td, mean_tr = _pair_stats(t_pairs)
        deltas[eff] = {
            "n_matched": len(matched),
            "matched_items": matched,
            "mean_score_delta": mean_q,
            "mean_cost_delta": mean_cd,
            "mean_cost_ratio": mean_cr,
            "mean_token_delta": mean_td,
            "mean_token_ratio": mean_tr,
        }
    return deltas
