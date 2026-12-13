"""CLI entrypoint for modelcaps (`fetch | normalize | rank | compile | validate`)."""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from modelcaps.compiler import compile_capabilities
from modelcaps.history import (
    backfill_history_from_git,
    load_updates_history,
    resolve_updates_history_path,
    save_updates_history,
)
from modelcaps.site import compile_site
from modelcaps.entity import (
    EntityResolver,
    load_aliases,
    load_benchmark_map,
    load_effort_defaults,
    normalize_observations,
    resolve_graded_effort,
)
from modelcaps.fetchers import fetch_all
from modelcaps.fetchers.aider import parse_aider_html
from modelcaps.fetchers.chrome_ingest import load_chrome_captures
from modelcaps.fetchers.epoch_ai import parse_epoch_csv
from modelcaps.fetchers.lmarena import parse_lmarena_boards
from modelcaps.fetchers.models_dev import parse_models_dev
from modelcaps.fetchers.openrouter import parse_openrouter_models
from modelcaps.fetchers.osworld import parse_osworld_results
from modelcaps.fetchers.tau2 import parse_tau2_submissions
from modelcaps.fetchers.tbench import parse_tbench_html
from modelcaps.ranker.beta_irt import _effort_match_rank, fit_scope, slot_in_model
from modelcaps.ranker.operational import (
    base_cost_tier,
    calibrate_fast_grunt,
    classify_local_tier,
    estimate_params_b,
    select_canonical_price,
    speed_bucket,
)
from modelcaps.schema import (
    LAYER_A_DOMAINS,
    LAYER_B_EXECUTION,
    TAXONOMY_VERSION,
    CalibrationState,
    ObservationRecord,
    ScopeCalibration,
    load_calibration_state,
    resolve_calibration_state_path,
    save_calibration_state,
)
from modelcaps.validator import validate_repo

logger = logging.getLogger("modelcaps")

_ACTIVE_COHORT_DAYS = 180
_VALID_SUMMARY_SOURCES = frozenset(
    {
        "models-dev",
        "epoch-ai",
        "terminal-bench",
        "aider-polyglot",
        "intelligence-ai",
        "open-evals",
    }
)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_EPOCH_CSV_MAP: dict[str, tuple[str, str, str]] = {
    # stem -> (benchmark_name, default_dataset, default_version)
    "aider_polyglot_external": ("Aider Polyglot", "default", "default"),
    "ale_bench_external": ("ALE-Bench", "default", "default"),
    "apex_agents_external": ("APEX-Agents", "default", "default"),
    "arc_agi_external": ("ARC-AGI-1", "default", "default"),
    "arc_agi_2_external": ("ARC-AGI-2", "default", "default"),
    "blueprint_bench_2_external": ("Blueprint-Bench", "default", "2.0"),
    "critpt_external": ("CritPt", "default", "default"),
    "cursorbench_external": ("CursorBench", "default", "default"),
    "deepswe_external": ("DeepSWE", "default", "default"),
    "ebr_bench": ("EBR-Bench", "default", "default"),
    "exploitbench_external": ("ExploitBench", "default", "default"),
    "forecastbench_external": ("ForecastBench", "default", "default"),
    "frontiercode_external": ("FrontierCode", "default", "default"),
    "frontiermath": ("FrontierMath", "tiers_1_3", "2025-02-28"),
    "frontiermath_erdos": ("FrontierMath", "erdos", "v2"),
    "frontiermath_tiers_1_3_v2": ("FrontierMath", "tiers_1_3", "v2"),
    "frontiermath_tier_4": ("FrontierMath", "tier_4", "2025-07-01"),
    "frontiermath_tier_4_v2": ("FrontierMath", "tier_4", "v2"),
    "frontierswe_external": ("FrontierSWE", "default", "default"),
    "gdp_pdf_external": ("GDP.pdf", "default", "default"),
    "gdpval_external": ("GDPval", "default", "default"),
    "gpqa_diamond": ("GPQA Diamond", "default", "default"),
    "gso_external": ("GSO", "default", "default"),
    "hle_external": ("Humanity's Last Exam", "default", "default"),
    "mirrorcode": ("MirrorCode", "default", "default"),
    "os_world_external": ("OSWorld", "default", "default"),
    "osworld_2_external": ("OSWorld", "default", "2.0"),
    "posttrainbench_external": ("PostTrainBench", "default", "default"),
    "proofbench_external": ("ProofBench", "default", "default"),
    "rli_external": ("Remote Labor Index", "default", "default"),
    "scicode_external": ("SciCode", "default", "default"),
    "simplebench_external": ("SimpleBench", "default", "default"),
    "simpleqa_verified": ("SimpleQA-Verified", "default", "default"),
    "spireclimb": ("SpireClimb", "default", "default"),
    "surface_evolver_bench_external": ("Surface Evolver Bench", "default", "default"),
    "swe_bench_verified": ("SWE-bench Verified", "default", "default"),
    "terminalbench_external": ("Terminal-Bench", "default", "default"),
    "vending_bench_2_external": ("Vending-Bench", "default", "2"),
    "video_mme_external": ("Video-MME", "default", "default"),
    "webdev_arena_external": ("WebDev Arena", "default", "default"),
    "weirdml_external": ("WeirdML", "default", "default"),
    "weirdml_v3_external": ("WeirdML", "default", "v3"),
}


