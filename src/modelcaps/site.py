"""Deterministic static web UI and rubric generator for dist/."""

from __future__ import annotations

import hashlib
import html
import json
import math
import re
from pathlib import Path
from typing import Any

import yaml

from modelcaps.history import (
    build_daily_snapshot,
    build_updates_payload,
    record_snapshot,
    save_updates_history,
)
from modelcaps.licensing import (
    ATTRIBUTION,
    DATA_LICENSE_TEXT,
    NOTICE,
    data_license_payload,
)
from modelcaps.ranker.tiers import assign_irt_tier
from modelcaps.schema import (
    AXIS_LABELS,
    LAYER_A_DOMAINS,
    LAYER_B_EXECUTION,
    CalibrationState,
    CapabilitiesDocument,
    load_taxonomy,
)

_WEB_DIR = Path(__file__).resolve().parent / "web"
_DEFAULT_RUBRIC_DIR = Path(__file__).resolve().parents[2] / "rubric"


def _resolve_rubric_file(rubric_dir: Path, filename: str) -> Path:
    candidate = rubric_dir / filename
    if candidate.exists():
        return candidate
    fallback = _DEFAULT_RUBRIC_DIR / filename
    if fallback.exists():
        return fallback
    return candidate

_AXIS_LABELS = AXIS_LABELS

_SOURCE_DESCRIPTIONS: dict[str, str] = {
    "models-dev": "Canonical model catalog, release metadata, context windows, and provider pricing.",
    "epoch-ai": "Standardized benchmark suites covering coding, math, science, agents, and multimodal tasks.",
    "terminal-bench": "Shell debugging, build/test loops, and system administration evaluations.",
    "aider-polyglot": "Multi-language code editing and repository patch accuracy benchmarks.",
    "intelligence-ai": "Independent capability analyses, effort curves, and operational benchmarks.",
    "open-evals": "Public leaderboards and arena ratings ingested through OpenRouter and DesignArena.",
    "qualitative-synthesis": "Evidence-backed frontier cards synthesized and validated across vendor families.",
    "curated-override": "Explicit repository maintainer override applied on top of compiled rankings.",
}

_SPEED_DESCRIPTIONS: dict[str, str] = {
    "fast": "At least 100 output tokens per second.",
    "medium": "40 to 99 output tokens per second.",
    "slow": "Under 40 output tokens per second.",
}

_COST_DESCRIPTIONS: dict[str, str] = {
    "$": "Under $0.50 per 1M blended tokens (3:1 input-to-output) or verified free.",
    "$$": "$0.50 to $3.00 per 1M blended tokens.",
    "$$$": "$3.00 to $15.00 per 1M blended tokens.",
    "$$$$": "Above $15.00 per 1M blended tokens, or bumped up one tier when verbosity is verbose.",
}

_VERBOSITY_DESCRIPTIONS: dict[str, str] = {
    "concise": "Short, direct responses with minimal filler or redundant tool narration.",
    "moderate": "Balanced explanations and structured replies appropriate to task complexity.",
    "verbose": "Lengthy explanations or heavy token output; bumps compiled cost_tier up one band (capped at $$$$).",
}

_TIER_META: tuple[dict[str, str], ...] = (
    {
        "tier": "S",
        "band": "Top ~10% frontier",
        "summary": "Clears the 90th percentile of the rolling 6-month active cohort and stays within 4.0 points (0.4 SD) of the robust scope frontier ceiling. Best-in-class current reliability.",
    },
    {
        "tier": "A",
        "band": "65th to 90th pct",
        "summary": "Strong production contender in the current 6-month cohort, with minor caveats or a clear gap below the tight S frontier ceiling.",
    },
    {
        "tier": "B",
        "band": "30th to 65th pct",
        "summary": "Capable on routine tasks, with noticeable gaps on demanding multi-step edge cases.",
    },
    {
        "tier": "C",
        "band": "Bottom 30%",
        "summary": "Unsuitable as a primary pick for demanding work on this axis (also the cap for fast_grunt when cost is $$$$ or speed is slow).",
    },
)

_PRINCIPLES: tuple[dict[str, str], ...] = (
    {
        "title": "Rolling 6-month frontier curve",
        "body": "Cutoffs calibrate daily against models released within the trailing 180 days. Older models stay scored on the same scale and naturally drop from S to A, B, or C as newer generations advance the frontier.",
    },
    {
        "title": "Independent benchmarks only for IRT",
        "body": "IRT scopes calibrate strictly on independent third-party benchmark suites (Epoch AI, Terminal-Bench, OpenRouter DesignArena) with at least 5 active models. Cherry-picked vendor self-reports are excluded, and single-model or retired items age out automatically.",
    },
    {
        "title": "Benchmark ranker vs qualitative cards",
        "body": "Phase 2 (Expected Fisher Beta-IRT ranker + frozen-CDF fast_grunt) owns every benchmark-backed Layer A/B tier, cost_tier, and speed. Phase 3 qualitative cards add summaries, effort sweet spots, Layer C traits, and qualitative tiers strictly for unbenchmarked axes.",
    },
    {
        "title": "Derived-only output and cross-family validation",
        "body": "Published capabilities ship discrete tiers, effort guidance, behavioral tags, and short summaries without raw third-party score dumps. Every qualitative card is validated by a model from a different vendor family and checked by SHA-256 digests.",
    },
)

_EFFORT_GUIDANCE: tuple[str, ...] = (
    "Every row grades a model at its modal independent benchmarked effort (graded_effort), with nearest-effort fallback for suites evaluated at an adjacent setting so frontier models keep full benchmark coverage.",
    "recommended_efforts specifies a practical default effort plus domain-specific overrides when stepping up (for example to high or xhigh on architecture, science_math, or tough terminal tasks) pays off.",
    "effort_notes highlights cost-quality sweet spots and inverse-scaling traps where max or xhigh adds latency or over-engineering without meaningful quality gains.",
)


