"""Deterministic day-to-day updates ledger, Pareto placement analysis, and dist/updates.json builder."""

from __future__ import annotations

import copy
import gzip
import json
import math
import subprocess
from pathlib import Path
from typing import Any

from modelcaps.licensing import data_license_payload
from modelcaps.schema import (
    AXIS_LABELS,
    LAYER_A_DOMAINS,
    LAYER_B_EXECUTION,
    CapabilitiesDocument,
)

_TIER_ORDER: dict[str, int] = {"C": 0, "B": 1, "A": 2, "S": 3}
_CATEGORY_ORDER: dict[str, int] = {
    "global": 0,
    **{k: idx for idx, k in enumerate(LAYER_A_DOMAINS, start=1)},
    **{k: idx for idx, k in enumerate(LAYER_B_EXECUTION, start=len(LAYER_A_DOMAINS) + 1)},
}
_PRICE_CHANGE_MIN_REL = 0.05
_MAX_LEDGER_DAYS = 365
_PUBLIC_MAX_DAYS = 180


def _axis_label(key: str) -> tuple[str, str]:
    if key in AXIS_LABELS:
        return AXIS_LABELS[key]
    pretty = key.replace("_", " ").capitalize()
    return pretty, pretty


def _cat_sort_key(key: str) -> tuple[int, str]:
    return (_CATEGORY_ORDER.get(key, 999), key)


def _mini_point(pt: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": pt["id"],
        "name": pt["name"],
        "price": pt["price"],
        "c": pt["c"],
        "tier": pt["tier"],
    }


def _has_benchmarked_rating(model_meta: dict[str, Any]) -> bool:
    domains = model_meta.get("domains") or {}
    execution = model_meta.get("execution") or {}
    return any(k != "fast_grunt" for k in domains) or bool(execution)


def empty_history() -> dict[str, Any]:
    """Return an initialized empty day-to-day updates ledger."""
    return {
        "schema_version": 1,
        "tracking_since": None,
        "prev_snapshot": None,
        "latest_snapshot": None,
        "days": [],
    }


def resolve_updates_history_path(repo_root: Path) -> Path | None:
    """Return checked-in updates_history.json.gz if present, else .json fallback."""
    gz_path = repo_root / "data" / "updates_history.json.gz"
    if gz_path.exists():
        return gz_path
    json_path = repo_root / "data" / "updates_history.json"
    if json_path.exists():
        return json_path
    return None


def load_updates_history(path: Path) -> dict[str, Any]:
    """Load updates ledger from deterministic .json.gz or plain .json."""
    raw_bytes = path.read_bytes()
    if path.suffix.lower() == ".gz" or raw_bytes[:2] == b"\x1f\x8b":
        text = gzip.decompress(raw_bytes).decode("utf-8")
    else:
        text = raw_bytes.decode("utf-8")
    data = json.loads(text)
    if not isinstance(data, dict) or data.get("schema_version") != 1:
        raise ValueError(f"invalid updates history schema in {path}")
    return data


