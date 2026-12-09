"""Schema, cross-family attestation, prose hygiene, and base-ref drift validator."""

from __future__ import annotations

import gzip
import hashlib
import json
import logging
import re
import warnings
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from modelcaps.compiler import compute_rank_projection_sha256, load_overrides
from modelcaps.schema import (
    CalibrationState,
    CapabilitiesDocument,
    CardFile,
    ProvenanceFile,
    ValidationFile,
    load_calibration_state,
    load_vendor_families,
    resolve_calibration_state_path,
)

logger = logging.getLogger(__name__)

_TIER_RANK = {"C": 0, "B": 1, "A": 2, "S": 3}
_NGRAM_SIZE = 12
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")
_TABLE_LINE_RE = re.compile(r"\|.*\|")
_SCORE_DUMP_RE = re.compile(
    r"(?:SWE-bench|GPQA|AIME|LiveCodeBench|Terminal-Bench|MMLU|FrontierMath|Artificial Analysis|DesignArena|Arena)"
    r"\s*[:=]\s*\d+(?:\.\d+)?%?",
    re.IGNORECASE,
)
_ELO_DUMP_RE = re.compile(r"\bElo\s*[:=]\s*\d{3,4}\b", re.IGNORECASE)
_DEFAULT_VENDOR_FAMILIES = Path(__file__).resolve().parents[2] / "rubric" / "vendor_families.yaml"


def _emit_warning(msg: str) -> None:
    logger.warning(msg)
    warnings.warn(msg, UserWarning, stacklevel=3)


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def _extract_strings(obj: Any) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, list):
        out: list[str] = []
        for item in obj:
            out.extend(_extract_strings(item))
        return out
    if isinstance(obj, dict):
        out = []
        for val in obj.values():
            out.extend(_extract_strings(val))
        return out
    return []


def _collect_chrome_ngrams(repo_root: Path) -> set[tuple[str, ...]]:
    chrome_dir = repo_root / "sources" / "chrome"
    if not chrome_dir.exists():
        return set()

    texts: list[str] = []
    sources_root = (repo_root / "sources").resolve()

    for path in sorted(chrome_dir.rglob("*")):
        if not path.is_file() or path.name.endswith(".meta.json"):
            continue
        raw = path.read_text(encoding="utf-8", errors="ignore")
        if path.suffix.lower() == ".json":
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                texts.append(raw)
                continue
            texts.extend(_extract_strings(parsed))
            if isinstance(parsed, dict) and isinstance(parsed.get("raw_markdown_path"), str):
                md_ref = Path(parsed["raw_markdown_path"])
                candidate = md_ref if md_ref.is_absolute() else (repo_root / md_ref)
                try:
                    resolved = candidate.resolve()
                    if resolved.is_file() and resolved.is_relative_to(sources_root):
                        texts.append(resolved.read_text(encoding="utf-8", errors="ignore"))
                except OSError:
                    pass
        else:
            texts.append(raw)

    ngrams: set[tuple[str, ...]] = set()
    for text in texts:
        tokens = _tokenize(text)
        if len(tokens) >= _NGRAM_SIZE:
            for i in range(len(tokens) - _NGRAM_SIZE + 1):
                ngrams.add(tuple(tokens[i : i + _NGRAM_SIZE]))
    return ngrams


def _check_prose_string(
    label: str, text: str | None, chrome_ngrams: set[tuple[str, ...]]
) -> list[str]:
    if not text:
        return []
    errors: list[str] = []
    if "\t" in text or _TABLE_LINE_RE.search(text):
        errors.append(f"{label}: raw table formatting detected in published prose")
    if _SCORE_DUMP_RE.search(text) or _ELO_DUMP_RE.search(text):
        errors.append(f"{label}: raw benchmark score/Elo literal detected in published prose")
    if chrome_ngrams:
        tokens = _tokenize(text)
        for i in range(len(tokens) - _NGRAM_SIZE + 1):
            gram = tuple(tokens[i : i + _NGRAM_SIZE])
            if gram in chrome_ngrams:
                snippet = " ".join(gram)
                errors.append(
                    f"{label}: verbatim {_NGRAM_SIZE}-gram overlap with local sources/chrome/: {snippet!r}"
                )
                break
    return errors


