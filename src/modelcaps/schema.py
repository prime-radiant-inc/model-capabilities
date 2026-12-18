"""Pydantic v2 contracts and rubric loaders for model-capabilities."""

from __future__ import annotations

import gzip
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any, Literal, TypeVar, get_args

import yaml
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator, model_validator

from modelcaps.licensing import DataLicense

TAXONOMY_VERSION = "2026-12"

Tier = Literal["S", "A", "B", "C"]
Confidence = Literal["established", "provisional"]
EffortLevel = Literal["none", "minimal", "low", "medium", "high", "xhigh", "max"]
GradedEffort = Literal["default", "none", "minimal", "low", "medium", "high", "xhigh", "max"]
SpeedBucket = Literal["fast", "medium", "slow"]
CostTier = Literal["$", "$$", "$$$", "$$$$"]
Verbosity = Literal["concise", "moderate", "verbose"]

ErgonomicsTag = Literal[
    "surgical", "tends_to_overengineer", "sweeping_rewrites", "shortcut_risk",
    "strong_review_snr", "nitpicky", "strong_test_discipline", "lazy_edits",
]
CalibrationTag = Literal[
    "well_calibrated", "sycophantic", "stubborn", "over_refuses",
    "soft_evasion_risk", "high_obedience", "proactive_initiative", "hallucination_prone",
]
SourceSummaryTag = Literal[
    "models-dev", "epoch-ai", "terminal-bench", "aider-polyglot",
    "intelligence-ai", "open-evals", "qualitative-synthesis", "curated-override",
]
LayerADomainNoFastGrunt = Literal[
    "software_eng", "terminal_ops", "code_review", "architecture", "perf_opt",
    "ui_visual", "office_deliverables", "research_synthesis", "science_math",
    "cybersecurity", "regulated_domains", "writing_creative", "multilingual",
]
LayerADomain = LayerADomainNoFastGrunt | Literal["fast_grunt"]
LayerBExecution = Literal[
    "tool_use", "computer_use", "vision_docs", "long_context", "long_horizon", "orchestration",
]
LayerAorBKey = LayerADomain | LayerBExecution
RecommendedEffortKey = Literal["default"] | LayerAorBKey

LAYER_A_DOMAINS: tuple[str, ...] = (*get_args(LayerADomainNoFastGrunt), "fast_grunt")
LAYER_B_EXECUTION: tuple[str, ...] = get_args(LayerBExecution)

AXIS_LABELS: dict[str, tuple[str, str]] = {
    # key -> (human label, compact table header label)
    "global": ("Overall frontier", "Overall"),
    "software_eng": ("Software engineering", "Software"),
    "terminal_ops": ("Terminal ops", "Terminal"),
    "code_review": ("Code review", "Review"),
    "architecture": ("Architecture", "Arch"),
    "perf_opt": ("Performance optimization", "Perf"),
    "ui_visual": ("UI and visual", "UI"),
    "office_deliverables": ("Office deliverables", "Office"),
    "research_synthesis": ("Research synthesis", "Research"),
    "science_math": ("Science and math", "Math"),
    "cybersecurity": ("Cybersecurity", "Security"),
    "regulated_domains": ("Regulated domains", "Regulated"),
    "writing_creative": ("Writing and creative", "Writing"),
    "multilingual": ("Multilingual", "Multiling"),
    "fast_grunt": ("Fast grunt", "Fast grunt"),
    "tool_use": ("Tool use", "Tools"),
    "computer_use": ("Computer use", "GUI"),
    "vision_docs": ("Vision and docs", "Vision"),
    "long_context": ("Long context", "Long ctx"),
    "long_horizon": ("Long horizon", "Horizon"),
    "orchestration": ("Orchestration", "Orch"),
}

_MODEL_ID_RE = re.compile(r"^[a-z0-9._-]+/[A-Za-z0-9._:@-]+$")
_RFC3339_UTC_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_T = TypeVar("_T")


def _validate_model_id(value: str) -> str:
    if len(value.encode("utf-8")) > 160:
        raise ValueError(f"model id exceeds 160 UTF-8 bytes: {value!r}")
    if not _MODEL_ID_RE.match(value):
        raise ValueError(f"invalid canonical/alias model id format: {value!r}")
    return value