def _norm_name(text: str) -> str:
    return _NON_ALNUM_RE.sub(" ", text.lower()).strip()


def _match_epoch_benchmark(stem: str, benchmark_map: dict[str, Any]) -> tuple[str, str, str]:
    if stem in _EPOCH_CSV_MAP:
        return _EPOCH_CSV_MAP[stem]
    norm_stem = _norm_name(stem)
    norm_no_ext = _norm_name(stem.removesuffix("_external"))
    for key in benchmark_map:
        nk = _norm_name(key)
        if nk == norm_stem or nk == norm_no_ext:
            return key, "default", "default"
    return stem.removesuffix("_external").replace("_", " ").strip(), "default", "default"


def _parse_date(val: Any) -> datetime | None:
    if not isinstance(val, str) or not val.strip():
        return None
    s = val.strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m"):
        try:
            return datetime.strptime(s[:19], fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def _to_rfc3339(val: Any, fallback: str) -> str:
    dt = _parse_date(val)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ") if dt is not None else fallback


def _map_source_tag(obs: ObservationRecord) -> str | None:
    if obs.source in _VALID_SUMMARY_SOURCES:
        return obs.source
    if obs.source == "openrouter":
        if "Artificial Analysis" in obs.benchmark:
            return "intelligence-ai"
        return "open-evals"
    return None


def _build_domain_index(benchmark_map: dict[str, Any]) -> dict[str, list[str]]:
    index: dict[str, list[str]] = {}
    for key, cfg in benchmark_map.items():
        if not isinstance(cfg, dict):
            continue
        canon = str(cfg.get("canonical_name") or key).strip()
        domains = [str(d) for d in (cfg.get("domains") or [])]
        if domains:
            index.setdefault(canon, [])
            for d in domains:
                if d not in index[canon]:
                    index[canon].append(d)
    return index


def _read_models_dev_etag(root: Path) -> str | None:
    md_meta_path = root / "sources" / "models_dev" / "models.json.meta.json"
    if not md_meta_path.exists():
        return None
    try:
        meta = json.loads(md_meta_path.read_text(encoding="utf-8"))
        if isinstance(meta.get("etag"), str) and meta["etag"].strip():
            return meta["etag"].strip()
    except (OSError, json.JSONDecodeError):
        pass
    return None


def cmd_fetch(root: Path) -> int:
    sources_dir = root / "sources"
    paths = fetch_all(sources_dir)
    for name, path in sorted(paths.items()):
        print(f"fetched {name}: {path.relative_to(root)}")
    return 0


def cmd_normalize(root: Path) -> int:
    sources_dir = root / "sources"
    md_models_path = sources_dir / "models_dev" / "models.json"
    md_api_path = sources_dir / "models_dev" / "api.json"
    if not md_models_path.exists() or not md_api_path.exists():
        print("error: missing sources/models_dev/{models,api}.json; run `modelcaps fetch` first", file=sys.stderr)
        return 1

    models_json = json.loads(md_models_path.read_text(encoding="utf-8"))
    api_json = json.loads(md_api_path.read_text(encoding="utf-8"))
    catalog, raw_obs = parse_models_dev(models_json, api_json)

    aliases = load_aliases(root / "rubric" / "aliases.yaml")
    benchmark_map = load_benchmark_map(root / "rubric" / "benchmark_map.yaml")
    resolver = EntityResolver(catalog, aliases)

    epoch_csv_dir = sources_dir / "epoch_ai" / "csvs"
    if epoch_csv_dir.exists():
        for csv_path in sorted(epoch_csv_dir.glob("*.csv")):
            if csv_path.stem in ("benchmark_metadata", "model_metadata"):
                continue
            bench_name, def_dataset, def_version = _match_epoch_benchmark(
                csv_path.stem, benchmark_map
            )
            parsed = parse_epoch_csv(
                csv_path.read_text(encoding="utf-8", errors="ignore"), bench_name
            )
            for obs in parsed:
                updates: dict[str, Any] = {}
                if obs.raw_model_id.endswith("_unknown"):
                    updates["raw_model_id"] = obs.raw_model_id.removesuffix("_unknown")
                if obs.dataset == "default" and def_dataset != "default":
                    updates["dataset"] = def_dataset
                if obs.version == "default" and def_version != "default":
                    updates["version"] = def_version
                if csv_path.stem == "gdpval_external" and obs.score is not None and obs.score <= 0.01:
                    updates["score"] = obs.score * 100.0
                raw_obs.append(obs.model_copy(update=updates) if updates else obs)

    or_path = sources_dir / "openrouter" / "models.json"
    or_default_efforts: dict[str, str] = {}
    if or_path.exists():
        or_meta, or_obs = parse_openrouter_models(json.loads(or_path.read_text(encoding="utf-8")))
        raw_obs.extend(or_obs)
        for raw_id, meta in or_meta.items():
            eff = meta.get("default_effort")
            if isinstance(eff, str) and eff.strip():
                cid = resolver.resolve(raw_id)
                if cid is not None and cid not in or_default_efforts:
                    or_default_efforts[cid] = eff.strip().lower()

    aider_path = sources_dir / "aider" / "leaderboard.html"
    if aider_path.exists():
        raw_obs.extend(parse_aider_html(aider_path.read_text(encoding="utf-8", errors="ignore")))

    tbench_path = sources_dir / "tbench" / "leaderboard.html"
    if tbench_path.exists():
        # Unify vendor-native CLI harnesses on tbench.ai (Codex, Claude Code, Antigravity CLI, etc.)
        # under one cross-vendor leaderboard item per version, keeping each model's best verified rate.
        best_tbench: dict[tuple[str, str, str], ObservationRecord] = {}
        for tb_obs in parse_tbench_html(tbench_path.read_text(encoding="utf-8", errors="ignore")):
            cid = resolver.resolve(tb_obs.raw_model_id)
            if cid is None:
                continue
            key = (cid, tb_obs.version, tb_obs.effort)
            unified = tb_obs.model_copy(
                update={
                    "canonical_model_id": cid,
                    "harness": "tbench-leaderboard",
                    "metadata": {**tb_obs.metadata, "agent": tb_obs.harness},
                }
            )
            prev = best_tbench.get(key)
            if prev is None or (unified.score or -1.0) > (prev.score or -1.0):
                best_tbench[key] = unified
        raw_obs.extend(best_tbench.values())

    lmarena_path = sources_dir / "lmarena" / "boards.json"
    if lmarena_path.exists():
        raw_obs.extend(parse_lmarena_boards(json.loads(lmarena_path.read_text(encoding="utf-8"))))

    tau2_path = sources_dir / "tau2" / "submissions.json"
    if tau2_path.exists():
        raw_obs.extend(parse_tau2_submissions(json.loads(tau2_path.read_text(encoding="utf-8"))))

    osworld_path = sources_dir / "osworld" / "official_results.json"
    if osworld_path.exists():
        raw_obs.extend(parse_osworld_results(json.loads(osworld_path.read_text(encoding="utf-8"))))

    chrome_speed: dict[str, float] = {}
    for rec in load_chrome_captures(sources_dir / "chrome"):
        if rec.tokens_per_sec is not None and rec.tokens_per_sec > 0:
            chrome_speed[rec.canonical_model_id] = float(rec.tokens_per_sec)
        for item in rec.effort_observations:
            if not isinstance(item, dict) or not item.get("benchmark"):
                continue
            raw_obs.append(
                ObservationRecord(
                    raw_model_id=rec.canonical_model_id,
                    canonical_model_id=rec.canonical_model_id,
                    benchmark=str(item["benchmark"]),
                    version=str(item.get("version") or "default"),
                    dataset=str(item.get("dataset") or "default"),
                    metric=str(item.get("metric") or "accuracy"),
                    variant_condition=str(item.get("variant_condition") or "default"),
                    harness=str(item.get("harness") or "none"),
                    effort=str(item.get("effort") or "default"),
                    score=item.get("score"),
                    elo=item.get("elo"),
                    win_rate=item.get("win_rate"),
                    source=str(item.get("source") or "intelligence-ai"),
                    source_url=rec.source_url,
                    metadata=dict(item.get("metadata") or {}),
                )
            )

    normalized = normalize_observations(raw_obs, resolver, benchmark_map)
    norm_path = sources_dir / "normalized_observations.json"
    norm_path.write_text(
        json.dumps([obs.model_dump(mode="json") for obs in normalized], indent=2) + "\n",
        encoding="utf-8",
    )

    catalog_meta = {
        "catalog": catalog,
        "or_default_efforts": or_default_efforts,
        "chrome_tokens_per_sec": chrome_speed,
    }
    meta_path = sources_dir / "catalog_meta.json"
    meta_path.write_text(json.dumps(catalog_meta, indent=2) + "\n", encoding="utf-8")

    unique_models = len({o.canonical_model_id for o in normalized if o.canonical_model_id})
    print(
        f"normalized {len(normalized)} observations from {len(raw_obs)} raw rows "
        f"across {unique_models} canonical models -> {norm_path.relative_to(root)}"
    )
    return 0


def _format_eval_label(obs: ObservationRecord) -> str:
    label = obs.benchmark
    if obs.version not in ("", "default") and obs.version.lower() not in label.lower():
        label = f"{label} {obs.version}"
    if obs.dataset not in ("", "default") and obs.dataset.lower() not in label.lower():
        label = f"{label} ({obs.dataset})"
    if obs.variant_condition not in ("", "default", "models", "agents") and obs.variant_condition.lower() not in label.lower():
        label = f"{label} [{obs.variant_condition}]"
    return label


def _compute_eval_standings(
    observations: list[ObservationRecord],
    active_models: set[str],
    graded_efforts: dict[str, str],
    domain_index: dict[str, list[str]],
) -> dict[str, list[dict[str, Any]]]:
    """Compute derived per-eval rank and active-cohort percentile standings (no raw scores)."""
    indep = [
        o
        for o in observations
        if o.canonical_model_id
        and o.source != "models-dev"
        and not o.is_vendor_self_report
        and o.benchmark in domain_index
        and (o.score is not None or o.elo is not None or o.win_rate is not None)
    ]

    by_item_model: dict[str, dict[str, list[ObservationRecord]]] = {}
    for obs in indep:
        ik = obs.item_key or f"{obs.benchmark}|{obs.version}|{obs.dataset}|{obs.metric}|{obs.variant_condition}|{obs.harness}"
        by_item_model.setdefault(ik, {}).setdefault(obs.canonical_model_id or "", []).append(obs)

    standings_by_model: dict[str, list[dict[str, Any]]] = {}
    for _ik, per_model in sorted(by_item_model.items()):
        picked: list[tuple[str, float, ObservationRecord]] = []
        for cid, rows in per_model.items():
            ge = graded_efforts.get(cid, "default")
            best = min(
                rows,
                key=lambda o: _effort_match_rank((o.effort or "default").strip().lower() or "default", ge),
            )
            val = float(best.score if best.score is not None else best.elo if best.elo is not None else best.win_rate)
            picked.append((cid, val, best))

        active_vals = [val for cid, val, _ in picked if cid in active_models]
        if len(picked) < 2 or len(active_vals) < 2:
            continue

        # Sort descending by value (ties share rank).
        picked.sort(key=lambda x: (-x[1], x[0]))
        total_n = len(picked)
        active_n = len(active_vals)
        ranks: dict[str, int] = {}
        prev_val: float | None = None
        curr_rank = 0
        for idx, (cid, val, _) in enumerate(picked, start=1):
            if prev_val is None or abs(val - prev_val) > 1e-12:
                curr_rank = idx
                prev_val = val
            ranks[cid] = curr_rank

        for cid, val, best in picked:
            beaten_active = sum(1 for av in active_vals if val >= av - 1e-12)
            pct = round(100.0 * beaten_active / active_n)
            standings_by_model.setdefault(cid, []).append(
                {
                    "name": _format_eval_label(best),
                    "domains": list(domain_index.get(best.benchmark, [])),
                    "effort": (best.effort or "default").strip().lower() or "default",
                    "rank": ranks[cid],
                    "total": total_n,
                    "active_n": active_n,
                    "pct": int(pct),
                }
            )

    for cid, rows in standings_by_model.items():
        rows.sort(key=lambda r: (-r["active_n"], r["name"].lower()))
    return standings_by_model


def cmd_rank(root: Path, recalibrate: bool) -> int:
    sources_dir = root / "sources"
    norm_path = sources_dir / "normalized_observations.json"
    meta_path = sources_dir / "catalog_meta.json"
    if not norm_path.exists() or not meta_path.exists():
        print("error: missing normalized observations; run `modelcaps normalize` first", file=sys.stderr)
        return 1

    observations = [
        ObservationRecord.model_validate(row)
        for row in json.loads(norm_path.read_text(encoding="utf-8"))
    ]
    cat_meta = json.loads(meta_path.read_text(encoding="utf-8"))
    catalog: dict[str, dict[str, Any]] = cat_meta.get("catalog") or {}
    or_defaults: dict[str, str] = cat_meta.get("or_default_efforts") or {}
    chrome_tps: dict[str, float] = cat_meta.get("chrome_tokens_per_sec") or {}

    aliases = load_aliases(root / "rubric" / "aliases.yaml")
    benchmark_map = load_benchmark_map(root / "rubric" / "benchmark_map.yaml")
    effort_defaults = load_effort_defaults(root / "rubric" / "effort_defaults.yaml")
    domain_index = _build_domain_index(benchmark_map)

    now = datetime.now(timezone.utc)
    now_str = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    cutoff_dt = now - timedelta(days=_ACTIVE_COHORT_DAYS)

    obs_by_model: dict[str, list[ObservationRecord]] = {}
    sources_by_model: dict[str, list[str]] = {}
    obs_by_scope: dict[str, list[ObservationRecord]] = {"global": []}
    for obs in observations:
        cid = obs.canonical_model_id
        if not cid:
            continue
        cid = aliases.get(cid, cid)
        obs_by_model.setdefault(cid, []).append(obs)
        tag = _map_source_tag(obs)
        if tag is not None:
            lst = sources_by_model.setdefault(cid, [])
            if tag not in lst:
                lst.append(tag)
        domains = domain_index.get(obs.benchmark, [])
        if domains:
            obs_by_scope["global"].append(obs)
            for dom in domains:
                if dom != "global":
                    obs_by_scope.setdefault(dom, []).append(obs)

    all_cids = sorted((set(catalog.keys()) | set(obs_by_model.keys())) - set(aliases.keys()))
    active_models: set[str] = set()
    for cid in all_cids:
        meta = catalog.get(cid) or {}
        dt = _parse_date(meta.get("release_date")) or _parse_date(meta.get("last_updated"))
        if dt is not None and dt >= cutoff_dt:
            active_models.add(cid)
    if not active_models:
        active_models = set(obs_by_model.keys())

    graded_efforts: dict[str, str] = {}
    operational: dict[str, dict[str, Any]] = {}
    for cid in all_cids:
        meta = catalog.get(cid) or {}
        m_obs = obs_by_model.get(cid, [])
        graded_efforts[cid] = resolve_graded_effort(
            cid, m_obs, or_defaults.get(cid), effort_defaults
        )

    eval_standings = _compute_eval_standings(
        observations=observations,
        active_models=active_models,
        graded_efforts=graded_efforts,
        domain_index=domain_index,
    )

    for cid in all_cids:
        meta = catalog.get(cid) or {}
        providers = list(meta.get("providers") or [])
        open_weights = bool(meta.get("open_weights", False))
        if open_weights:
            for p in providers:
                if isinstance(p, dict):
                    p.setdefault("open_weights", True)
        provider_ids: list[str] = []
        provider_names: dict[str, str] = {}
        for p in providers:
            if not isinstance(p, dict):
                continue
            pid = str(p.get("provider_id") or "").strip()
            if not pid:
                continue
            if pid not in provider_names:
                provider_ids.append(pid)
                provider_names[pid] = str(p.get("provider_name") or pid).strip()
        provider_ids.sort()

        blended_price = select_canonical_price(cid, providers)
        tps = chrome_tps.get(cid)
        rel_dt = _parse_date(meta.get("release_date")) or _parse_date(meta.get("last_updated"))
        release_date = rel_dt.strftime("%Y-%m-%d") if rel_dt is not None else now.strftime("%Y-%m-%d")
        params_b = (
            estimate_params_b(cid, str(meta.get("name") or ""), str(meta.get("description") or ""))
            if open_weights
            else None
        )
        local_tier = classify_local_tier(open_weights, params_b)

        operational[cid] = {
            "name": str(meta.get("name") or cid),
            "updated_at": _to_rfc3339(meta.get("last_updated") or meta.get("release_date"), now_str),
            "release_date": release_date,
            "graded_effort": graded_efforts[cid],
            "blended_price": blended_price,
            "cost_tier": base_cost_tier(blended_price),
            "tok_per_sec": tps,
            "speed": speed_bucket(tps),
            "open_weights": open_weights,
            "params_b": params_b,
            "local_tier": local_tier,
            "license": meta.get("license"),
            "weights_url": meta.get("weights_url"),
            "providers": provider_ids,
            "provider_names": provider_names,
            "eval_standings": eval_standings.get(cid, []),
            "sources_summary": sources_by_model.get(cid, ["models-dev"]),
            "active": cid in active_models,
        }

    cal_in_path = resolve_calibration_state_path(root)
    cal_out_path = root / "data" / "calibration_state.json.gz"
    cal_out_path.parent.mkdir(parents=True, exist_ok=True)
    md_etag = _read_models_dev_etag(root)
    irt_scopes = ["global", *(k for k in LAYER_A_DOMAINS if k != "fast_grunt"), *LAYER_B_EXECUTION]

    if recalibrate or cal_in_path is None:
        scopes_out: dict[str, ScopeCalibration] = {}
        for scope in irt_scopes:
            s_obs = obs_by_scope.get(scope, [])
            scopes_out[scope] = fit_scope(
                scope=scope,
                observations=s_obs,
                graded_efforts=graded_efforts,
                active_models=active_models,
                anchors=None,
                benchmark_map=benchmark_map,
            )

        fg_inputs: list[dict[str, Any]] = []
        for cid in sorted(active_models):
            op = dict(operational.get(cid) or {})
            eff = graded_efforts.get(cid, "default")
            irt_scores: dict[str, float] = {}
            for sname in ("software_eng", "tool_use", "global"):
                sc = scopes_out.get(sname)
                if sc and sc.status == "calibrated":
                    est = sc.estimates.get(f"{cid}|{eff}")
                    if isinstance(est, dict) and isinstance(est.get("c_hat"), (int, float)):
                        irt_scores[sname] = float(est["c_hat"])
            op["irt_scores"] = irt_scores
            fg_inputs.append(op)

        fg_cal = calibrate_fast_grunt(fg_inputs)
        cal_state = CalibrationState(
            schema_version=1,
            calibrated_at=now_str,
            taxonomy_version=TAXONOMY_VERSION,
            models_dev_etag=md_etag,
            scopes=scopes_out,
            fast_grunt=fg_cal,
            operational=operational,
        )
    else:
        cal_state = load_calibration_state(cal_in_path)
        for scope in irt_scopes:
            sc = cal_state.scopes.get(scope)
            if sc is None or sc.status != "calibrated":
                continue
            member_set = set(sc.fitted_membership)
            s_obs = obs_by_scope.get(scope, [])
            for cid in sorted(obs_by_model.keys()):
                if cid in member_set:
                    continue
                eff = graded_efforts.get(cid, "default")
                res = slot_in_model(sc, cid, eff, s_obs, graded_effort=eff)
                if res is not None:
                    c_hat, se, n_unsat = res
                    sc.estimates[f"{cid}|{eff}"] = {
                        "canonical_model_id": cid,
                        "effort": eff,
                        "c_hat": c_hat,
                        "se": se,
                        "n_unsaturated": n_unsat,
                    }
                    sc.graded_efforts[cid] = eff
        for cid, op in operational.items():
            if cid not in cal_state.operational:
                cal_state.operational[cid] = op
            else:
                # Preserve frozen graded_effort for fitted historical models
                frozen_eff = cal_state.operational[cid].get("graded_effort")
                cal_state.operational[cid].update(
                    {k: v for k, v in op.items() if k != "graded_effort"}
                )
                if frozen_eff:
                    cal_state.operational[cid]["graded_effort"] = frozen_eff
        cal_state.calibrated_at = now_str
        if md_etag is not None:
            cal_state.models_dev_etag = md_etag

    save_calibration_state(cal_state, cal_out_path)
    calibrated_scopes = sum(1 for sc in cal_state.scopes.values() if sc.status == "calibrated")
    print(
        f"ranked {len(cal_state.operational)} models across {calibrated_scopes}/{len(irt_scopes)} "
        f"calibrated IRT scopes -> {cal_out_path.relative_to(root)}"
    )
    return 0


def cmd_compile(root: Path) -> int:
    cal_path = resolve_calibration_state_path(root)
    if cal_path is None:
        print("error: missing data/calibration_state.json.gz; run `modelcaps rank --recalibrate` first", file=sys.stderr)
        return 1
    cal_state = load_calibration_state(cal_path)
    aliases = load_aliases(root / "rubric" / "aliases.yaml")

    md_etag = _read_models_dev_etag(root)
    if md_etag is None:
        md_etag = cal_state.models_dev_etag

    out_path = root / "dist" / "capabilities.json"
    doc = compile_capabilities(
        cal_state=cal_state,
        cards_dir=root / "cards",
        overrides_dir=root / "overrides",
        aliases=aliases,
        out_path=out_path,
        models_dev_etag=md_etag,
    )
    hist_in_path = resolve_updates_history_path(root)
    updates_history = load_updates_history(hist_in_path) if hist_in_path is not None else None
    hist_out_path = root / "data" / "updates_history.json.gz"

    site_paths = compile_site(
        root / "rubric",
        doc,
        root / "dist",
        cal_state=cal_state,
        updates_history=updates_history,
        updates_history_out=hist_out_path,
    )
    size_bytes = out_path.stat().st_size
    print(
        f"compiled {len(doc.models)} models and {len(doc.aliases)} aliases "
        f"({size_bytes} bytes) -> {out_path.relative_to(root)} "
        f"(+{len(site_paths)} web assets)"
    )
    return 0


def cmd_backfill_history(root: Path, commits: list[str]) -> int:
    history = backfill_history_from_git(root, commits)
    out_path = root / "data" / "updates_history.json.gz"
    save_updates_history(history, out_path)
    print(
        f"backfilled {len(history.get('days') or [])} daily updates "
        f"(tracking since {history.get('tracking_since')}) -> {out_path.relative_to(root)}"
    )
    return 0


def cmd_validate(root: Path, baseline: str | None, accept_drift: bool) -> int:
    baseline_path = Path(baseline) if baseline else None
    errors = validate_repo(root, baseline_path=baseline_path, accept_drift=accept_drift)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    print("validate: OK (0 errors)")
    return 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    parser = argparse.ArgumentParser(prog="modelcaps", description="Model Capabilities pipeline CLI")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Repository root directory")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("fetch", help="Download upstream benchmark and catalog feeds into sources/")
    sub.add_parser("normalize", help="Resolve canonical models/items and write normalized observations")

    rank_p = sub.add_parser("rank", help="Run Phase 2 Beta-IRT / fast_grunt ranking")
    rank_p.add_argument("--recalibrate", action="store_true", help="Run full joint recalibration")

    sub.add_parser("compile", help="Compile dist/capabilities.json offline")

    bf_p = sub.add_parser("backfill-history", help="Rebuild data/updates_history.json.gz from git commits")
    bf_p.add_argument("commits", nargs="+", help="Chronological commit SHAs containing dist/ artifacts")

    val_p = sub.add_parser("validate", help="Validate dist/capabilities.json, cards, overrides, and drift")
    val_p.add_argument("--baseline", type=str, default=None, help="Path to baseline capabilities.json")
    val_p.add_argument("--accept-drift", action="store_true", help="Allow >10%% established drift")

    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.command == "fetch":
        return cmd_fetch(root)
    if args.command == "normalize":
        return cmd_normalize(root)
    if args.command == "rank":
        return cmd_rank(root, recalibrate=bool(args.recalibrate))
    if args.command == "compile":
        return cmd_compile(root)
    if args.command == "backfill-history":
        return cmd_backfill_history(root, commits=list(args.commits))
    if args.command == "validate":
        return cmd_validate(root, baseline=args.baseline, accept_drift=bool(args.accept_drift))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