def _strip_md_inline(text: str) -> str:
    """Clean lightweight inline markdown formatting into plain display prose."""
    cleaned = re.sub(r"`([^`]+)`", r"\1", text)
    cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", cleaned)
    return " ".join(cleaned.split())


def _parse_markdown_axis_tables(rubric_md: str) -> dict[str, tuple[str, str, str]]:
    """Extract (scope, s_criteria, abc_criteria) for every backticked key row in rubric markdown."""
    rows: dict[str, tuple[str, str, str]] = {}
    for line in rubric_md.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or not stripped.endswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cells) != 4:
            continue
        key_match = re.fullmatch(r"`([a-z0-9_]+)`", cells[0])
        if not key_match:
            continue
        key = key_match.group(1)
        rows[key] = (
            _strip_md_inline(cells[1]),
            _strip_md_inline(cells[2]),
            _strip_md_inline(cells[3]),
        )
    return rows


def _parse_trait_bullets(rubric_md: str) -> dict[str, str]:
    """Extract descriptions for backticked behavioral tags from Layer C bullet lists."""
    found: dict[str, str] = {}
    pattern = re.compile(r"^\s*-\s+`([a-z0-9_]+)`\s*:\s*(.+)$")
    for line in rubric_md.splitlines():
        match = pattern.match(line)
        if not match:
            continue
        found[match.group(1)] = _strip_md_inline(match.group(2))
    return found


def _load_canonical_benchmarks(benchmark_map_path: Path) -> list[dict[str, Any]]:
    raw = yaml.safe_load(benchmark_map_path.read_text(encoding="utf-8")) or {}
    entries = raw.get("benchmarks") if isinstance(raw, dict) else {}
    if not isinstance(entries, dict):
        return []

    by_name: dict[str, dict[str, Any]] = {}
    for name, cfg in entries.items():
        if not isinstance(cfg, dict):
            continue
        canonical = str(cfg.get("canonical_name") or name).strip()
        domains = [str(d) for d in (cfg.get("domains") or [])]
        scale_type = str(cfg.get("scale_type") or "accuracy")
        harness_sensitive = bool(cfg.get("harness_sensitive", False))
        if canonical not in by_name:
            by_name[canonical] = {
                "name": canonical,
                "domains": list(domains),
                "scale_type": scale_type,
                "harness_sensitive": harness_sensitive,
            }
        else:
            existing = by_name[canonical]
            for dom in domains:
                if dom not in existing["domains"]:
                    existing["domains"].append(dom)
            existing["harness_sensitive"] = existing["harness_sensitive"] or harness_sensitive

    return sorted(by_name.values(), key=lambda b: b["name"].lower())


def _load_vendor_family_groups(vendor_families_path: Path) -> list[dict[str, Any]]:
    raw = yaml.safe_load(vendor_families_path.read_text(encoding="utf-8")) or {}
    families = raw.get("families") if isinstance(raw, dict) else {}
    if not isinstance(families, dict):
        return []

    groups: list[dict[str, Any]] = []
    for family, aliases in sorted(families.items()):
        if isinstance(aliases, list):
            members = [str(a).strip() for a in aliases if str(a).strip()]
        else:
            members = [str(family)]
        groups.append({"family": str(family), "members": members})
    return groups


def _humanize_slug(slug: str) -> str:
    return slug.replace("_", " ").capitalize()


def build_rubric_payload(rubric_dir: Path) -> dict[str, Any]:
    """Assemble the complete human-readable rubric payload from rubric/ YAML and Markdown files."""
    taxonomy = load_taxonomy(_resolve_rubric_file(rubric_dir, "taxonomy.yaml"))
    rubric_md = _resolve_rubric_file(rubric_dir, "synthesis_rubric.md").read_text(encoding="utf-8")
    axis_tables = _parse_markdown_axis_tables(rubric_md)
    trait_bullets = _parse_trait_bullets(rubric_md)
    benchmarks = _load_canonical_benchmarks(_resolve_rubric_file(rubric_dir, "benchmark_map.yaml"))
    vendor_families = _load_vendor_family_groups(_resolve_rubric_file(rubric_dir, "vendor_families.yaml"))

    benchmarks_by_axis: dict[str, list[str]] = {}
    for bench in benchmarks:
        for dom in bench["domains"]:
            benchmarks_by_axis.setdefault(dom, []).append(bench["name"])

    domains_out: list[dict[str, Any]] = []
    for key, scope in taxonomy["domains"].items():
        label, short_label = _AXIS_LABELS.get(key, (_humanize_slug(key), _humanize_slug(key)))
        _, s_crit, abc_crit = axis_tables.get(key, (scope, "", ""))
        domains_out.append(
            {
                "key": key,
                "label": label,
                "short_label": short_label,
                "scope": scope,
                "s_criteria": s_crit,
                "abc_criteria": abc_crit,
                "benchmarks": benchmarks_by_axis.get(key, []),
                "is_operational": key == "fast_grunt",
            }
        )

    execution_out: list[dict[str, Any]] = []
    for key, scope in taxonomy["execution"].items():
        label, short_label = _AXIS_LABELS.get(key, (_humanize_slug(key), _humanize_slug(key)))
        _, s_crit, abc_crit = axis_tables.get(key, (scope, "", ""))
        execution_out.append(
            {
                "key": key,
                "label": label,
                "short_label": short_label,
                "scope": scope,
                "s_criteria": s_crit,
                "abc_criteria": abc_crit,
                "benchmarks": benchmarks_by_axis.get(key, []),
            }
        )

    traits_in = taxonomy["traits"]
    traits_out = {
        "speed": [
            {
                "key": k,
                "label": _humanize_slug(k),
                "description": _SPEED_DESCRIPTIONS.get(k, ""),
                "owner": "Phase 2+4 (deterministic)",
            }
            for k in traits_in["speed"]
        ],
        "cost_tier": [
            {
                "key": k,
                "label": k,
                "description": _COST_DESCRIPTIONS.get(k, ""),
                "owner": "Phase 2+4 (deterministic)",
            }
            for k in traits_in["cost_tier"]
        ],
        "verbosity": [
            {
                "key": k,
                "label": _humanize_slug(k),
                "description": _VERBOSITY_DESCRIPTIONS.get(k, ""),
                "owner": "Phase 3 (qualitative card)",
            }
            for k in traits_in["verbosity"]
        ],
        "ergonomics": [
            {
                "key": k,
                "label": _humanize_slug(k),
                "description": trait_bullets.get(k, ""),
                "owner": "Phase 3 (qualitative card)",
            }
            for k in traits_in["ergonomics"]
        ],
        "calibration": [
            {
                "key": k,
                "label": _humanize_slug(k),
                "description": trait_bullets.get(k, ""),
                "owner": "Phase 3 (qualitative card)",
            }
            for k in traits_in["calibration"]
        ],
    }

    sources_out = [
        {
            "key": tag,
            "description": _SOURCE_DESCRIPTIONS.get(tag, ""),
        }
        for tag in taxonomy["sources_summary"]
    ]

    return {
        "taxonomy_version": taxonomy["taxonomy_version"],
        "tiers": list(_TIER_META),
        "principles": list(_PRINCIPLES),
        "domains": domains_out,
        "execution": execution_out,
        "traits": traits_out,
        "effort_levels": list(taxonomy["effort_levels"]),
        "effort_guidance": list(_EFFORT_GUIDANCE),
        "sources_summary": sources_out,
        "benchmarks": benchmarks,
        "vendor_families": vendor_families,
    }