def _validate_rfc3339_utc(value: str) -> str:
    if not _RFC3339_UTC_RE.match(value):
        raise ValueError(f"timestamp must be RFC 3339 UTC (YYYY-MM-DDTHH:MM:SSZ): {value!r}")
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise ValueError(f"invalid RFC 3339 UTC timestamp: {value!r}") from exc
    return value


def _validate_sha256(value: str) -> str:
    if not _SHA256_RE.match(value):
        raise ValueError(f"expected 64-char lowercase hex sha256: {value!r}")
    return value


def _check_utf8_max(value: str, max_bytes: int, field_name: str) -> str:
    if len(value.encode("utf-8")) > max_bytes:
        raise ValueError(f"{field_name} exceeds {max_bytes} UTF-8 bytes")
    return value


def _validate_display_name(value: str) -> str:
    if not value.strip():
        raise ValueError("name must be non-empty")
    return _check_utf8_max(value, 80, "name")


def _validate_effort_notes(value: str) -> str:
    if "\n" in value or "\r" in value:
        raise ValueError("effort_notes must be single-line plain prose")
    return _check_utf8_max(value, 220, "effort_notes")


def _validate_summary(value: str) -> str:
    return _check_utf8_max(value, 320, "summary")


def _check_unique(values: list[_T]) -> list[_T]:
    if len(values) != len(set(values)):
        raise ValueError("list must contain unique items")
    return values


ModelID = Annotated[str, AfterValidator(_validate_model_id)]
RFC3339UTC = Annotated[str, AfterValidator(_validate_rfc3339_utc)]
Sha256Hex = Annotated[str, AfterValidator(_validate_sha256)]
DisplayName = Annotated[str, AfterValidator(_validate_display_name)]
EffortNotes = Annotated[str, AfterValidator(_validate_effort_notes)]
SummaryText = Annotated[str, AfterValidator(_validate_summary)]
UniqueErgonomics = Annotated[list[ErgonomicsTag], AfterValidator(_check_unique)]
UniqueCalibration = Annotated[list[CalibrationTag], AfterValidator(_check_unique)]
UniqueSources = Annotated[list[SourceSummaryTag], AfterValidator(_check_unique)]
UniqueDomainKeys = Annotated[list[LayerAorBKey], AfterValidator(_check_unique)]


class Traits(BaseModel):
    model_config = ConfigDict(extra="forbid")

    speed: SpeedBucket | None = None
    cost_tier: CostTier | None = None
    verbosity: Verbosity | None = None
    ergonomics: UniqueErgonomics | None = None
    calibration: UniqueCalibration | None = None


class ModelEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: DisplayName
    confidence: Confidence
    graded_effort: GradedEffort
    updated_at: RFC3339UTC
    domains: dict[LayerADomain, Tier] = Field(default_factory=dict)
    execution: dict[LayerBExecution, Tier] = Field(default_factory=dict)
    provisional_domains: UniqueDomainKeys = Field(default_factory=list)
    qualitative_domains: UniqueDomainKeys = Field(default_factory=list)
    traits: Traits | None = None
    recommended_efforts: dict[RecommendedEffortKey, EffortLevel] = Field(default_factory=dict)
    effort_notes: EffortNotes | None = None
    summary: SummaryText | None = None
    sources_summary: UniqueSources = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_domain_provenance(self) -> ModelEntry:
        prov = set(self.provisional_domains)
        qual = set(self.qualitative_domains)
        overlap = prov & qual
        if overlap:
            raise ValueError(f"provisional_domains and qualitative_domains overlap: {sorted(overlap)}")
        assigned = set(self.domains.keys()) | set(self.execution.keys())
        missing = (prov | qual) - assigned
        if missing:
            raise ValueError(
                f"provisional/qualitative domains must appear in domains or execution: {sorted(missing)}"
            )
        return self


class CapabilitiesDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    generated_at: RFC3339UTC
    taxonomy_version: str = Field(min_length=1)
    license: DataLicense | None = None
    models_dev_etag: str | None = None
    aliases: dict[ModelID, ModelID] = Field(default_factory=dict)
    models: dict[ModelID, ModelEntry] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_aliases(self) -> CapabilitiesDocument:
        model_keys = set(self.models.keys())
        collisions = set(self.aliases.keys()) & model_keys
        if collisions:
            raise ValueError(f"aliases keys must be disjoint from models keys: {sorted(collisions)}")
        dangling = {a: t for a, t in self.aliases.items() if t not in model_keys}
        if dangling:
            raise ValueError(f"aliases reference missing model targets: {dangling}")
        return self


class ObservationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw_model_id: str = Field(min_length=1)
    canonical_model_id: ModelID | None = None
    benchmark: str = Field(min_length=1)
    version: str = "default"
    dataset: str = "default"
    metric: str = ""
    variant_condition: str = "default"
    harness: str = "none"
    effort: str = "default"
    score: float | None = None
    elo: float | None = None
    win_rate: float | None = None
    source: str = Field(min_length=1)
    source_url: str | None = None
    is_vendor_self_report: bool = False
    item_key: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChromeCaptureRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    canonical_model_id: ModelID
    source_slug: str = Field(min_length=1)
    source_url: str = Field(min_length=1)
    captured_at: RFC3339UTC
    raw_markdown_path: str | None = None
    effort_observations: list[dict[str, Any]] = Field(default_factory=list)
    qualitative_notes: list[str] = Field(default_factory=list)
    tokens_per_sec: float | None = None


class ScopeCalibration(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope: str = Field(min_length=1)
    status: Literal["calibrated", "uncalibrated"] = "calibrated"
    anchored: bool = False
    mu_prior: float = 140.0
    sigma_prior: float = 10.0
    scale_a: float = 10.0
    scale_b: float = 140.0
    z_bar: float = 0.0
    items: dict[str, dict[str, float]] = Field(default_factory=dict)
    l_theta: list[list[float]] = Field(default_factory=list)
    item_order: list[str] = Field(default_factory=list)
    estimates: dict[str, dict[str, Any]] = Field(default_factory=dict)
    fitted_membership: list[ModelID] = Field(default_factory=list)
    graded_efforts: dict[ModelID, GradedEffort] = Field(default_factory=dict)
    cutoffs: dict[str, float] | None = None
    leader: dict[str, float] | None = None
    arena_items: dict[str, dict[str, float]] = Field(default_factory=dict)


class FastGruntCalibration(BaseModel):
    model_config = ConfigDict(extra="forbid")

    price_cdf: list[float] | None = None
    speed_cdf: list[float] | None = None
    floor_cdf: list[float] | None = None
    cutoffs: dict[Tier, float] | None = None


class CalibrationState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    calibrated_at: RFC3339UTC
    taxonomy_version: str = Field(default=TAXONOMY_VERSION, min_length=1)
    models_dev_etag: str | None = None
    scopes: dict[str, ScopeCalibration] = Field(default_factory=dict)
    fast_grunt: FastGruntCalibration | None = None
    operational: dict[ModelID, dict[str, Any]] = Field(default_factory=dict)


def resolve_calibration_state_path(repo_root: Path) -> Path | None:
    """Return checked-in calibration_state.json.gz if present, else .json fallback."""
    gz_path = repo_root / "data" / "calibration_state.json.gz"
    if gz_path.exists():
        return gz_path
    json_path = repo_root / "data" / "calibration_state.json"
    if json_path.exists():
        return json_path
    return None


def load_calibration_state(path: Path) -> CalibrationState:
    """Load CalibrationState from deterministic .json.gz or plain .json."""
    raw_bytes = path.read_bytes()
    if path.suffix.lower() == ".gz" or raw_bytes[:2] == b"\x1f\x8b":
        text = gzip.decompress(raw_bytes).decode("utf-8")
    else:
        text = raw_bytes.decode("utf-8")
    return CalibrationState.model_validate_json(text)


def save_calibration_state(cal_state: CalibrationState, path: Path) -> None:
    """Write CalibrationState as deterministic sorted JSON (gzipped with mtime=0 for .gz)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = (
        json.dumps(cal_state.model_dump(mode="json"), separators=(",", ":"), sort_keys=True) + "\n"
    ).encode("utf-8")
    if path.suffix.lower() == ".gz":
        with path.open("wb") as raw_f:
            with gzip.GzipFile(filename="", fileobj=raw_f, mode="wb", compresslevel=9, mtime=0) as gz_f:
                gz_f.write(payload)
    else:
        path.write_bytes(payload)


class CardFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    canonical_model_id: ModelID
    verbosity: Verbosity | None = None
    ergonomics: UniqueErgonomics = Field(default_factory=list)
    calibration: UniqueCalibration = Field(default_factory=list)
    recommended_efforts: dict[RecommendedEffortKey, EffortLevel] = Field(default_factory=dict)
    effort_notes: EffortNotes | None = None
    summary: SummaryText | None = None
    domains: dict[LayerADomainNoFastGrunt, Tier] = Field(default_factory=dict)
    execution: dict[LayerBExecution, Tier] = Field(default_factory=dict)
    qualitative_domains: UniqueDomainKeys = Field(default_factory=list)
    sources_summary: UniqueSources = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_qualitative_tiers(self) -> CardFile:
        assigned = set(self.domains.keys()) | set(self.execution.keys())
        if assigned != set(self.qualitative_domains):
            raise ValueError(
                "CardFile qualitative_domains must match assigned domains/execution keys exactly"
            )
        return self


class ProvenanceSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_url: str = Field(min_length=1)
    source_type: str = Field(min_length=1)
    fetched_at: RFC3339UTC
    license_class: str = Field(min_length=1)
    notes: str | None = None


class ProvenanceFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    canonical_model_id: ModelID
    sources: list[ProvenanceSource] = Field(min_length=1)


class ValidationFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    canonical_model_id: ModelID
    card_sha256: Sha256Hex
    provenance_sha256: Sha256Hex
    rank_projection_sha256: Sha256Hex
    prose_check_status: Literal["pass", "fail"]
    validator_model: ModelID
    validator_family: str = Field(min_length=1)
    target_family: str = Field(min_length=1)
    status: Literal["pass", "fail"]
    checked_at: RFC3339UTC
    issues: list[str] = Field(default_factory=list)


class OverrideFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    canonical_model_id: ModelID
    reason: str
    name: DisplayName | None = None
    confidence: Confidence | None = None
    graded_effort: GradedEffort | None = None
    domains: dict[LayerADomain, Tier] = Field(default_factory=dict)
    execution: dict[LayerBExecution, Tier] = Field(default_factory=dict)
    provisional_domains: UniqueDomainKeys | None = None
    qualitative_domains: UniqueDomainKeys | None = None
    traits: Traits | None = None
    recommended_efforts: dict[RecommendedEffortKey, EffortLevel] = Field(default_factory=dict)
    effort_notes: EffortNotes | None = None
    summary: SummaryText | None = None
    sources_summary: UniqueSources | None = None

    @field_validator("reason")
    @classmethod
    def _validate_reason(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("override reason must be non-empty")
        return v

    @model_validator(mode="after")
    def _validate_disjoint(self) -> OverrideFile:
        if self.provisional_domains is not None and self.qualitative_domains is not None:
            overlap = set(self.provisional_domains) & set(self.qualitative_domains)
            if overlap:
                raise ValueError(
                    f"override provisional_domains and qualitative_domains overlap: {sorted(overlap)}"
                )
        return self


def load_taxonomy(path: Path) -> dict[str, Any]:
    """Load and validate rubric/taxonomy.yaml against Spec §5.2 closed sets."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"taxonomy file must contain a mapping: {path}")
    if data.get("taxonomy_version") != TAXONOMY_VERSION:
        raise ValueError(
            f"expected taxonomy_version {TAXONOMY_VERSION!r}, got {data.get('taxonomy_version')!r}"
        )
    domains = data.get("domains") or {}
    execution = data.get("execution") or {}
    if set(domains.keys()) != set(LAYER_A_DOMAINS):
        raise ValueError("taxonomy.yaml domains keys do not match closed 14-domain set")
    if set(execution.keys()) != set(LAYER_B_EXECUTION):
        raise ValueError("taxonomy.yaml execution keys do not match closed 6-axis set")
    return data


def load_vendor_families(path: Path) -> dict[str, str]:
    """Load rubric/vendor_families.yaml as a flat {vendor_slug: canonical_family} map."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("families"), dict):
        raise ValueError(f"vendor_families file must contain a 'families' mapping: {path}")
    mapping: dict[str, str] = {}
    for family, aliases in data["families"].items():
        canon = str(family).strip().lower()
        if not canon:
            raise ValueError("canonical family name must be non-empty")
        mapping[canon] = canon
        if not isinstance(aliases, list):
            raise ValueError(f"family {family!r} aliases must be a list")
        for alias in aliases:
            slug = str(alias).strip().lower()
            if not slug:
                raise ValueError(f"empty vendor alias under family {family!r}")
            existing = mapping.get(slug)
            if existing is not None and existing != canon:
                raise ValueError(f"vendor slug {slug!r} maps to both {existing!r} and {canon!r}")
            mapping[slug] = canon
    return mapping