def save_updates_history(history: dict[str, Any], path: Path) -> None:
    """Write updates ledger as deterministic sorted JSON (gzipped with mtime=0 for .gz)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(history, separators=(",", ":"), sort_keys=True) + "\n").encode("utf-8")
    if path.suffix.lower() == ".gz":
        with path.open("wb") as raw_f:
            with gzip.GzipFile(filename="", fileobj=raw_f, mode="wb", compresslevel=9, mtime=0) as gz_f:
                gz_f.write(payload)
    else:
        path.write_bytes(payload)


def build_daily_snapshot(
    doc: CapabilitiesDocument | dict[str, Any],
    frontier_payload: dict[str, Any],
    explorer_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract a compact, derived-only daily snapshot from compiled capabilities + frontier + explorer data."""
    if isinstance(doc, CapabilitiesDocument):
        doc_dict = doc.model_dump(mode="json")
    else:
        doc_dict = doc

    generated_at = str(doc_dict.get("generated_at") or "")
    day = generated_at[:10]
    raw_models: dict[str, Any] = doc_dict.get("models") or {}
    exp_models: dict[str, Any] = (explorer_payload or {}).get("models") or {}

    # Collect positive paid API prices and category snapshots from frontier.json
    price_by_model: dict[str, float] = {}
    categories_out: dict[str, dict[str, Any]] = {}
    for cat in frontier_payload.get("categories") or []:
        ckey = str(cat["key"])
        label, short_label = _axis_label(ckey)
        pts_map: dict[str, dict[str, Any]] = {}
        for pt in cat.get("points") or []:
            cid = str(pt["id"])
            price = pt.get("price")
            c_val = pt.get("c")
            if not isinstance(price, (int, float)) or not math.isfinite(price) or price <= 0:
                continue
            if not isinstance(c_val, (int, float)) or not math.isfinite(c_val):
                continue
            price_f = round(float(price), 4)
            price_by_model.setdefault(cid, price_f)
            if ckey == "global":
                price_by_model[cid] = price_f
            pts_map[cid] = {
                "id": cid,
                "name": str(pt.get("name") or cid),
                "price": price_f,
                "c": round(float(c_val), 2),
                "se": round(float(pt.get("se") or 0.0), 2),
                "tier": str(pt.get("tier") or ""),
                "provisional": bool(pt.get("provisional", False)),
            }
        pareto_ids = [str(pid) for pid in (cat.get("pareto_ids") or []) if str(pid) in pts_map]
        categories_out[ckey] = {
            "key": ckey,
            "label": str(cat.get("label") or label),
            "short_label": str(cat.get("short_label") or short_label),
            "cutoffs": {
                str(k): round(float(v), 2)
                for k, v in sorted((cat.get("cutoffs") or {}).items())
                if isinstance(v, (int, float))
            },
            "pareto_ids": pareto_ids,
            "points": pts_map,
        }

    models_out: dict[str, dict[str, Any]] = {}
    benchmarked_count = 0
    for cid in sorted(raw_models.keys()):
        entry = raw_models[cid]
        extra = exp_models.get(cid) or {}
        vendor = cid.split("/", 1)[0] if "/" in cid else "unknown"
        traits = entry.get("traits") or {}
        domains = dict(sorted((entry.get("domains") or {}).items()))
        execution = dict(sorted((entry.get("execution") or {}).items()))
        if any(k != "fast_grunt" for k in domains) or bool(execution):
            benchmarked_count += 1
        models_out[cid] = {
            "name": str(entry.get("name") or cid),
            "vendor": vendor,
            "price": price_by_model.get(cid),
            "cost_tier": traits.get("cost_tier"),
            "effort": str(entry.get("graded_effort") or "default"),
            "open_weights": bool(extra.get("open_weights", False)),
            "params_b": extra.get("params_b"),
            "local_tier": extra.get("local_tier"),
            "release_date": str(extra.get("release_date") or str(entry.get("updated_at") or "")[:10])[:10],
            "domains": domains,
            "execution": execution,
        }

    return {
        "date": day,
        "generated_at": generated_at,
        "model_count": len(models_out),
        "benchmarked_count": benchmarked_count,
        "models": models_out,
        "categories": categories_out,
    }