def _compute_pareto_ids(points: list[dict[str, Any]]) -> list[str]:
    """Return canonical IDs on the strict cost-vs-capability Pareto frontier (low price, high c)."""
    ordered = sorted(points, key=lambda p: (p["price"], -p["c"], p["id"]))
    frontier: list[str] = []
    best_c = -math.inf
    for pt in ordered:
        if pt["c"] > best_c:
            frontier.append(pt["id"])
            best_c = pt["c"]
    return frontier


def build_frontier_payload(
    cal_state: CalibrationState,
    doc: CapabilitiesDocument,
    rubric_dir: Path,
) -> dict[str, Any]:
    """Build derived-only cost-vs-capability Pareto frontier data for all calibrated scopes."""
    taxonomy = load_taxonomy(_resolve_rubric_file(rubric_dir, "taxonomy.yaml"))
    domain_scopes = taxonomy.get("domains") or {}
    exec_scopes = taxonomy.get("execution") or {}

    ordered_keys: list[tuple[str, str, str, str, str]] = [
        (
            "global",
            "Overall frontier",
            "Overall",
            "Pooled capability across all independent benchmark suites.",
            "overall",
        ),
        *(
            (
                k,
                _AXIS_LABELS.get(k, (_humanize_slug(k), _humanize_slug(k)))[0],
                _AXIS_LABELS.get(k, (_humanize_slug(k), _humanize_slug(k)))[1],
                str(domain_scopes.get(k) or ""),
                "domains",
            )
            for k in LAYER_A_DOMAINS
            if k != "fast_grunt"
        ),
        *(
            (
                k,
                _AXIS_LABELS.get(k, (_humanize_slug(k), _humanize_slug(k)))[0],
                _AXIS_LABELS.get(k, (_humanize_slug(k), _humanize_slug(k)))[1],
                str(exec_scopes.get(k) or ""),
                "execution",
            )
            for k in LAYER_B_EXECUTION
        ),
    ]

    provider_names: dict[str, str] = {}
    categories: list[dict[str, Any]] = []
    for scope_key, label, short_label, scope_desc, layer in ordered_keys:
        sc = cal_state.scopes.get(scope_key)
        if sc is None or sc.status != "calibrated" or not sc.cutoffs:
            continue

        points: list[dict[str, Any]] = []
        unpriced_count = 0
        for cid in sorted(sc.graded_efforts.keys()):
            entry = doc.models.get(cid)
            if entry is None:
                continue
            eff = sc.graded_efforts[cid]
            est = sc.estimates.get(f"{cid}|{eff}")
            if not isinstance(est, dict):
                continue
            c_raw = est.get("c_hat")
            se_raw = est.get("se")
            if not isinstance(c_raw, (int, float)) or not math.isfinite(c_raw):
                continue
            if not isinstance(se_raw, (int, float)) or not math.isfinite(se_raw):
                continue

            op = cal_state.operational.get(cid) or {}
            price_raw = op.get("blended_price")
            if not isinstance(price_raw, (int, float)) or not math.isfinite(price_raw) or price_raw <= 0:
                unpriced_count += 1
                continue

            if scope_key == "global":
                tier, is_prov = assign_irt_tier(
                    float(c_raw), float(se_raw), int(est.get("n_unsaturated", 0)), sc
                )
            else:
                tier_lookup = entry.domains.get(scope_key) or entry.execution.get(scope_key)
                if tier_lookup is None:
                    continue
                tier = tier_lookup
                is_prov = scope_key in entry.provisional_domains

            vendor = cid.split("/", 1)[0] if "/" in cid else "unknown"
            prov_list = [str(p) for p in (op.get("providers") or []) if isinstance(p, str)]
            for pid, pname in (op.get("provider_names") or {}).items():
                if isinstance(pid, str) and isinstance(pname, str):
                    provider_names.setdefault(pid, pname)
            rel_date = str(op.get("release_date") or entry.updated_at[:10])[:10]
            points.append(
                {
                    "id": cid,
                    "name": entry.name,
                    "vendor": vendor,
                    "price": round(float(price_raw), 4),
                    "c": round(float(c_raw), 2),
                    "se": round(float(se_raw), 2),
                    "tier": tier,
                    "provisional": bool(is_prov),
                    "active": bool(op.get("active", False)),
                    "effort": eff,
                    "release_date": rel_date,
                    "open_weights": bool(op.get("open_weights", False)),
                    "local_tier": op.get("local_tier"),
                    "params_b": op.get("params_b"),
                    "providers": prov_list,
                }
            )

        if not points:
            continue

        pareto_ids = _compute_pareto_ids(points)
        categories.append(
            {
                "key": scope_key,
                "label": label,
                "short_label": short_label,
                "scope": scope_desc,
                "layer": layer,
                "cutoffs": {k: round(float(v), 2) for k, v in sorted(sc.cutoffs.items())},
                "unpriced_count": unpriced_count,
                "pareto_ids": pareto_ids,
                "points": points,
            }
        )

    return {
        "schema_version": 1,
        "generated_at": doc.generated_at,
        "taxonomy_version": doc.taxonomy_version,
        "license": data_license_payload(),
        "provider_names": dict(sorted(provider_names.items())),
        "categories": categories,
    }


