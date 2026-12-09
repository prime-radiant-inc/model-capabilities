"""Tests for the static human-facing capabilities explorer and rubric site generator."""

from __future__ import annotations

import json
import re
from pathlib import Path

from modelcaps.cli import cmd_compile
from modelcaps.schema import CapabilitiesDocument, load_taxonomy
from modelcaps.site import build_rubric_payload, compile_site

REPO_ROOT = Path(__file__).resolve().parent.parent
RUBRIC_DIR = REPO_ROOT / "rubric"
DIST_CAPABILITIES = REPO_ROOT / "dist" / "capabilities.json"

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

    assert [p.name for p in files_a] == ["index.html", "styles.css", "app.js"]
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
    for name in ("capabilities.json", "index.html", "styles.css", "app.js"):
        artifact = tmp_path / "dist" / name
        assert artifact.exists() and artifact.stat().st_size > 0, f"missing compiled {name}"