def describe_pareto_position(
    cid: str,
    cat_snap: dict[str, Any] | None,
    *,
    has_rating: bool,
    has_price: bool,
) -> dict[str, Any]:
    """Compute a model's exact position on or below a category's cost-vs-capability Pareto frontier."""
    points: dict[str, dict[str, Any]] = (cat_snap or {}).get("points") or {}
    pareto_ids: list[str] = list((cat_snap or {}).get("pareto_ids") or [])
    pt = points.get(cid)

    if pt is None:
        if has_rating and not has_price:
            return {"status": "unpriced"}
        return {"status": "unbenchmarked"}

    ranked_ids = [
        p["id"]
        for p in sorted(points.values(), key=lambda x: (-x["c"], x["price"], x["id"]))
    ]
    cap_rank = ranked_ids.index(cid) + 1
    total_plotted = len(ranked_ids)
    pareto_pts = [points[pid] for pid in pareto_ids if pid in points]

    if cid in pareto_ids:
        idx = pareto_ids.index(cid)
        frontier_rank = idx + 1
        frontier_total = len(pareto_ids)
        if frontier_rank == frontier_total:
            band = "peak"
        elif pt["price"] <= 0.50:
            band = "budget"
        elif pt["price"] <= 4.0:
            band = "value"
        else:
            band = "high"

        cheaper = _mini_point(points[pareto_ids[idx - 1]]) if idx > 0 else None
        stronger = _mini_point(points[pareto_ids[idx + 1]]) if idx + 1 < frontier_total else None
        return {
            "status": "on_frontier",
            "frontier_rank": frontier_rank,
            "frontier_total": frontier_total,
            "band": band,
            "price": pt["price"],
            "c": pt["c"],
            "tier": pt["tier"],
            "provisional": bool(pt.get("provisional", False)),
            "rank": cap_rank,
            "total_plotted": total_plotted,
            "cheaper_neighbor": cheaper,
            "stronger_neighbor": stronger,
        }

    # Below frontier: find highest-capability Pareto point at <= this model's price
    cheaper_or_equal = [p for p in pareto_pts if p["price"] <= pt["price"] + 1e-9]
    if cheaper_or_equal:
        dom_pt = max(cheaper_or_equal, key=lambda p: (p["c"], -p["price"]))
    elif pareto_pts:
        dom_pt = pareto_pts[0]
    else:
        dom_pt = None

    next_step = next((p for p in pareto_pts if p["c"] > pt["c"] and p["price"] > pt["price"]), None)
    if next_step is None:
        next_step = next((p for p in pareto_pts if p["c"] > pt["c"]), None)

    gap = round(pt["c"] - dom_pt["c"], 2) if dom_pt is not None else None
    return {
        "status": "below_frontier",
        "price": pt["price"],
        "c": pt["c"],
        "tier": pt["tier"],
        "provisional": bool(pt.get("provisional", False)),
        "rank": cap_rank,
        "total_plotted": total_plotted,
        "gap_to_frontier": gap,
        "dominated_by": _mini_point(dom_pt) if dom_pt is not None else None,
        "next_frontier_step": _mini_point(next_step) if next_step is not None else None,
    }


def _build_chart_snapshot(
    cat_snap: dict[str, Any],
    *,
    added_ids: set[str],
    entered_ids: set[str],
) -> dict[str, Any]:
    points = cat_snap.get("points") or {}
    pareto_ids = cat_snap.get("pareto_ids") or []
    pareto_set = set(pareto_ids)

    frontier_curve = [
        {
            "id": pid,
            "name": points[pid]["name"],
            "price": points[pid]["price"],
            "c": points[pid]["c"],
            "tier": points[pid]["tier"],
            "is_entered": pid in entered_ids,
            "is_new_model": pid in added_ids,
        }
        for pid in pareto_ids
        if pid in points
    ]
    added_below = [
        {
            "id": cid,
            "name": points[cid]["name"],
            "price": points[cid]["price"],
            "c": points[cid]["c"],
            "tier": points[cid]["tier"],
            "is_new_model": True,
        }
        for cid in sorted(added_ids)
        if cid in points and cid not in pareto_set
    ]
    return {
        "key": cat_snap["key"],
        "label": cat_snap["label"],
        "short_label": cat_snap["short_label"],
        "cutoffs": dict(cat_snap.get("cutoffs") or {}),
        "frontier_curve": frontier_curve,
        "added_below": added_below,
    }