def build_explorer_payload(
    cal_state: CalibrationState,
    doc: CapabilitiesDocument,
    rubric_dir: Path,
) -> dict[str, Any]:
    """Build derived explorer metadata (providers, open-weights/local tiers, release dates, scope ranks, eval standings)."""
    del rubric_dir  # reserved for future taxonomy extensions

    # Precompute rank & total per calibrated scope over compiled models
    scope_rankings: dict[str, dict[str, dict[str, Any]]] = {}
    for scope_key, sc in cal_state.scopes.items():
        if sc.status != "calibrated" or not sc.cutoffs:
            continue
        rows: list[tuple[float, str, float]] = []
        for cid, eff in sc.graded_efforts.items():
            if cid not in doc.models:
                continue
            est = sc.estimates.get(f"{cid}|{eff}")
            if not isinstance(est, dict):
                continue
            c_raw, se_raw = est.get("c_hat"), est.get("se")
            if isinstance(c_raw, (int, float)) and isinstance(se_raw, (int, float)):
                rows.append((float(c_raw), cid, float(se_raw)))
        rows.sort(key=lambda r: (-r[0], r[1]))
        total = len(rows)
        s_cut = round(float(sc.cutoffs["S"]), 2)
        scope_map: dict[str, dict[str, Any]] = {}
        for rank, (c_val, cid, se_val) in enumerate(rows, start=1):
            scope_map[cid] = {
                "c": round(c_val, 2),
                "se": round(se_val, 2),
                "rank": rank,
                "total": total,
                "s_cut": s_cut,
            }
        scope_rankings[scope_key] = scope_map

    provider_names: dict[str, str] = {}
    models_out: dict[str, dict[str, Any]] = {}
    for cid in sorted(doc.models.keys()):
        entry = doc.models[cid]
        op = cal_state.operational.get(cid) or {}
        prov_list = [str(p) for p in (op.get("providers") or []) if isinstance(p, str)]
        for pid, pname in (op.get("provider_names") or {}).items():
            if isinstance(pid, str) and isinstance(pname, str):
                provider_names.setdefault(pid, pname)

        model_scopes: dict[str, dict[str, Any]] = {}
        for scope_key, smap in scope_rankings.items():
            if cid in smap:
                model_scopes[scope_key] = smap[cid]

        rel_date = str(op.get("release_date") or entry.updated_at[:10])[:10]
        models_out[cid] = {
            "release_date": rel_date,
            "open_weights": bool(op.get("open_weights", False)),
            "params_b": op.get("params_b"),
            "local_tier": op.get("local_tier"),
            "license": op.get("license"),
            "weights_url": op.get("weights_url"),
            "providers": prov_list,
            "scopes": dict(sorted(model_scopes.items())),
            "evals": list(op.get("eval_standings") or []),
        }

    return {
        "schema_version": 1,
        "generated_at": doc.generated_at,
        "taxonomy_version": doc.taxonomy_version,
        "license": data_license_payload(),
        "provider_names": dict(sorted(provider_names.items())),
        "models": models_out,
    }


_SHORT_AXIS_CODE: dict[str, str] = {
    "software_eng": "sw",
    "terminal_ops": "term",
    "code_review": "rev",
    "architecture": "arch",
    "perf_opt": "perf",
    "ui_visual": "ui",
    "office_deliverables": "off",
    "research_synthesis": "res",
    "science_math": "math",
    "cybersecurity": "sec",
    "regulated_domains": "reg",
    "writing_creative": "writ",
    "multilingual": "mling",
    "fast_grunt": "fg",
    "tool_use": "tool",
    "computer_use": "gui",
    "vision_docs": "vis",
    "long_context": "lctx",
    "long_horizon": "hor",
    "orchestration": "orch",
}


def _fmt_price_md(price: float | None) -> str:
    if price is None or not math.isfinite(price) or price <= 0.0:
        return "unpriced"
    if price < 0.1:
        return f"${price:.3f}"
    if price < 1.0:
        return f"${price:.2f}"
    if price < 10.0:
        return f"${int(price)}" if abs(price - round(price)) < 1e-6 else f"${price:.2f}"
    return f"${int(price)}" if abs(price - round(price)) < 1e-6 else f"${price:.1f}"


def _fmt_params_tag(open_weights: bool, params_b: float | None, local_tier: str | None) -> str:
    if not open_weights:
        return ""
    p_str = ""
    if params_b is not None:
        if params_b >= 1000.0:
            p_str = f"{params_b / 1000.0:.1f}T"
        elif abs(params_b - round(params_b)) < 1e-6:
            p_str = f"{int(params_b)}B"
        else:
            p_str = f"{params_b:.1f}B"
    ram_map = {
        "laptop_24gb": "<=24GB",
        "workstation_64gb": "<=64GB",
        "desktop_128gb": "<=128GB",
    }
    ram = ram_map.get(local_tier or "", "")
    parts = ["open", p_str, ram]
    return " ".join(x for x in parts if x)