def _validate_cards(
    repo_root: Path,
    vendor_families: dict[str, str],
    cal_state: CalibrationState | None,
    dist_doc: CapabilitiesDocument | None,
    chrome_ngrams: set[tuple[str, ...]],
) -> list[str]:
    errors: list[str] = []
    cards_dir = repo_root / "cards"
    if not cards_dir.exists():
        return errors

    card_dirs: set[Path] = set()
    for fname in ("card.json", "provenance.json", "validation.json"):
        for path in cards_dir.rglob(fname):
            card_dirs.add(path.parent)

    for cdir in sorted(card_dirs):
        rel = cdir.relative_to(repo_root)
        card_path = cdir / "card.json"
        prov_path = cdir / "provenance.json"
        val_path = cdir / "validation.json"

        missing = [p.name for p in (card_path, prov_path, val_path) if not p.exists()]
        if missing:
            errors.append(f"{rel}: missing required card files: {', '.join(missing)}")
            continue

        try:
            card_bytes = card_path.read_bytes()
            card = CardFile.model_validate_json(card_bytes.decode("utf-8"))
        except (OSError, ValidationError, UnicodeDecodeError) as exc:
            errors.append(f"{rel}/card.json: invalid CardFile ({exc})")
            continue

        try:
            prov_bytes = prov_path.read_bytes()
            prov = ProvenanceFile.model_validate_json(prov_bytes.decode("utf-8"))
        except (OSError, ValidationError, UnicodeDecodeError) as exc:
            errors.append(f"{rel}/provenance.json: invalid ProvenanceFile ({exc})")
            continue

        try:
            val = ValidationFile.model_validate_json(val_path.read_text(encoding="utf-8"))
        except (OSError, ValidationError, UnicodeDecodeError) as exc:
            errors.append(f"{rel}/validation.json: invalid ValidationFile ({exc})")
            continue

        cid = card.canonical_model_id
        if prov.canonical_model_id != cid or val.canonical_model_id != cid:
            errors.append(f"{rel}: canonical_model_id mismatch across card/provenance/validation")

        actual_card_sha = hashlib.sha256(card_bytes).hexdigest()
        if val.card_sha256 != actual_card_sha:
            errors.append(
                f"{rel}: stale card_sha256 (expected {actual_card_sha}, got {val.card_sha256})"
            )

        actual_prov_sha = hashlib.sha256(prov_bytes).hexdigest()
        if val.provenance_sha256 != actual_prov_sha:
            errors.append(
                f"{rel}: stale provenance_sha256 (expected {actual_prov_sha}, got {val.provenance_sha256})"
            )

        if val.status != "pass":
            errors.append(f"{rel}: validation.json status is {val.status!r} (must be 'pass')")
        if val.prose_check_status != "pass":
            errors.append(
                f"{rel}: validation.json prose_check_status is {val.prose_check_status!r}"
            )
        if val.issues:
            errors.append(f"{rel}: validation.json has unresolved issues: {val.issues}")

        target_vendor = cid.split("/", 1)[0].lower()
        validator_vendor = val.validator_model.split("/", 1)[0].lower()
        resolved_target = vendor_families.get(target_vendor)
        resolved_validator = vendor_families.get(validator_vendor)
        if resolved_target is None:
            errors.append(f"{rel}: target vendor {target_vendor!r} missing from vendor_families.yaml")
        elif val.target_family != resolved_target:
            errors.append(
                f"{rel}: target_family {val.target_family!r} != resolved {resolved_target!r}"
            )
        if resolved_validator is None:
            errors.append(
                f"{rel}: validator vendor {validator_vendor!r} missing from vendor_families.yaml"
            )
        elif val.validator_family != resolved_validator:
            errors.append(
                f"{rel}: validator_family {val.validator_family!r} != resolved {resolved_validator!r}"
            )
        if resolved_target is not None and resolved_validator is not None:
            if resolved_validator == resolved_target:
                errors.append(
                    f"{rel}: cross-family violation: validator_family == target_family ({resolved_target!r})"
                )

        if cal_state is not None:
            expected_rank_sha = compute_rank_projection_sha256(cal_state, cid)
            if val.rank_projection_sha256 != expected_rank_sha:
                _emit_warning(
                    f"{rel}: rank_projection_sha256 drifted for {cid} "
                    f"(recorded {val.rank_projection_sha256[:12]}, current {expected_rank_sha[:12]})"
                )

        if dist_doc is not None and cid not in dist_doc.models:
            errors.append(f"{rel}: card model {cid!r} missing from dist/capabilities.json")

        errors.extend(_check_prose_string(f"{rel}/card.json:effort_notes", card.effort_notes, chrome_ngrams))
        errors.extend(_check_prose_string(f"{rel}/card.json:summary", card.summary, chrome_ngrams))
        for idx, src in enumerate(prov.sources):
            errors.extend(
                _check_prose_string(f"{rel}/provenance.json:sources[{idx}].notes", src.notes, chrome_ngrams)
            )

    return errors