def compute_daily_diff(prev_snap: dict[str, Any], curr_snap: dict[str, Any]) -> dict[str, Any]:
    """Compute a structured day-to-day update record between two daily snapshots."""
    prev_models: dict[str, dict[str, Any]] = prev_snap.get("models") or {}
    curr_models: dict[str, dict[str, Any]] = curr_snap.get("models") or {}
    prev_cats: dict[str, dict[str, Any]] = prev_snap.get("categories") or {}
    curr_cats: dict[str, dict[str, Any]] = curr_snap.get("categories") or {}

    prev_ids = set(prev_models.keys())
    curr_ids = set(curr_models.keys())
    added_ids = sorted(curr_ids - prev_ids)
    removed_ids = sorted(prev_ids - curr_ids)
    shared_ids = sorted(prev_ids & curr_ids)
    added_set = set(added_ids)

    ordered_cat_keys = sorted(curr_cats.keys(), key=_cat_sort_key)
    global_cat = curr_cats.get("global")

    # 1. Pareto frontier entrants and exits per category
    pareto_changes: list[dict[str, Any]] = []
    pareto_entered_by_model: dict[str, list[str]] = {}
    total_pareto_entrants = 0
    total_pareto_exits = 0

    for ckey in ordered_cat_keys:
        nc = curr_cats[ckey]
        oc = prev_cats.get(ckey)
        if oc is None:
            continue
        old_p = set(oc.get("pareto_ids") or [])
        new_p = set(nc.get("pareto_ids") or [])
        ent_ids = sorted(new_p - old_p)
        ex_ids = sorted(old_p - new_p)
        if not ent_ids and not ex_ids:
            continue

        nc_pts = nc.get("points") or {}
        oc_pts = oc.get("points") or {}
        pareto_order = nc.get("pareto_ids") or []

        entered_rows: list[dict[str, Any]] = []
        for cid in sorted(ent_ids, key=lambda x: pareto_order.index(x) if x in pareto_order else 999):
            pt = nc_pts[cid]
            prev_pt = oc_pts.get(cid)
            pos = describe_pareto_position(cid, nc, has_rating=True, has_price=True)
            entered_rows.append(
                {
                    "id": cid,
                    "name": pt["name"],
                    "vendor": curr_models.get(cid, {}).get("vendor") or cid.split("/", 1)[0],
                    "price": pt["price"],
                    "c": pt["c"],
                    "tier": pt["tier"],
                    "provisional": bool(pt.get("provisional", False)),
                    "frontier_rank": pos.get("frontier_rank"),
                    "frontier_total": pos.get("frontier_total"),
                    "band": pos.get("band"),
                    "is_new_model": cid in added_set,
                    "prev_c": prev_pt["c"] if prev_pt else None,
                    "prev_price": prev_pt["price"] if prev_pt else None,
                }
            )
            pareto_entered_by_model.setdefault(cid, []).append(ckey)

        exited_rows: list[dict[str, Any]] = []
        for cid in ex_ids:
            curr_pt = nc_pts.get(cid)
            old_pt = oc_pts.get(cid) or {}
            ref_pt = curr_pt or old_pt
            dom_by = None
            if curr_pt is not None:
                pos = describe_pareto_position(cid, nc, has_rating=True, has_price=True)
                dom_by = pos.get("dominated_by")
            exited_rows.append(
                {
                    "id": cid,
                    "name": str(ref_pt.get("name") or prev_models.get(cid, {}).get("name") or cid),
                    "vendor": prev_models.get(cid, {}).get("vendor") or cid.split("/", 1)[0],
                    "price": ref_pt.get("price"),
                    "c": ref_pt.get("c"),
                    "tier": ref_pt.get("tier"),
                    "still_plotted": curr_pt is not None,
                    "removed": cid not in curr_ids,
                    "dominated_by": dom_by,
                }
            )

        total_pareto_entrants += len(entered_rows)
        total_pareto_exits += len(exited_rows)
        chart_snap = _build_chart_snapshot(nc, added_ids=added_set, entered_ids=set(ent_ids))
        pareto_changes.append(
            {
                "key": ckey,
                "label": nc["label"],
                "short_label": nc["short_label"],
                "entered": entered_rows,
                "exited": exited_rows,
                "cutoffs": chart_snap["cutoffs"],
                "frontier_curve": chart_snap["frontier_curve"],
                "added_below": chart_snap["added_below"],
            }
        )

    # 2. Newly added models with exact Pareto frontier placement
    added_models: list[dict[str, Any]] = []
    spotlight_chart_keys: list[str] = []
    for cid in added_ids:
        m = curr_models[cid]
        has_rating = _has_benchmarked_rating(m)
        has_price = isinstance(m.get("price"), (int, float)) and (m["price"] or 0) > 0
        g_pos = describe_pareto_position(cid, global_cat, has_rating=has_rating, has_price=has_price)

        pareto_cats: list[dict[str, Any]] = []
        for ckey in ordered_cat_keys:
            nc = curr_cats[ckey]
            if cid in (nc.get("pareto_ids") or []):
                pos = describe_pareto_position(cid, nc, has_rating=True, has_price=True)
                pareto_cats.append(
                    {
                        "key": ckey,
                        "label": nc["label"],
                        "short_label": nc["short_label"],
                        "frontier_rank": pos["frontier_rank"],
                        "frontier_total": pos["frontier_total"],
                        "band": pos["band"],
                        "price": pos["price"],
                        "c": pos["c"],
                        "tier": pos["tier"],
                        "rank": pos["rank"],
                        "total_plotted": pos["total_plotted"],
                    }
                )
                if ckey not in spotlight_chart_keys:
                    spotlight_chart_keys.append(ckey)

        if g_pos["status"] in ("on_frontier", "below_frontier") and "global" not in spotlight_chart_keys:
            spotlight_chart_keys.insert(0, "global")

        rated_axes = {
            **{k: v for k, v in (m.get("domains") or {}).items() if k != "fast_grunt"},
            **(m.get("execution") or {}),
        }
        non_global_pareto = [c["key"] for c in pareto_cats if c["key"] != "global"]
        if non_global_pareto:
            plot_cat = non_global_pareto[0]
        elif g_pos["status"] in ("on_frontier", "below_frontier"):
            plot_cat = "global"
        else:
            plot_cat = next(
                (ck for ck in ordered_cat_keys if cid in (curr_cats[ck].get("points") or {})),
                None,
            )

        added_models.append(
            {
                "id": cid,
                "name": m["name"],
                "vendor": m["vendor"],
                "price": m.get("price"),
                "cost_tier": m.get("cost_tier"),
                "effort": m.get("effort", "default"),
                "open_weights": bool(m.get("open_weights", False)),
                "params_b": m.get("params_b"),
                "local_tier": m.get("local_tier"),
                "release_date": m.get("release_date", ""),
                "global_position": g_pos,
                "pareto_categories": pareto_cats,
                "rated_axes": rated_axes,
                "plot_category": plot_cat,
            }
        )

    def _added_sort_key(item: dict[str, Any]) -> tuple[int, float, str]:
        g_status = item["global_position"]["status"]
        has_p = bool(item["pareto_categories"])
        bucket = 0 if has_p else 1 if g_status == "below_frontier" else 2 if g_status == "unpriced" else 3
        g_c = item["global_position"].get("c")
        return (bucket, -(float(g_c) if isinstance(g_c, (int, float)) else -1e9), item["id"])

    added_models.sort(key=_added_sort_key)

    # Compact spotlight charts for categories where added models plotted (including below-frontier days)
    spotlight_charts: list[dict[str, Any]] = []
    entered_by_cat = {pc["key"]: {e["id"] for e in pc["entered"]} for pc in pareto_changes}
    for ckey in sorted(spotlight_chart_keys, key=_cat_sort_key):
        if ckey in curr_cats:
            spotlight_charts.append(
                _build_chart_snapshot(
                    curr_cats[ckey],
                    added_ids=added_set,
                    entered_ids=entered_by_cat.get(ckey, set()),
                )
            )

    # 3. Removed models
    removed_models = [
        {
            "id": cid,
            "name": prev_models[cid]["name"],
            "vendor": prev_models[cid]["vendor"],
        }
        for cid in removed_ids
    ]

    # 4. Existing models that gained new benchmarked axes (including newly benchmarked models)
    gained_axes: list[dict[str, Any]] = []
    newly_benchmarked_count = 0
    for cid in shared_ids:
        om, nm = prev_models[cid], curr_models[cid]
        old_ax = {**{k: v for k, v in (om.get("domains") or {}).items() if k != "fast_grunt"}, **(om.get("execution") or {})}
        new_ax = {**{k: v for k, v in (nm.get("domains") or {}).items() if k != "fast_grunt"}, **(nm.get("execution") or {})}
        added_ax = {k: new_ax[k] for k in sorted(set(new_ax) - set(old_ax))}
        if not added_ax:
            continue
        newly_bench = not old_ax and bool(new_ax)
        if newly_bench:
            newly_benchmarked_count += 1
        has_price = isinstance(nm.get("price"), (int, float)) and (nm["price"] or 0) > 0
        g_pos = describe_pareto_position(cid, global_cat, has_rating=True, has_price=has_price)
        gained_axes.append(
            {
                "id": cid,
                "name": nm["name"],
                "vendor": nm["vendor"],
                "price": nm.get("price"),
                "newly_benchmarked": newly_bench,
                "new_axes": added_ax,
                "pareto_entered": pareto_entered_by_model.get(cid, []),
                "global_position": g_pos,
            }
        )
    gained_axes.sort(
        key=lambda r: (
            0 if r["newly_benchmarked"] else 1,
            0 if "S" in r["new_axes"].values() else 1,
            -len(r["new_axes"]),
            r["id"],
        )
    )

    # 5. Tier promotions (S-tier promotions detailed + aggregate counts for other moves)
    s_promotions: list[dict[str, Any]] = []
    other_up_count = 0
    down_count = 0
    for cid in shared_ids:
        om, nm = prev_models[cid], curr_models[cid]
        old_all = {**(om.get("domains") or {}), **(om.get("execution") or {})}
        new_all = {**(nm.get("domains") or {}), **(nm.get("execution") or {})}
        for axis in sorted(set(new_all.keys())):
            nt = new_all[axis]
            ot = old_all.get(axis)
            if nt == ot:
                continue
            if nt == "S":
                ax_label, _ = _axis_label(axis)
                s_promotions.append(
                    {
                        "id": cid,
                        "name": nm["name"],
                        "vendor": nm["vendor"],
                        "axis": axis,
                        "axis_label": ax_label,
                        "old_tier": ot,
                        "new_tier": "S",
                        "price": nm.get("price"),
                    }
                )
            elif ot is not None:
                if _TIER_ORDER.get(nt, 0) > _TIER_ORDER.get(ot, 0):
                    other_up_count += 1
                else:
                    down_count += 1

    s_promotions.sort(key=lambda r: (1 if r["axis"] == "fast_grunt" else 0, r["id"], r["axis"]))

    # 6. Paid API price changes >= 5%
    price_changes: list[dict[str, Any]] = []
    for cid in shared_ids:
        op = prev_models[cid].get("price")
        np_ = curr_models[cid].get("price")
        if not isinstance(op, (int, float)) or not isinstance(np_, (int, float)) or op <= 0 or np_ <= 0:
            continue
        rel = (np_ - op) / op
        if abs(rel) >= _PRICE_CHANGE_MIN_REL:
            price_changes.append(
                {
                    "id": cid,
                    "name": curr_models[cid]["name"],
                    "vendor": curr_models[cid]["vendor"],
                    "old_price": round(float(op), 4),
                    "new_price": round(float(np_), 4),
                    "pct_change": round(rel * 100.0, 1),
                }
            )
    price_changes.sort(key=lambda r: (-abs(r["pct_change"]), r["id"]))

    return {
        "date": curr_snap["date"],
        "prev_date": prev_snap["date"],
        "generated_at": curr_snap["generated_at"],
        "summary": {
            "model_count": curr_snap["model_count"],
            "model_delta": curr_snap["model_count"] - prev_snap["model_count"],
            "benchmarked_count": curr_snap["benchmarked_count"],
            "added_count": len(added_models),
            "removed_count": len(removed_models),
            "newly_benchmarked_count": newly_benchmarked_count,
            "gained_axes_count": len(gained_axes),
            "pareto_entrants_count": total_pareto_entrants,
            "pareto_exits_count": total_pareto_exits,
            "pareto_categories_changed": len(pareto_changes),
            "s_promotions_count": len(s_promotions),
            "price_changes_count": len(price_changes),
        },
        "added_models": added_models,
        "removed_models": removed_models,
        "gained_axes": gained_axes,
        "pareto_changes": pareto_changes,
        "spotlight_charts": spotlight_charts,
        "tier_changes": {
            "s_promotions": s_promotions,
            "other_up_count": other_up_count,
            "down_count": down_count,
        },
        "price_changes": price_changes,
    }