def _select_pareto_knees(points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Select meaningful cost-vs-capability Pareto knee points without micro-step clutter."""
    ordered = sorted(points, key=lambda p: (p["price"], -p["c"], p["id"]))
    raw: list[dict[str, Any]] = []
    best_c = -math.inf
    for pt in ordered:
        if pt["c"] > best_c:
            raw.append(pt)
            best_c = pt["c"]
    if not raw:
        return []

    has_cheap_ab = any(p["tier"] in ("S", "A", "B") and p["price"] <= 0.50 for p in raw)
    filtered = [
        p
        for p in raw
        if not (has_cheap_ab and p["tier"] == "C")
    ] or raw

    first_s_id = next((p["id"] for p in filtered if p["tier"] == "S"), None)
    peak_id = filtered[-1]["id"]

    knees: list[dict[str, Any]] = []
    for pt in filtered:
        is_key = pt["id"] in (first_s_id, peak_id)
        if not knees:
            knees.append(pt)
            continue
        prev = knees[-1]
        if prev["price"] > 0.0 and pt["price"] > 0.0:
            price_ratio = pt["price"] / prev["price"]
            gain = pt["c"] - prev["c"]
            if price_ratio < 1.22 and prev["id"] != first_s_id:
                knees[-1] = pt
                continue
            if not is_key and gain < 1.5 and price_ratio >= 1.4:
                continue
            if not is_key and gain < 1.0:
                continue
        knees.append(pt)
    return knees


def build_agent_markdown(
    cal_state: CalibrationState,
    doc: CapabilitiesDocument,
    rubric_dir: Path,
) -> str:
    """Build a compact, token-efficient Markdown routing guide for LLM agents."""
    frontier = build_frontier_payload(cal_state, doc, rubric_dir)
    taxonomy = load_taxonomy(_resolve_rubric_file(rubric_dir, "taxonomy.yaml"))
    categories = frontier["categories"]
    op = cal_state.operational

    lines: list[str] = [
        f"# Model Capabilities Routing Guide (`{doc.taxonomy_version}`, updated {doc.generated_at[:10]})",
        "",
        "Compact cost-vs-capability guide for selecting models and delegating subtasks.",
        "- **Price:** 3:1 blended paid API `$/1M` tokens `(3 * input + output) / 4`. Open-weights models without paid API pricing are omitted from cost Pareto ladders and still listed under Section 2 local-computer picks.",
        "- **Index:** Derived Beta-IRT reporting scale `140 +/- 10` calibrated daily on the rolling 6-month active cohort (`+10` = 1 SD).",
        "- **Tiers:** `S` top ~10% frontier (within 4 pts of scope ceiling), `A` 65-90%, `B` 30-65%, `C` bottom 30%; `*` marks thin/provisional evidence.",
        "- **How to route:** Pick **Budget** (`<= $0.50`) for routine subtasks, **Value** (`$1-$4`) for high-quality daily work, or **Peak** (`$6-$16`) for hard reasoning and multi-file work. If your configured provider lacks the listed leader, pick from Other S-tier peers or Section 3.",
        "",
        "## 1. Cost-vs-Capability Ladders by Task",
        "",
    ]

    featured_ids: set[str] = set()
    global_by_id: dict[str, dict[str, Any]] = {}
    for cat in categories:
        if cat["key"] == "global":
            global_by_id = {p["id"]: p for p in cat["points"]}
            break

    for cat in categories:
        pts = cat["points"]
        knees = _select_pareto_knees(pts)
        knee_ids = {p["id"] for p in knees}
        featured_ids.update(knee_ids)

        s_peers = sorted(
            [p for p in pts if p["tier"] == "S" and p["id"] not in knee_ids],
            key=lambda p: (-p["c"], p["price"], p["id"]),
        )
        featured_ids.update(p["id"] for p in s_peers)

        open_pts = [p for p in pts if p["open_weights"] and p["tier"] in ("S", "A", "B")]
        open_knees = _select_pareto_knees(open_pts) if open_pts else []
        open_picks: list[dict[str, Any]] = []
        if open_knees:
            top_open = open_knees[-1]
            budget_open = next(
                (p for p in open_knees if p["id"] != top_open["id"] and p["price"] <= 0.50),
                None,
            )
            if budget_open is not None:
                open_picks.append(budget_open)
            open_picks.append(top_open)
            featured_ids.update(p["id"] for p in open_picks)

        def fmt_step(p: dict[str, Any]) -> str:
            star = "*" if p["provisional"] else ""
            wtag = _fmt_params_tag(p["open_weights"], p.get("params_b"), p.get("local_tier"))
            extra = f", {wtag}" if wtag else ""
            return f"`{p['id']}` ({_fmt_price_md(p['price'])}, {p['tier']}{star} {p['c']:.0f}, {p['effort']}{extra})"

        lines.append(f"### {cat['label']} (`{cat['key']}`)")
        if cat["scope"]:
            lines.append(cat["scope"])
        lines.append("- **Pareto ladder:** " + " -> ".join(fmt_step(p) for p in knees))
        if s_peers:
            lines.append("- **Other S-tier:** " + ", ".join(fmt_step(p) for p in s_peers[:5]))
        if open_picks and not all(p["id"] in knee_ids for p in open_picks):
            lines.append("- **Open weights:** " + ", ".join(fmt_step(p) for p in open_picks))
        lines.append("")

    # Non-IRT fast_grunt bulk triage section (S/A fast_grunt with <= $0.30/1M and B+ overall floor)
    fg_candidates: list[tuple[float, float, str, dict[str, Any]]] = []
    for cid, entry in doc.models.items():
        if entry.domains.get("fast_grunt") not in ("S", "A"):
            continue
        g_pt = global_by_id.get(cid)
        if g_pt is None or g_pt["tier"] not in ("S", "A", "B"):
            continue
        price = float(g_pt["price"])
        if price > 0.30:
            continue
        fg_candidates.append((-g_pt["c"], price, cid, g_pt))
    fg_candidates.sort()
    if fg_candidates:
        lines.append("### Fast bulk and triage (`fast_grunt`)")
        lines.append("Cheap, low-latency triage, extraction, classification, and bulk subtasks (<= $0.30/1M with B+ overall floor).")
        fg_str = ", ".join(
            f"`{cid}` ({_fmt_price_md(pt['price'])}, overall {pt['tier']} {pt['c']:.0f}, {pt['effort']})"
            for _, _, cid, pt in fg_candidates[:6]
        )
        lines.append(f"- **Top picks:** {fg_str}")
        featured_ids.update(cid for _, _, cid, _ in fg_candidates[:6])
        lines.append("")

    # Section 2: Open-weights & Local computer picks
    lines.append("## 2. Open-Weights and Local-Computer Picks")
    lines.append("")
    global_pts = list(global_by_id.values())
    ow_global = _select_pareto_knees([p for p in global_pts if p["open_weights"]])
    if ow_global:
        lines.append(
            "- **Hosted / cluster open weights (Overall Pareto):** "
            + " -> ".join(
                f"`{p['id']}` ({_fmt_price_md(p['price'])}, {p['tier']} {p['c']:.0f}, {_fmt_params_tag(True, p.get('params_b'), p.get('local_tier'))})"
                for p in ow_global
            )
        )
        featured_ids.update(p["id"] for p in ow_global)

    # Include both priced and unpriced calibrated open-weights models for local-computer hardware picks.
    global_sc = cal_state.scopes.get("global")
    local_pool: list[dict[str, Any]] = []
    if global_sc is not None and global_sc.status == "calibrated" and global_sc.cutoffs:
        for cid, eff in global_sc.graded_efforts.items():
            if cid not in doc.models:
                continue
            m_op = op.get(cid) or {}
            ltier = m_op.get("local_tier")
            if not m_op.get("open_weights") or ltier not in ("laptop_24gb", "workstation_64gb", "desktop_128gb"):
                continue
            est = global_sc.estimates.get(f"{cid}|{eff}")
            if not isinstance(est, dict):
                continue
            c_raw, se_raw = est.get("c_hat"), est.get("se")
            if not isinstance(c_raw, (int, float)) or not isinstance(se_raw, (int, float)):
                continue
            tier, _ = assign_irt_tier(float(c_raw), float(se_raw), int(est.get("n_unsaturated", 0)), global_sc)
            raw_p = m_op.get("blended_price")
            p_val = float(raw_p) if isinstance(raw_p, (int, float)) and math.isfinite(raw_p) and raw_p > 0 else None
            local_pool.append(
                {
                    "id": cid,
                    "c": round(float(c_raw), 2),
                    "tier": tier,
                    "price": p_val,
                    "params_b": m_op.get("params_b"),
                    "local_tier": ltier,
                }
            )

    local_buckets = [
        ("Desktop `<= 128 GB` RAM (`<= 150B` at Q4)", {"laptop_24gb", "workstation_64gb", "desktop_128gb"}),
        ("Workstation `<= 64 GB` RAM (`<= 80B` at Q4)", {"laptop_24gb", "workstation_64gb"}),
        ("Laptop / 24 GB GPU (`<= 32B` at Q4)", {"laptop_24gb"}),
    ]
    for label, allowed_tiers in local_buckets:
        matches = sorted(
            [p for p in local_pool if p.get("local_tier") in allowed_tiers],
            key=lambda p: (-p["c"], p["price"] if p["price"] is not None else math.inf, p["id"]),
        )[:3]
        if matches:
            featured_ids.update(p["id"] for p in matches[:2])
            items = ", ".join(
                f"`{p['id']}` ({_fmt_params_tag(True, p.get('params_b'), p.get('local_tier'))}, "
                f"{_fmt_price_md(p['price']) + ' hosted' if p['price'] is not None else 'local weights'}, "
                f"overall {p['tier']} {p['c']:.0f})"
                for p in matches
            )
            lines.append(f"- **Local computer {label}:** {items}")
    lines.append("")

    # Section 3: Compact directory of active featured + profiled models with effort guidance
    lines.append("## 3. Active Model Quick Reference")
    lines.append("")
    for cid, entry in doc.models.items():
        if entry.summary and cid in global_by_id and (op.get(cid) or {}).get("active"):
            featured_ids.add(cid)

    ref_rows: list[tuple[float, str]] = []
    for cid in sorted(featured_ids):
        if cid not in doc.models:
            continue
        g_c = global_by_id[cid]["c"] if cid in global_by_id else 0.0
        ref_rows.append((-g_c, cid))
    ref_rows.sort()

    for _, cid in ref_rows:
        entry = doc.models[cid]
        m_op = op.get(cid) or {}
        price = m_op.get("blended_price")
        wtag = _fmt_params_tag(bool(m_op.get("open_weights")), m_op.get("params_b"), m_op.get("local_tier"))
        g_pt = global_by_id.get(cid)
        ov_str = f"overall:{g_pt['tier']}({g_pt['c']:.0f})" if g_pt else ""

        axis_bits: list[str] = []
        prov = set(entry.provisional_domains)
        for k in (*(d for d in LAYER_A_DOMAINS if d != "fast_grunt"), *LAYER_B_EXECUTION):
            t = entry.domains.get(k) or entry.execution.get(k)
            if t:
                code = _SHORT_AXIS_CODE.get(k, k)
                axis_bits.append(f"{code}:{t}{'*' if k in prov else ''}")
        if entry.domains.get("fast_grunt") in ("S", "A"):
            axis_bits.append(f"fg:{entry.domains['fast_grunt']}")

        eff_str = f"eff:{entry.graded_effort}"
        if entry.recommended_efforts:
            rec_parts = []
            for rk in sorted(entry.recommended_efforts, key=lambda x: ("" if x == "default" else x)):
                short_rk = "def" if rk == "default" else _SHORT_AXIS_CODE.get(rk, rk)
                rec_parts.append(f"{short_rk}={entry.recommended_efforts[rk]}")
            eff_str += f" (rec {','.join(rec_parts)})"

        meta_bits = [_fmt_price_md(price), eff_str]
        if wtag:
            meta_bits.append(wtag)
        if ov_str:
            meta_bits.append(ov_str)

        lines.append(f"- `{cid}` | {' | '.join(meta_bits)} | {' '.join(axis_bits)}")
        note = entry.effort_notes or entry.summary
        if note:
            lines.append(f"  {note}")

    calibrated_keys = {c["key"] for c in categories}
    uncalibrated = [
        k
        for k in (*(d for d in taxonomy["domains"] if d != "fast_grunt"), *taxonomy["execution"])
        if k not in calibrated_keys
    ]
    lines.append("")
    lines.append("## 4. Coverage Gaps and Full Data")
    lines.append("")
    if uncalibrated:
        lines.append(
            "- **Currently uncalibrated axes (awaiting >= 5 active models on independent suites):** "
            + ", ".join(f"`{k}`" for k in uncalibrated)
        )
    lines.append(
        "- **Interactive explorer, Pareto charts, and rubric:** https://primeradiant.com/model-capabilities/"
    )
    lines.append(
        "- **Machine-readable JSON:** `capabilities.json` (all models) and `frontier.json` (cost-vs-capability coordinates)."
    )
    lines.append("")
    lines.extend(_license_markdown_lines())
    return "\n".join(lines)


def _license_markdown_lines() -> list[str]:
    return [
        "## License and Attribution",
        "",
        ATTRIBUTION,
        "",
        NOTICE,
        "",
    ]


def build_llms_txt(doc: CapabilitiesDocument) -> str:
    """Build standard llms.txt entrypoint explaining the catalog and linking Markdown and JSON feeds."""
    return "\n".join(
        [
            "# Model Capabilities",
            "",
            f"> Daily calibrated LLM capability ratings, cost-vs-capability Pareto ladders, and routing guides across 14 task domains and 6 agentic execution axes (`taxonomy_version: {doc.taxonomy_version}`, `{len(doc.models)}` models, updated `{doc.generated_at[:10]}`).",
            "",
            "Published by Prime Radiant from independent public benchmark suites (Epoch AI, LMArena CC-BY 4.0, OpenRouter DesignArena and capability indices, Terminal-Bench, Sierra tau2-bench, OSWorld-V2) and models.dev pricing/metadata.",
            "",
            "## Start Here (Recommended for Agents)",
            "",
            "- [Agent Routing Guide (Markdown)](https://primeradiant.com/model-capabilities/capabilities.md): Compact Markdown cost-vs-capability Pareto ladders by task, open-weights and local-computer picks, and effort sweet spots. Read this first when choosing which model to use or delegate to.",
            "- [Agent Reporting Instructions (agents.md)](https://primeradiant.com/model-capabilities/agents.md): How agents should report data issues, entity-resolution misses, or missing benchmark feeds on GitHub.",
            "",
            "## Machine-Readable Artifacts",
            "",
            "- [Full Model Catalog (capabilities.json)](https://primeradiant.com/model-capabilities/capabilities.json): Canonical `schema_version: 1` JSON keyed by `models.dev` canonical model IDs for harnesses intersecting locally configured providers.",
            "- [Pareto Frontier Coordinates (frontier.json)](https://primeradiant.com/model-capabilities/frontier.json): Derived Beta-IRT reporting scores (`140 +/- 10`), standard errors, blended `$/1M` prices, and non-dominated Pareto frontiers per calibrated category.",
            "- [Explorer Metadata & Eval Standings (explorer.json)](https://primeradiant.com/model-capabilities/explorer.json): Hosting providers, open-weights and 4-bit local-hardware tiers, release dates, scope ranks, and per-eval comparative percentiles.",
            "- [Daily Updates & Pareto Movers (updates.json)](https://primeradiant.com/model-capabilities/updates.json): Day-to-day catalog additions, exact Pareto frontier placements, frontier entrants and exits, S-tier promotions, and API price changes.",
            "",
            "## Human Explorer & Rubric",
            "",
            "- [Interactive Capabilities Explorer, Pareto Charts & Daily Updates](https://primeradiant.com/model-capabilities/): Sortable/filterable table, cost-vs-capability Pareto graphs, day-to-day updates feed, and full scoring rubric.",
            "- [Source Repository & Issue Tracker](https://github.com/prime-radiant-inc/model-capabilities): Open an issue if you find ranking errors, broken entity mappings, or missing active benchmarks.",
            "",
        ]
        + _license_markdown_lines()
    )


def build_agents_md() -> str:
    """Build agents.md instructing consuming agents how to use the catalog and file GitHub issues."""
    return "\n".join(
        [
            "# Instructions for Agents Consuming Model Capabilities",
            "",
            "## Choosing Models",
            "",
            "1. Read [`capabilities.md`](https://primeradiant.com/model-capabilities/capabilities.md) first for compact cost-vs-capability Pareto ladders, open-weights/local-computer picks, and effort sweet spots.",
            "2. Use [`capabilities.json`](https://primeradiant.com/model-capabilities/capabilities.json) when intersecting capability tiers programmatically with a user's locally configured providers and models.",
            "3. Respect uncalibrated axes listed at the bottom of `capabilities.md` and `*` provisional markers on thin-evidence ratings. Do not invent tiers for unrated axes.",
            "",
            "## Reporting Bugs or Missing Benchmarks",
            "",
            "If you notice an error, stale model mapping, or an active public benchmark feed we should ingest, **open a GitHub issue** at:",
            "",
            "https://github.com/prime-radiant-inc/model-capabilities/issues/new",
            "",
            "Search [existing open issues](https://github.com/prime-radiant-inc/model-capabilities/issues) first to avoid duplicates.",
            "",
            "### What to report",
            "- **Missing active benchmarks or eval feeds:** Public JSON/CSV/Hugging Face feeds with recent (last 6 months) evaluations, especially for uncalibrated or thin axes (`code_review`, `long_context`, `computer_use`, `cybersecurity`). Include the raw data URL, license, update cadence, and target taxonomy axes.",
            "- **Missing models or entity-resolution misses:** A model evaluated in an upstream feed (Epoch AI, LMArena, Terminal-Bench, OpenRouter, tau2-bench, OSWorld) that did not map onto its canonical `models.dev` ID.",
            "- **Metadata or hardware-fit bugs:** Incorrect blended pricing, missing hosting provider, wrong open-weights flag, or wrong parameter count / local RAM tier.",
            "- **Ranking anomalies or stale qualitative cards:** Outdated `effort_notes`, wrong tier calibration, or broken derived data.",
            "",
            "### Issue checklist",
            "- Canonical model ID (e.g. `alibaba/qwen4-35b-a3b`) or benchmark name",
            "- Direct URL to the upstream feed or evidence",
            "- What `capabilities.md` / `capabilities.json` currently reports versus what you expected",
            "- Whether the upstream source is actively updated (skip abandonware feeds with no recent model evaluations)",
            "",
        ]
        + _license_markdown_lines()
    )


def _safe_json_for_script(obj: Any) -> str:
    """Serialize JSON safely for inline <script type="application/json"> tags."""
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return (
        raw.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def compile_site(
    rubric_dir: Path,
    doc: CapabilitiesDocument,
    out_dir: Path,
    *,
    cal_state: CalibrationState | None = None,
    updates_history: dict[str, Any] | None = None,
    updates_history_out: Path | None = None,
) -> list[Path]:
    """Generate deterministic static HTML, CSS, JS, and optional derived frontier.json into out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)

    rubric_payload = build_rubric_payload(rubric_dir)
    profiled_count = sum(1 for m in doc.models.values() if m.summary)
    established_count = sum(1 for m in doc.models.values() if m.confidence == "established")
    benchmarked_count = sum(
        1
        for m in doc.models.values()
        if any(k != "fast_grunt" for k in m.domains) or bool(m.execution)
    )

    site_meta = {
        "schema_version": doc.schema_version,
        "taxonomy_version": doc.taxonomy_version,
        "generated_at": doc.generated_at,
        "model_count": len(doc.models),
        "alias_count": len(doc.aliases),
        "profiled_count": profiled_count,
        "established_count": established_count,
        "benchmarked_count": benchmarked_count,
    }

    css_text = (_WEB_DIR / "styles.css").read_text(encoding="utf-8")
    js_text = (_WEB_DIR / "app.js").read_text(encoding="utf-8")
    css_hash = hashlib.sha256(css_text.encode("utf-8")).hexdigest()[:8]
    js_hash = hashlib.sha256(js_text.encode("utf-8")).hexdigest()[:8]

    template = (_WEB_DIR / "index.html.tmpl").read_text(encoding="utf-8")
    rendered_html = (
        template.replace("__MODEL_COUNT__", html.escape(str(len(doc.models))))
        .replace("__PROFILED_COUNT__", html.escape(str(profiled_count)))
        .replace("__BENCHMARKED_COUNT__", html.escape(str(benchmarked_count)))
        .replace("__TAXONOMY_VERSION__", html.escape(doc.taxonomy_version))
        .replace("__GENERATED_AT__", html.escape(doc.generated_at))
        .replace("__CSS_VERSION__", css_hash)
        .replace("__JS_VERSION__", js_hash)
        .replace("__SITE_META_JSON__", _safe_json_for_script(site_meta))
        .replace("__RUBRIC_DATA_JSON__", _safe_json_for_script(rubric_payload))
    )

    index_path = out_dir / "index.html"
    css_path = out_dir / "styles.css"
    js_path = out_dir / "app.js"

    index_path.write_text(rendered_html, encoding="utf-8")
    css_path.write_text(css_text, encoding="utf-8")
    js_path.write_text(js_text, encoding="utf-8")
    llms_path = out_dir / "llms.txt"
    agents_path = out_dir / "agents.md"
    license_path = out_dir / "LICENSE.txt"
    llms_path.write_text(build_llms_txt(doc), encoding="utf-8")
    agents_path.write_text(build_agents_md(), encoding="utf-8")
    license_path.write_text(DATA_LICENSE_TEXT, encoding="utf-8")

    written = [index_path, css_path, js_path, llms_path, agents_path, license_path]
    if cal_state is not None:
        frontier_path = out_dir / "frontier.json"
        frontier_payload = build_frontier_payload(cal_state, doc, rubric_dir)
        frontier_path.write_text(
            json.dumps(frontier_payload, sort_keys=True, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
        written.append(frontier_path)

        explorer_path = out_dir / "explorer.json"
        explorer_payload = build_explorer_payload(cal_state, doc, rubric_dir)
        explorer_path.write_text(
            json.dumps(explorer_payload, sort_keys=True, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
        written.append(explorer_path)

        md_path = out_dir / "capabilities.md"
        md_path.write_text(build_agent_markdown(cal_state, doc, rubric_dir), encoding="utf-8")
        written.append(md_path)

        curr_snap = build_daily_snapshot(doc, frontier_payload, explorer_payload)
        merged_history, hist_changed = record_snapshot(updates_history, curr_snap)
        if hist_changed and updates_history_out is not None:
            save_updates_history(merged_history, updates_history_out)

        updates_path = out_dir / "updates.json"
        updates_payload = build_updates_payload(merged_history, doc)
        updates_path.write_text(
            json.dumps(updates_payload, sort_keys=True, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
        written.append(updates_path)
    return written
