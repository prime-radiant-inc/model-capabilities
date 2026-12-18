"""Tests for day-to-day updates history ledger, Pareto placement math, and dist/updates.json."""

from __future__ import annotations

import json
import re
from pathlib import Path

from modelcaps.history import (
    build_daily_snapshot,
    build_updates_payload,
    compute_daily_diff,
    describe_pareto_position,
    empty_history,
    load_updates_history,
    record_snapshot,
    save_updates_history,
)
from modelcaps.licensing import data_license_payload
from modelcaps.schema import CapabilitiesDocument, load_calibration_state
from modelcaps.site import (
    build_explorer_payload,
    build_frontier_payload,
    compile_site,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
RUBRIC_DIR = REPO_ROOT / "rubric"
DIST_CAPABILITIES = REPO_ROOT / "dist" / "capabilities.json"
CAL_STATE_PATH = REPO_ROOT / "data" / "calibration_state.json.gz"

BANNED_COPY_RE = re.compile(
    r"(?:—|\bhonest(?:ly)?\b|\bcrisp\b|\bseamless(?:ly)?\b|\beffortless(?:ly)?\b|\bwhenever you want\b)",
    re.IGNORECASE,
)


def _sample_category_snapshot() -> dict:
    return {
        "key": "software_eng",
        "label": "Software engineering",
        "short_label": "Software",
        "cutoffs": {"S": 152.0, "A": 144.0, "B": 135.0},
        "pareto_ids": ["acme/cheap", "acme/mid", "acme/peak"],
        "points": {
            "acme/cheap": {"id": "acme/cheap", "name": "Cheap", "price": 0.25, "c": 138.0, "se": 1.4, "tier": "B", "provisional": False},
            "acme/mid": {"id": "acme/mid", "name": "Mid", "price": 2.0, "c": 150.0, "se": 1.1, "tier": "A", "provisional": False},
            "acme/below": {"id": "acme/below", "name": "Below", "price": 3.0, "c": 145.5, "se": 1.3, "tier": "A", "provisional": False},
            "acme/peak": {"id": "acme/peak", "name": "Peak", "price": 12.0, "c": 158.0, "se": 1.0, "tier": "S", "provisional": False},
        },
    }


def _make_snapshot(
    date: str,
    models: dict,
    categories: dict,
) -> dict:
    return {
        "date": date,
        "generated_at": f"{date}T06:17:00Z",
        "model_count": len(models),
        "benchmarked_count": sum(
            1
            for m in models.values()
            if any(k != "fast_grunt" for k in m.get("domains", {})) or bool(m.get("execution"))
        ),
        "models": models,
        "categories": categories,
    }


def test_describe_pareto_position_handles_on_frontier_below_unpriced_and_unbenchmarked():
    cat = _sample_category_snapshot()

    peak_pos = describe_pareto_position("acme/peak", cat, has_rating=True, has_price=True)
    assert peak_pos["status"] == "on_frontier"
    assert peak_pos["frontier_rank"] == 3
    assert peak_pos["frontier_total"] == 3
    assert peak_pos["band"] == "peak"
    assert peak_pos["rank"] == 1
    assert peak_pos["total_plotted"] == 4
    assert peak_pos["cheaper_neighbor"]["id"] == "acme/mid"
    assert peak_pos["stronger_neighbor"] is None

    cheap_pos = describe_pareto_position("acme/cheap", cat, has_rating=True, has_price=True)
    assert cheap_pos["status"] == "on_frontier"
    assert cheap_pos["frontier_rank"] == 1
    assert cheap_pos["band"] == "budget"
    assert cheap_pos["cheaper_neighbor"] is None
    assert cheap_pos["stronger_neighbor"]["id"] == "acme/mid"

    below_pos = describe_pareto_position("acme/below", cat, has_rating=True, has_price=True)
    assert below_pos["status"] == "below_frontier"
    assert below_pos["gap_to_frontier"] == -4.5
    assert below_pos["dominated_by"]["id"] == "acme/mid"
    assert below_pos["next_frontier_step"]["id"] == "acme/peak"
    assert below_pos["rank"] == 3
    assert below_pos["total_plotted"] == 4

    unpriced_pos = describe_pareto_position("acme/local", cat, has_rating=True, has_price=False)
    assert unpriced_pos["status"] == "unpriced"

    unbench_pos = describe_pareto_position("acme/new-unrated", cat, has_rating=False, has_price=False)
    assert unbench_pos["status"] == "unbenchmarked"


def test_compute_daily_diff_captures_added_models_pareto_moves_axes_tiers_and_prices():
    prev_models = {
        "acme/cheap": {
            "name": "Cheap",
            "vendor": "acme",
            "price": 0.25,
            "cost_tier": "$",
            "effort": "default",
            "open_weights": True,
            "params_b": 32.0,
            "local_tier": "laptop_24gb",
            "release_date": "2026-10-01",
            "domains": {"software_eng": "B", "fast_grunt": "S"},
            "execution": {},
        },
        "acme/mid": {
            "name": "Mid",
            "vendor": "acme",
            "price": 2.0,
            "cost_tier": "$$",
            "effort": "medium",
            "open_weights": False,
            "params_b": None,
            "local_tier": None,
            "release_date": "2026-11-01",
            "domains": {"software_eng": "A"},
            "execution": {},
        },
        "acme/legacy": {
            "name": "Legacy",
            "vendor": "acme",
            "price": 10.0,
            "cost_tier": "$$$",
            "effort": "high",
            "open_weights": False,
            "params_b": None,
            "local_tier": None,
            "release_date": "2025-06-01",
            "domains": {"software_eng": "S"},
            "execution": {},
        },
    }
    prev_cats = {
        "global": {
            "key": "global",
            "label": "Overall frontier",
            "short_label": "Overall",
            "cutoffs": {"S": 152.0, "A": 144.0, "B": 135.0},
            "pareto_ids": ["acme/cheap", "acme/mid", "acme/legacy"],
            "points": {
                "acme/cheap": {"id": "acme/cheap", "name": "Cheap", "price": 0.25, "c": 138.0, "se": 1.2, "tier": "B", "provisional": False},
                "acme/mid": {"id": "acme/mid", "name": "Mid", "price": 2.0, "c": 149.0, "se": 1.1, "tier": "A", "provisional": False},
                "acme/legacy": {"id": "acme/legacy", "name": "Legacy", "price": 10.0, "c": 155.0, "se": 1.0, "tier": "S", "provisional": False},
            },
        },
        "software_eng": {
            "key": "software_eng",
            "label": "Software engineering",
            "short_label": "Software",
            "cutoffs": {"S": 152.0, "A": 144.0, "B": 135.0},
            "pareto_ids": ["acme/cheap", "acme/mid", "acme/legacy"],
            "points": {
                "acme/cheap": {"id": "acme/cheap", "name": "Cheap", "price": 0.25, "c": 138.0, "se": 1.2, "tier": "B", "provisional": False},
                "acme/mid": {"id": "acme/mid", "name": "Mid", "price": 2.0, "c": 149.0, "se": 1.1, "tier": "A", "provisional": False},
                "acme/legacy": {"id": "acme/legacy", "name": "Legacy", "price": 10.0, "c": 155.0, "se": 1.0, "tier": "S", "provisional": False},
            },
        },
    }

    curr_models = {
        "acme/cheap": {
            **prev_models["acme/cheap"],
            "price": 0.20,  # -20% price drop
        },
        "acme/mid": {
            **prev_models["acme/mid"],
            "domains": {"software_eng": "S"},  # S-tier promotion
            "execution": {"tool_use": "A"},  # gained axis
        },
        "nova/astra": {
            "name": "Astra",
            "vendor": "nova",
            "price": 16.0,
            "cost_tier": "$$$$",
            "effort": "high",
            "open_weights": False,
            "params_b": None,
            "local_tier": None,
            "release_date": "2026-12-12",
            "domains": {"software_eng": "S"},
            "execution": {},
        },
        "nova/astra-health": {
            "name": "Astra Health",
            "vendor": "nova",
            "price": None,
            "cost_tier": None,
            "effort": "default",
            "open_weights": False,
            "params_b": None,
            "local_tier": None,
            "release_date": "2026-12-12",
            "domains": {},
            "execution": {},
        },
    }
    curr_cats = {
        "global": {
            "key": "global",
            "label": "Overall frontier",
            "short_label": "Overall",
            "cutoffs": {"S": 152.0, "A": 144.0, "B": 135.0},
            "pareto_ids": ["acme/cheap", "acme/mid", "nova/astra"],
            "points": {
                "acme/cheap": {"id": "acme/cheap", "name": "Cheap", "price": 0.20, "c": 138.0, "se": 1.2, "tier": "B", "provisional": False},
                "acme/mid": {"id": "acme/mid", "name": "Mid", "price": 2.0, "c": 153.0, "se": 1.1, "tier": "S", "provisional": False},
                "nova/astra": {"id": "nova/astra", "name": "Astra", "price": 16.0, "c": 159.5, "se": 1.0, "tier": "S", "provisional": False},
            },
        },
        "software_eng": {
            "key": "software_eng",
            "label": "Software engineering",
            "short_label": "Software",
            "cutoffs": {"S": 152.0, "A": 144.0, "B": 135.0},
            "pareto_ids": ["acme/cheap", "acme/mid", "nova/astra"],
            "points": {
                "acme/cheap": {"id": "acme/cheap", "name": "Cheap", "price": 0.20, "c": 138.0, "se": 1.2, "tier": "B", "provisional": False},
                "acme/mid": {"id": "acme/mid", "name": "Mid", "price": 2.0, "c": 153.0, "se": 1.1, "tier": "S", "provisional": False},
                "nova/astra": {"id": "nova/astra", "name": "Astra", "price": 16.0, "c": 160.2, "se": 1.0, "tier": "S", "provisional": False},
            },
        },
    }

    diff = compute_daily_diff(
        _make_snapshot("2026-12-11", prev_models, prev_cats),
        _make_snapshot("2026-12-12", curr_models, curr_cats),
    )

    assert diff["date"] == "2026-12-12"
    assert diff["prev_date"] == "2026-12-11"
    assert diff["summary"]["added_count"] == 2
    assert diff["summary"]["removed_count"] == 1
    assert diff["summary"]["s_promotions_count"] == 1
    assert diff["summary"]["price_changes_count"] == 1

    # Added models ordered with on-frontier benchmarked model first
    assert [m["id"] for m in diff["added_models"]] == ["nova/astra", "nova/astra-health"]
    astra = diff["added_models"][0]
    assert astra["global_position"]["status"] == "on_frontier"
    assert astra["global_position"]["band"] == "peak"
    assert [c["key"] for c in astra["pareto_categories"]] == ["global", "software_eng"]

    health = diff["added_models"][1]
    assert health["global_position"]["status"] == "unbenchmarked"
    assert health["pareto_categories"] == []

    # Removed model captured
    assert [m["id"] for m in diff["removed_models"]] == ["acme/legacy"]

    # Existing model gaining a new axis captured
    assert len(diff["gained_axes"]) == 1
    assert diff["gained_axes"][0]["id"] == "acme/mid"
    assert diff["gained_axes"][0]["new_axes"] == {"tool_use": "A"}

    # Pareto changes include frontier curve snapshot for historical SVG rendering
    sw_change = next(c for c in diff["pareto_changes"] if c["key"] == "software_eng")
    assert [e["id"] for e in sw_change["entered"]] == ["nova/astra"]
    assert sw_change["entered"][0]["is_new_model"] is True
    assert [e["id"] for e in sw_change["exited"]] == ["acme/legacy"]
    assert [p["id"] for p in sw_change["frontier_curve"]] == ["acme/cheap", "acme/mid", "nova/astra"]

    # S-tier promotion and >=5% price change
    assert diff["tier_changes"]["s_promotions"][0]["id"] == "acme/mid"
    assert diff["tier_changes"]["s_promotions"][0]["axis"] == "software_eng"
    assert diff["price_changes"][0]["id"] == "acme/cheap"
    assert diff["price_changes"][0]["pct_change"] == -20.0


def test_record_snapshot_is_idempotent_across_same_day_next_day_and_out_of_order(tmp_path: Path):
    base_models = {
        "acme/a": {
            "name": "A",
            "vendor": "acme",
            "price": 1.0,
            "cost_tier": "$$",
            "effort": "default",
            "open_weights": False,
            "params_b": None,
            "local_tier": None,
            "release_date": "2026-12-01",
            "domains": {"software_eng": "A"},
            "execution": {},
        }
    }
    base_cats = {
        "global": {
            "key": "global",
            "label": "Overall frontier",
            "short_label": "Overall",
            "cutoffs": {"S": 152.0, "A": 144.0, "B": 135.0},
            "pareto_ids": ["acme/a"],
            "points": {
                "acme/a": {"id": "acme/a", "name": "A", "price": 1.0, "c": 146.0, "se": 1.2, "tier": "A", "provisional": False},
            },
        }
    }

    s1 = _make_snapshot("2026-12-09", base_models, base_cats)
    h, changed = record_snapshot(empty_history(), s1)
    assert changed is True
    assert h["tracking_since"] == "2026-12-09"
    assert h["days"] == []

    # Repeat identical snapshot -> strict no-op
    h2, changed2 = record_snapshot(h, s1)
    assert changed2 is False
    assert h2 == h

    # Next day adds a model -> appends 1 diff
    day2_models = {
        **base_models,
        "acme/b": {**base_models["acme/a"], "name": "B", "price": 5.0, "cost_tier": "$$$", "domains": {"software_eng": "S"}},
    }
    day2_cats = {
        "global": {
            **base_cats["global"],
            "pareto_ids": ["acme/a", "acme/b"],
            "points": {
                **base_cats["global"]["points"],
                "acme/b": {"id": "acme/b", "name": "B", "price": 5.0, "c": 155.0, "se": 1.1, "tier": "S", "provisional": False},
            },
        }
    }
    s2 = _make_snapshot("2026-12-10", day2_models, day2_cats)
    h3, changed3 = record_snapshot(h2, s2)
    assert changed3 is True
    assert len(h3["days"]) == 1
    assert h3["days"][0]["date"] == "2026-12-10"
    assert h3["days"][0]["summary"]["added_count"] == 1

    # Same-day re-run with another model added -> replaces 2026-12-10 diff against 2026-12-09 (not duplicating!)
    day2_rerun_models = {
        **day2_models,
        "acme/c": {**base_models["acme/a"], "name": "C", "price": None, "cost_tier": None, "domains": {}},
    }
    s2_rerun = _make_snapshot("2026-12-10", day2_rerun_models, day2_cats)
    h4, changed4 = record_snapshot(h3, s2_rerun)
    assert changed4 is True
    assert len(h4["days"]) == 1
    assert h4["days"][0]["summary"]["added_count"] == 2

    # Out-of-order older date -> ignored cleanly
    h5, changed5 = record_snapshot(h4, s1)
    assert changed5 is False
    assert h5 == h4

    # Round-trip gzipped persistence is deterministic
    hist_path = tmp_path / "updates_history.json.gz"
    save_updates_history(h4, hist_path)
    loaded = load_updates_history(hist_path)
    assert loaded == h4


def test_build_daily_snapshot_and_compile_site_emit_deterministic_updates_json(tmp_path: Path):
    doc = CapabilitiesDocument.model_validate_json(DIST_CAPABILITIES.read_text(encoding="utf-8"))
    cal_state = load_calibration_state(CAL_STATE_PATH)
    frontier = build_frontier_payload(cal_state, doc, RUBRIC_DIR)
    explorer = build_explorer_payload(cal_state, doc, RUBRIC_DIR)

    snap = build_daily_snapshot(doc, frontier, explorer)
    assert snap["date"] == doc.generated_at[:10]
    assert snap["model_count"] == len(doc.models)
    assert "global" in snap["categories"]
    assert "software_eng" in snap["categories"]

    # Simulate 2-day history and compile site twice -> byte-for-byte deterministic updates.json
    hist, _ = record_snapshot(empty_history(), snap)
    payload = build_updates_payload(hist, doc)
    assert payload["schema_version"] == 1
    assert payload["tracking_since"] == snap["date"]
    assert payload["taxonomy_version"] == doc.taxonomy_version
    assert payload["license"] == data_license_payload()

    out_a = tmp_path / "a"
    out_b = tmp_path / "b"
    files_a = compile_site(RUBRIC_DIR, doc, out_a, cal_state=cal_state, updates_history=hist)
    files_b = compile_site(RUBRIC_DIR, doc, out_b, cal_state=cal_state, updates_history=hist)

    assert "updates.json" in [p.name for p in files_a]
    for pa, pb in zip(files_a, files_b, strict=True):
        assert pa.read_bytes() == pb.read_bytes(), f"non-deterministic {pa.name}"

    updates_doc = json.loads((out_a / "updates.json").read_text(encoding="utf-8"))
    assert updates_doc["schema_version"] == 1
    assert updates_doc["license"] == data_license_payload()
    assert "prev_snapshot" not in updates_doc
    assert "latest_snapshot" not in updates_doc

    llms_txt = (out_a / "llms.txt").read_text(encoding="utf-8")
    assert "updates.json" in llms_txt
    assert BANNED_COPY_RE.search(llms_txt) is None