def _snapshots_equal(a: dict[str, Any] | None, b: dict[str, Any] | None) -> bool:
    if a is None or b is None:
        return a is b
    return (
        a.get("date") == b.get("date")
        and a.get("models") == b.get("models")
        and a.get("categories") == b.get("categories")
    )


def record_snapshot(
    history: dict[str, Any] | None,
    curr_snap: dict[str, Any],
) -> tuple[dict[str, Any], bool]:
    """Deterministically advance or update the daily updates ledger with curr_snap.

    Returns (updated_history, changed). Never mutates the input history dict in place.
    """
    state = copy.deepcopy(history) if history else empty_history()
    latest = state.get("latest_snapshot")

    if latest is None:
        state["tracking_since"] = curr_snap["date"]
        state["prev_snapshot"] = None
        state["latest_snapshot"] = copy.deepcopy(curr_snap)
        state["days"] = []
        return state, True

    if _snapshots_equal(latest, curr_snap):
        return state, False

    curr_date = str(curr_snap["date"])
    latest_date = str(latest["date"])

    if curr_date < latest_date:
        return state, False

    if curr_date == latest_date:
        prev_snap = state.get("prev_snapshot")
        state["latest_snapshot"] = copy.deepcopy(curr_snap)
        if prev_snap is not None:
            diff = compute_daily_diff(prev_snap, curr_snap)
            days = [d for d in (state.get("days") or []) if d.get("date") != curr_date]
            days.insert(0, diff)
            days.sort(key=lambda d: d["date"], reverse=True)
            state["days"] = days[:_MAX_LEDGER_DAYS]
        return state, True

    # New calendar date: advance prev_snapshot and prepend today's diff
    diff = compute_daily_diff(latest, curr_snap)
    state["prev_snapshot"] = latest
    state["latest_snapshot"] = copy.deepcopy(curr_snap)
    days = [d for d in (state.get("days") or []) if d.get("date") != curr_date]
    days.insert(0, diff)
    days.sort(key=lambda d: d["date"], reverse=True)
    state["days"] = days[:_MAX_LEDGER_DAYS]
    return state, True


