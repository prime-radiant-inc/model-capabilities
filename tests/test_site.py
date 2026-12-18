"""Tests for the static human-facing capabilities explorer and rubric site generator."""

from __future__ import annotations

import json
import re
from pathlib import Path

from modelcaps.cli import cmd_compile
from modelcaps.licensing import DATA_LICENSE_TEXT, data_license_payload
from modelcaps.schema import CapabilitiesDocument, load_calibration_state, load_taxonomy
from modelcaps.site import (
    build_agent_markdown,
    build_explorer_payload,
    build_frontier_payload,
    build_rubric_payload,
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


def _extract_embedded_json(html: str, script_id: str) -> dict:
    match = re.search(
        rf'<script\s+id="{re.escape(script_id)}"\s+type="application/json">(.*?)</script>',
        html,
        flags=re.DOTALL,
    )
    assert match is not None, f"missing embedded JSON script #{script_id}"
    return json.loads(match.group(1))


def test_build_rubric_payload_covers_entire_taxonomy_and_benchmarks():
    taxonomy = load_taxonomy(RUBRIC_DIR / "taxonomy.yaml")
    payload = build_rubric_payload(RUBRIC_DIR)

    assert payload["taxonomy_version"] == taxonomy["taxonomy_version"]
    assert [t["tier"] for t in payload["tiers"]] == ["S", "A", "B", "C"]
    assert all(t["band"] and t["summary"] for t in payload["tiers"])

    domain_keys = [d["key"] for d in payload["domains"]]
    assert domain_keys == list(taxonomy["domains"].keys())
    for item in payload["domains"]:
        assert item["label"]
        assert item["short_label"]
        assert item["scope"] == taxonomy["domains"][item["key"]]
        assert item["s_criteria"], f"missing S criteria for {item['key']}"
        assert item["abc_criteria"], f"missing A/B/C differentiation for {item['key']}"

    exec_keys = [e["key"] for e in payload["execution"]]
    assert exec_keys == list(taxonomy["execution"].keys())
    for item in payload["execution"]:
        assert item["label"]
        assert item["short_label"]
        assert item["scope"] == taxonomy["execution"][item["key"]]
        assert item["s_criteria"], f"missing S criteria for {item['key']}"
        assert item["abc_criteria"], f"missing A/B/C differentiation for {item['key']}"

    # Every closed trait enum in taxonomy.yaml must appear with a human description
    for group in ("speed", "cost_tier", "verbosity", "ergonomics", "calibration"):
        entries = payload["traits"][group]
        assert [e["key"] for e in entries] == list(taxonomy["traits"][group])
        for entry in entries:
            assert entry["description"], f"missing description for trait {group}.{entry['key']}"

    assert payload["effort_levels"] == list(taxonomy["effort_levels"])
    assert len(payload["effort_guidance"]) >= 2
    assert [s["key"] for s in payload["sources_summary"]] == list(taxonomy["sources_summary"])

    # Benchmarks deduplicated by canonical_name and mapped cleanly
    bench_names = [b["name"] for b in payload["benchmarks"]]
    assert len(bench_names) == len(set(bench_names))
    assert "SWE-bench Verified" in bench_names
    assert "Terminal-Bench" in bench_names
    assert "APEX-Agents" in bench_names

    # Vendor families for cross-family validation
    fam_names = [f["family"] for f in payload["vendor_families"]]
    assert "anthropic" in fam_names
    assert "openai" in fam_names
    assert "google" in fam_names


def test_compile_site_writes_deterministic_assets_and_escapes_script_tags(tmp_path: Path):
    doc = CapabilitiesDocument.model_validate_json(DIST_CAPABILITIES.read_text(encoding="utf-8"))

    # Copy rubric and inject a hostile script-closing sequence in a domain scope to test safe JSON embedding
    rubric_copy = tmp_path / "rubric"
    rubric_copy.mkdir()
    for path in RUBRIC_DIR.iterdir():
        if path.is_file():
            rubric_copy.joinpath(path.name).write_text(path.read_text(encoding="utf-8"), encoding="utf-8")

    tax_path = rubric_copy / "taxonomy.yaml"
    tax_text = tax_path.read_text(encoding="utf-8")
    tax_path.write_text(
        tax_text.replace(
            'software_eng: "Implementation, debugging, refactoring, multi-file repo maintenance"',
            'software_eng: "Implementation </script><script>alert(1)</script> <!-- comment -->"',
        ),
        encoding="utf-8",
    )

    out_a = tmp_path / "out_a"
    out_b = tmp_path / "out_b"
    files_a = compile_site(rubric_copy, doc, out_a)
    files_b = compile_site(rubric_copy, doc, out_b)

    assert [p.name for p in files_a] == [
        "index.html",
        "styles.css",
        "app.js",
        "llms.txt",
        "agents.md",
        "LICENSE.txt",
    ]
    for pa, pb in zip(files_a, files_b, strict=True):
        assert pa.read_bytes() == pb.read_bytes(), f"non-deterministic output for {pa.name}"

    html = (out_a / "index.html").read_text(encoding="utf-8")
    assert "</script><script>alert(1)" not in html
    embedded = _extract_embedded_json(html, "rubric-data")
    sw = next(d for d in embedded["domains"] if d["key"] == "software_eng")
    assert "</script><script>alert(1)</script>" in sw["scope"]


def test_compile_site_output_has_clean_copy_and_no_emdashes(tmp_path: Path):
    doc = CapabilitiesDocument.model_validate_json(DIST_CAPABILITIES.read_text(encoding="utf-8"))
    out_dir = tmp_path / "dist"
    written = compile_site(RUBRIC_DIR, doc, out_dir)

    for path in written:
        text = path.read_text(encoding="utf-8")
        match = BANNED_COPY_RE.search(text)
        assert match is None, f"banned copy/emdash {match.group(0)!r} found in {path.name}"

    html = (out_dir / "index.html").read_text(encoding="utf-8")
    assert "./capabilities.json" in html
    assert "./styles.css" in html
    assert "./app.js" in html
    assert str(len(doc.models)) in html
    assert '<link rel="license" href="https://creativecommons.org/licenses/by/4.0/">' in html
    assert 'href="./LICENSE.txt"' in html
    assert "claims no ownership of third-party source data" in html

    license_text = (out_dir / "LICENSE.txt").read_text(encoding="utf-8")
    assert license_text == DATA_LICENSE_TEXT
    assert "https://creativecommons.org/licenses/by/4.0/" in license_text
    assert "claims no ownership" in license_text

    for name in ("llms.txt", "agents.md"):
        text = (out_dir / name).read_text(encoding="utf-8")
        assert "licensed under CC BY 4.0" in text
        assert "https://creativecommons.org/licenses/by/4.0/" in text
        assert "claims no ownership of third-party source data" in text

    css = (out_dir / "styles.css").read_text(encoding="utf-8")
    assert "transition: all" not in css
    assert "prefers-reduced-motion" in css


def test_cmd_compile_generates_capabilities_and_site_assets(tmp_path: Path):
    # Minimal repo layout reusing real data/calibration_state.json.gz, rubric/, and cards/
    (tmp_path / "data").symlink_to(REPO_ROOT / "data")
    (tmp_path / "rubric").symlink_to(REPO_ROOT / "rubric")
    (tmp_path / "cards").symlink_to(REPO_ROOT / "cards")
    if (REPO_ROOT / "overrides").exists():
        (tmp_path / "overrides").symlink_to(REPO_ROOT / "overrides")

    rc = cmd_compile(tmp_path)
    assert rc == 0
    for name in ("capabilities.json", "capabilities.md", "llms.txt", "agents.md", "frontier.json", "explorer.json", "updates.json", "index.html", "styles.css", "app.js", "LICENSE.txt"):
        artifact = tmp_path / "dist" / name
        assert artifact.exists() and artifact.stat().st_size > 0, f"missing compiled {name}"


def test_build_frontier_payload_computes_non_dominated_pareto_curves():
    doc = CapabilitiesDocument.model_validate_json(DIST_CAPABILITIES.read_text(encoding="utf-8"))
    cal_state = load_calibration_state(CAL_STATE_PATH)

    payload = build_frontier_payload(cal_state, doc, RUBRIC_DIR)
    assert payload["taxonomy_version"] == doc.taxonomy_version
    assert payload["generated_at"] == doc.generated_at

    keys = [c["key"] for c in payload["categories"]]
    assert keys[0] == "global"
    assert "software_eng" in keys
    assert "terminal_ops" in keys
    assert "architecture" in keys
    assert "ui_visual" in keys

    for cat in payload["categories"]:
        pts = cat["points"]
        assert len(pts) >= 5, f"category {cat['key']} should have >= 5 plotted points"
        by_id = {p["id"]: p for p in pts}
        pareto_ids = cat["pareto_ids"]
        assert len(pareto_ids) >= 2, f"category {cat['key']} should have >= 2 Pareto points"

        # Verify strict Pareto monotonicity (non-decreasing price, strictly increasing c)
        # and verify NO plotted point dominates any Pareto frontier point.
        prev_price = -1.0
        prev_c = -1e9
        for pid in pareto_ids:
            pt = by_id[pid]
            assert pt["price"] >= prev_price
            assert pt["c"] > prev_c
            prev_price = pt["price"]
            prev_c = pt["c"]
            for other in pts:
                dominates = (
                    (other["price"] <= pt["price"] and other["c"] > pt["c"])
                    or (other["price"] < pt["price"] and other["c"] >= pt["c"])
                )
                assert not dominates, f"{other['id']} dominates Pareto point {pid} in {cat['key']}"

        # Verify derived-only fields (no raw benchmark scores leak into frontier.json)
        # and strictly positive paid API pricing (unpriced/local-only models never plot at $0).
        for pt in pts:
            assert pt["price"] > 0, f"non-positive price {pt['price']} plotted for {pt['id']} in {cat['key']}"
            assert set(pt.keys()) <= {
                "id",
                "name",
                "vendor",
                "price",
                "c",
                "se",
                "tier",
                "provisional",
                "active",
                "effort",
                "release_date",
                "open_weights",
                "local_tier",
                "params_b",
                "providers",
            }


def test_compile_site_with_cal_state_writes_deterministic_frontier_and_explorer_json(tmp_path: Path):
    doc = CapabilitiesDocument.model_validate_json(DIST_CAPABILITIES.read_text(encoding="utf-8"))
    cal_state = load_calibration_state(CAL_STATE_PATH)

    out_a = tmp_path / "a"
    out_b = tmp_path / "b"
    files_a = compile_site(RUBRIC_DIR, doc, out_a, cal_state=cal_state)
    files_b = compile_site(RUBRIC_DIR, doc, out_b, cal_state=cal_state)

    assert [p.name for p in files_a] == [
        "index.html",
        "styles.css",
        "app.js",
        "llms.txt",
        "agents.md",
        "LICENSE.txt",
        "frontier.json",
        "explorer.json",
        "capabilities.md",
        "updates.json",
    ]
    for pa, pb in zip(files_a, files_b, strict=True):
        assert pa.read_bytes() == pb.read_bytes()

    llms_txt = (out_a / "llms.txt").read_text(encoding="utf-8")
    assert "capabilities.md" in llms_txt
    assert "capabilities.json" in llms_txt
    assert "agents.md" in llms_txt
    assert BANNED_COPY_RE.search(llms_txt) is None

    agents_md = (out_a / "agents.md").read_text(encoding="utf-8")
    assert "github.com/prime-radiant-inc/model-capabilities/issues" in agents_md
    assert BANNED_COPY_RE.search(agents_md) is None

    md = build_agent_markdown(cal_state, doc, RUBRIC_DIR)
    assert (out_a / "capabilities.md").read_text(encoding="utf-8") == md
    assert 3000 <= len(md.encode("utf-8")) <= 32000, f"unexpected agent markdown size: {len(md)} bytes"
    assert BANNED_COPY_RE.search(md) is None
    assert "software_eng" in md
    assert "terminal_ops" in md
    assert "fast_grunt" in md
    assert "Open-weights" in md or "Open weights" in md
    assert "Local computer" in md
    assert "alibaba/qwen4-35b-a3b" in md
    assert "$/1M" in md
    assert "licensed under CC BY 4.0" in md
    assert "claims no ownership of third-party source data" in md

    frontier = json.loads((out_a / "frontier.json").read_text(encoding="utf-8"))
    assert any(c["key"] == "software_eng" for c in frontier["categories"])
    assert frontier["license"] == data_license_payload()

    explorer = build_explorer_payload(cal_state, doc, RUBRIC_DIR)
    assert explorer["schema_version"] == 1
    assert explorer["license"] == data_license_payload()
    assert len(explorer["models"]) == len(doc.models)
    # Check derived scope standings are present for calibrated frontier models
    sample_id = "anthropic/claude-fable-5-2"
    if sample_id in explorer["models"]:
        s_info = explorer["models"][sample_id]
        assert "software_eng" in s_info["scopes"]
        assert s_info["scopes"]["software_eng"]["rank"] >= 1
        assert s_info["scopes"]["software_eng"]["total"] >= s_info["scopes"]["software_eng"]["rank"]