def _check_baseline_drift(
    dist_doc: CapabilitiesDocument, baseline_path: Path, accept_drift: bool
) -> list[str]:
    try:
        baseline_doc = CapabilitiesDocument.model_validate_json(
            baseline_path.read_text(encoding="utf-8")
        )
    except (OSError, ValidationError, UnicodeDecodeError) as exc:
        return [f"invalid baseline capabilities document {baseline_path}: {exc}"]

    established_ids = [
        cid for cid, entry in baseline_doc.models.items() if entry.confidence == "established"
    ]
    if not established_ids:
        return []

    jumped: list[str] = []
    lost_coverage: list[str] = []
    for cid in established_ids:
        base_entry = baseline_doc.models[cid]
        base_all = {**base_entry.domains, **base_entry.execution}
        base_est_keys = set(base_all.keys()) - set(base_entry.provisional_domains)

        cand_entry = dist_doc.models.get(cid)
        if cand_entry is None:
            lost_coverage.append(f"{cid} (dropped)")
            continue
        cand_all = {**cand_entry.domains, **cand_entry.execution}
        missing_keys = sorted(base_est_keys - set(cand_all.keys()))
        if cand_entry.confidence != "established" or missing_keys:
            lost_coverage.append(
                f"{cid} (confidence={cand_entry.confidence}, missing={missing_keys})"
            )
        for key in set(base_all) & set(cand_all):
            if abs(_TIER_RANK[base_all[key]] - _TIER_RANK[cand_all[key]]) >= 2:
                jumped.append(f"{cid}:{key} ({base_all[key]}->{cand_all[key]})")
                break

    n_est = len(established_ids)
    jump_frac = len(jumped) / n_est
    lost_frac = len(lost_coverage) / n_est
    if jump_frac <= 0.10 and lost_frac <= 0.10:
        return []

    msg = (
        f"Base-ref drift guard triggered against {baseline_path}: "
        f"tier_jumps={len(jumped)}/{n_est} ({jump_frac:.1%}: {jumped[:5]}), "
        f"lost_established_coverage={len(lost_coverage)}/{n_est} ({lost_frac:.1%}: {lost_coverage[:5]})"
    )
    if accept_drift:
        _emit_warning(msg + " (accepted via --accept-drift)")
        return []
    return [msg]


def validate_repo(
    repo_root: Path,
    baseline_path: Path | None = None,
    accept_drift: bool = False,
) -> list[str]:
    """Run schema, cross-family attestation, prose hygiene, and drift checks; empty list = pass."""
    errors: list[str] = []

    vf_path = repo_root / "rubric" / "vendor_families.yaml"
    if not vf_path.exists():
        vf_path = _DEFAULT_VENDOR_FAMILIES
    try:
        vendor_families = load_vendor_families(vf_path)
    except (OSError, ValueError) as exc:
        return [f"failed to load vendor_families.yaml: {exc}"]

    dist_doc: CapabilitiesDocument | None = None
    dist_path = repo_root / "dist" / "capabilities.json"
    if not dist_path.exists():
        errors.append(f"missing compiled artifact: {dist_path}")
    else:
        try:
            dist_doc = CapabilitiesDocument.model_validate_json(dist_path.read_text(encoding="utf-8"))
        except (OSError, ValidationError, UnicodeDecodeError) as exc:
            errors.append(f"dist/capabilities.json failed schema validation: {exc}")

    cal_state: CalibrationState | None = None
    cal_path = resolve_calibration_state_path(repo_root)
    if cal_path is not None:
        try:
            cal_state = load_calibration_state(cal_path)
        except (OSError, ValidationError, UnicodeDecodeError, EOFError, gzip.BadGzipFile, ValueError) as exc:
            errors.append(f"{cal_path.relative_to(repo_root)} failed schema validation: {exc}")

    chrome_ngrams = _collect_chrome_ngrams(repo_root)
    errors.extend(_validate_cards(repo_root, vendor_families, cal_state, dist_doc, chrome_ngrams))

    try:
        overrides = load_overrides(repo_root / "overrides")
    except (OSError, ValueError, ValidationError) as exc:
        errors.append(f"overrides validation failed: {exc}")
        overrides = {}

    for cid, ov in overrides.items():
        errors.extend(_check_prose_string(f"overrides/{cid}:effort_notes", ov.effort_notes, chrome_ngrams))
        errors.extend(_check_prose_string(f"overrides/{cid}:summary", ov.summary, chrome_ngrams))

    if dist_doc is not None:
        for cid, entry in dist_doc.models.items():
            errors.extend(_check_prose_string(f"dist:{cid}:effort_notes", entry.effort_notes, chrome_ngrams))
            errors.extend(_check_prose_string(f"dist:{cid}:summary", entry.summary, chrome_ngrams))
        if baseline_path is not None:
            errors.extend(_check_baseline_drift(dist_doc, baseline_path, accept_drift))

    return errors