def build_updates_payload(
    history: dict[str, Any] | None,
    doc: CapabilitiesDocument,
) -> dict[str, Any]:
    """Build the public, derived-only dist/updates.json artifact from the updates ledger."""
    state = history or empty_history()
    days = list(state.get("days") or [])[:_PUBLIC_MAX_DAYS]
    return {
        "schema_version": 1,
        "generated_at": doc.generated_at,
        "taxonomy_version": doc.taxonomy_version,
        "license": data_license_payload(),
        "tracking_since": state.get("tracking_since") or doc.generated_at[:10],
        "days_count": len(days),
        "days": days,
    }


def backfill_history_from_git(repo_root: Path, commit_shas: list[str]) -> dict[str, Any]:
    """Build an updates history ledger by replaying ordered git commits that contain dist artifacts."""
    history = empty_history()
    for sha in commit_shas:
        cap_raw = subprocess.check_output(
            ["git", "show", f"{sha}:dist/capabilities.json"],
            cwd=repo_root,
        )
        fr_raw = subprocess.check_output(
            ["git", "show", f"{sha}:dist/frontier.json"],
            cwd=repo_root,
        )
        try:
            exp_raw = subprocess.check_output(
                ["git", "show", f"{sha}:dist/explorer.json"],
                cwd=repo_root,
                stderr=subprocess.DEVNULL,
            )
            exp = json.loads(exp_raw)
        except subprocess.CalledProcessError:
            exp = None

        snap = build_daily_snapshot(json.loads(cap_raw), json.loads(fr_raw), exp)
        history, _ = record_snapshot(history, snap)
    return history
