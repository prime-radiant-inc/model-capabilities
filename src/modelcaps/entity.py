"""Canonical entity resolution, virtual item keying, effort selection, and deduplication."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from modelcaps.schema import ObservationRecord

_EFFORT_ORDER: dict[str, int] = {
    "none": 0,
    "minimal": 1,
    "low": 2,
    "medium": 3,
    "high": 4,
    "xhigh": 5,
    "max": 6,
}
_STRIPPABLE_EFFORTS: tuple[str, ...] = (*_EFFORT_ORDER.keys(), "thinking")
_EFFORT_PAREN_RE = re.compile(
    r"\s*\(\s*(" + "|".join(_STRIPPABLE_EFFORTS) + r")\s*\)\s*$",
    re.IGNORECASE,
)
_EFFORT_SUFFIX_RE = re.compile(
    r"[_-](" + "|".join(_STRIPPABLE_EFFORTS) + r")$",
    re.IGNORECASE,
)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")

_AMBIGUOUS_METRICS = {"", "unknown", "ambiguous", "n/a", "na", "null", "none", "?"}
_AMBIGUOUS_PARTS = {"unknown", "ambiguous", "n/a", "na", "?"}
_SOURCE_PRIORITY: dict[str, int] = {
    "terminal-bench": 5,
    "aider-polyglot": 5,
    "epoch-ai": 4,
    "intelligence-ai": 4,
    "open-evals": 4,
    "openrouter": 2,
    "models-dev": 1,
}
_AMBIGUOUS = object()


def _norm_tokens(text: str) -> str:
    return _NON_ALNUM_RE.sub(" ", text.lower()).strip()


def _compact_tokens(text: str) -> str:
    return _NON_ALNUM_RE.sub("", text.lower())


def _clean_key_part(value: str) -> str:
    return " ".join(value.replace("|", "/").split())


def _register_unique(table: dict[str, Any], key: str, target: str) -> None:
    if not key:
        return
    existing = table.get(key)
    if existing is None:
        table[key] = target
    elif existing is not _AMBIGUOUS and existing != target:
        table[key] = _AMBIGUOUS


def load_aliases(path: Path) -> dict[str, str]:
    """Load rubric/aliases.yaml as an {alias_id: canonical_model_id} mapping."""
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return dict(data.get("aliases") or {})


def load_effort_defaults(path: Path) -> dict[str, str]:
    """Load rubric/effort_defaults.yaml as a {canonical_model_id: effort} mapping."""
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return dict(data.get("effort_defaults") or {})


def load_benchmark_map(path: Path) -> dict[str, dict[str, Any]]:
    """Load rubric/benchmark_map.yaml as a {benchmark_name: config} mapping."""
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return dict(data.get("benchmarks") or {})


class EntityResolver:
    """Resolve upstream model identifiers onto verified canonical model IDs."""

    def __init__(self, canonical_models: dict[str, dict[str, Any]], aliases: dict[str, str]) -> None:
        self._canonical: set[str] = set(canonical_models.keys())
        self._aliases: dict[str, str] = {}
        for alias_id, target in aliases.items():
            seen = {alias_id}
            curr = target
            while curr in aliases and curr not in self._canonical and curr not in seen:
                seen.add(curr)
                curr = aliases[curr]
            if curr in self._canonical:
                self._aliases[alias_id] = curr

        self._lower_map: dict[str, Any] = {}
        self._slug_map: dict[str, Any] = {}
        self._norm_slug_map: dict[str, Any] = {}
        self._vendor_norm_map: dict[str, Any] = {}
        self._name_map: dict[str, Any] = {}
        self._norm_name_map: dict[str, Any] = {}
        self._compact_map: dict[str, Any] = {}

        def index_id(raw_key: str, target: str) -> None:
            _register_unique(self._lower_map, raw_key.lower(), target)
            if "/" in raw_key:
                vendor, slug = raw_key.split("/", 1)
                _register_unique(self._slug_map, slug.lower(), target)
                _register_unique(self._norm_slug_map, _norm_tokens(slug), target)
                _register_unique(self._vendor_norm_map, f"{vendor.lower()}/{_norm_tokens(slug)}", target)
                _register_unique(self._compact_map, _compact_tokens(slug), target)
            else:
                _register_unique(self._slug_map, raw_key.lower(), target)
                _register_unique(self._norm_slug_map, _norm_tokens(raw_key), target)
                _register_unique(self._compact_map, _compact_tokens(raw_key), target)

        for cid, meta in canonical_models.items():
            index_id(cid, cid)

            if isinstance(meta, dict):
                display_name = str(meta.get("name") or "").strip()
                if display_name:
                    _register_unique(self._name_map, display_name.lower(), cid)
                    _register_unique(self._norm_name_map, _norm_tokens(display_name), cid)
                    _register_unique(self._compact_map, _compact_tokens(display_name), cid)
                for prov in meta.get("providers") or ():
                    if isinstance(prov, dict):
                        pid = str(prov.get("provider_model_id") or "").strip()
                        if pid:
                            _register_unique(self._lower_map, pid.lower(), cid)
                            _register_unique(self._slug_map, pid.lower(), cid)

        for alias_id, target in self._aliases.items():
            index_id(alias_id, target)

    def _lookup_direct(self, candidate: str) -> str | None:
        if not candidate:
            return None
        if candidate in self._canonical:
            return candidate
        if candidate in self._aliases:
            return self._aliases[candidate]

        lower = candidate.lower()
        hit = self._lower_map.get(lower)
        if isinstance(hit, str):
            return hit

        if "/" in candidate:
            vendor, slug = candidate.split("/", 1)
            hit = self._vendor_norm_map.get(f"{vendor.lower()}/{_norm_tokens(slug)}")
            return hit if isinstance(hit, str) else None

        hit = self._slug_map.get(lower)
        if isinstance(hit, str):
            return hit
        norm = _norm_tokens(candidate)
        hit = self._norm_slug_map.get(norm)
        if isinstance(hit, str):
            return hit
        hit = self._name_map.get(lower)
        if isinstance(hit, str):
            return hit
        hit = self._norm_name_map.get(norm)
        if isinstance(hit, str):
            return hit
        hit = self._compact_map.get(_compact_tokens(candidate))
        return hit if isinstance(hit, str) else None

    def resolve(self, raw_id: str) -> str | None:
        """Resolve `raw_id` to a verified canonical_model_id, or None if unknown/ambiguous."""
        cleaned = raw_id.strip()
        if not cleaned:
            return None
        direct = self._lookup_direct(cleaned)
        if direct is not None:
            return direct

        candidates = [cleaned]
        for pattern in (_EFFORT_PAREN_RE, _EFFORT_SUFFIX_RE):
            stripped = pattern.sub("", cleaned).strip()
            if stripped and stripped not in candidates:
                hit = self._lookup_direct(stripped)
                if hit is not None:
                    return hit
                candidates.append(stripped)

        # Generic prefix / preview fallbacks for leaderboards that omit vendor family names
        # (e.g. "Opus 5.5" -> "claude opus 5.5", "Gemini 3.1 Pro" -> "gemini 3.1 pro preview").
        for cand in candidates:
            if "/" in cand:
                continue
            low = cand.lower()
            fallbacks: list[str] = []
            if not low.startswith("claude "):
                fallbacks.append(f"claude {cand}")
            if not low.startswith("gemini "):
                fallbacks.append(f"gemini {cand}")
            if not low.endswith("preview"):
                fallbacks.append(f"{cand} preview")
                fallbacks.append(f"{cand}-preview")
            for fb in fallbacks:
                hit = self._lookup_direct(fb)
                if hit is not None:
                    return hit
        return None


def make_item_key(obs: ObservationRecord, harness_sensitive: bool) -> str:
    """Build the 6-part virtual item key, dropping empty/ambiguous metrics."""
    benchmark = _clean_key_part(obs.benchmark)
    metric = _clean_key_part(obs.metric)
    if not benchmark or metric.lower() in _AMBIGUOUS_METRICS:
        raise ValueError(
            f"cannot build item_key for empty/ambiguous benchmark={obs.benchmark!r} metric={obs.metric!r}"
        )

    version = _clean_key_part(obs.version) or "default"
    dataset = _clean_key_part(obs.dataset) or "default"
    variant = _clean_key_part(obs.variant_condition) or "default"
    if dataset.lower() in _AMBIGUOUS_PARTS or variant.lower() in _AMBIGUOUS_PARTS:
        raise ValueError(
            f"cannot build item_key for ambiguous dataset={obs.dataset!r} variant={obs.variant_condition!r}"
        )

    harness = (_clean_key_part(obs.harness) or "none") if harness_sensitive else "none"
    return f"{benchmark}|{version}|{dataset}|{metric}|{variant}|{harness}"


def resolve_graded_effort(
    canonical_id: str,
    observations: list[ObservationRecord],
    openrouter_default: str | None,
    curated_defaults: dict[str, str],
) -> str:
    """Select one graded_effort per model based on modal benchmarked effort (ties prefer default/higher)."""
    indep_by_effort: dict[str, set[str]] = {}
    all_by_effort: dict[str, set[str]] = {}
    for obs in observations:
        obs_id = obs.canonical_model_id if obs.canonical_model_id is not None else obs.raw_model_id
        if obs_id != canonical_id:
            continue
        eff = (obs.effort or "default").strip().lower() or "default"
        all_by_effort.setdefault(eff, set()).add(obs.benchmark)
        if obs.source != "models-dev" and not obs.is_vendor_self_report:
            indep_by_effort.setdefault(eff, set()).add(obs.benchmark)

    explicit_indep = {e: bs for e, bs in indep_by_effort.items() if e in _EFFORT_ORDER}
    explicit_all = {e: bs for e, bs in all_by_effort.items() if e in _EFFORT_ORDER}
    pool = explicit_indep or explicit_all
    if not pool:
        return "default"

    preferred: str | None = None
    if openrouter_default and openrouter_default.strip().lower() in _EFFORT_ORDER:
        preferred = openrouter_default.strip().lower()
    elif canonical_id in curated_defaults and curated_defaults[canonical_id].strip().lower() in _EFFORT_ORDER:
        preferred = curated_defaults[canonical_id].strip().lower()

    # Pick the explicit effort with the broadest benchmark coverage so multi-effort frontier
    # models are not graded on a 2-benchmark subset while dropping 8+ independent suites.
    # Tie-break: preferred default, then higher reasoning effort.
    return max(
        pool.keys(),
        key=lambda eff: (
            len(pool[eff]),
            1 if eff == preferred else 0,
            _EFFORT_ORDER[eff],
        ),
    )


def _dedup_rank(obs: ObservationRecord) -> tuple[bool, int, bool, int]:
    return (
        not obs.is_vendor_self_report,
        _SOURCE_PRIORITY.get(obs.source, 3),
        bool(obs.source_url),
        len(obs.metadata),
    )


def normalize_observations(
    raw: list[ObservationRecord],
    resolver: EntityResolver,
    benchmark_map: dict[str, Any],
) -> list[ObservationRecord]:
    """Resolve entities, normalize benchmark names/scales, key items, and deduplicate feeds."""
    bench_entries: dict[str, Any] = (
        benchmark_map["benchmarks"]
        if isinstance(benchmark_map.get("benchmarks"), dict)
        else benchmark_map
    )

    best_by_key: dict[tuple[str, str, str], ObservationRecord] = {}
    for obs in raw:
        canon_id = resolver.resolve(obs.raw_model_id)
        if canon_id is None and obs.canonical_model_id is not None:
            canon_id = resolver.resolve(obs.canonical_model_id)
        if canon_id is None:
            continue

        cfg = bench_entries.get(obs.benchmark)
        if not isinstance(cfg, dict):
            continue

        canonical_bench = str(cfg.get("canonical_name") or obs.benchmark).strip()
        raw_ver = (obs.version or "").strip()
        version = (
            str(cfg.get("default_version") or "default").strip()
            if raw_ver in ("", "default")
            else raw_ver
        )
        raw_var = (obs.variant_condition or "").strip()
        variant = (
            str(cfg.get("default_variant") or "default").strip()
            if raw_var in ("", "default")
            else raw_var
        )
        harness_sensitive = bool(cfg.get("harness_sensitive", False))
        harness = ((obs.harness or "").strip() or "none") if harness_sensitive else "none"
        effort = (obs.effort or "").strip().lower() or "default"

        score = obs.score
        elo = obs.elo
        win_rate = obs.win_rate
        if cfg.get("scale_type") == "accuracy" and cfg.get("ceiling") == 1.0 and score is not None:
            if 1.0 < score <= 100.0:
                score = score / 100.0
            if score < 0.0 or score > 1.0:
                continue
        if score is None and elo is None and win_rate is None:
            continue

        updated = obs.model_copy(
            update={
                "canonical_model_id": canon_id,
                "benchmark": canonical_bench,
                "version": version,
                "variant_condition": variant,
                "harness": harness,
                "effort": effort,
                "score": score,
            }
        )
        try:
            item_key = make_item_key(updated, harness_sensitive=harness_sensitive)
        except ValueError:
            continue
        updated = updated.model_copy(update={"item_key": item_key})

        dedup_key = (canon_id, effort, item_key)
        existing = best_by_key.get(dedup_key)
        if existing is None or _dedup_rank(updated) > _dedup_rank(existing):
            best_by_key[dedup_key] = updated

    return list(best_by_key.values())
