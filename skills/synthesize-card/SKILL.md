---
name: synthesize-card
description: Use when synthesizing a model capability card, provenance ledger, and local evidence file from Phase 2 ranker outputs, models.dev metadata, and local sources/ captures.
---

# Synthesize Model Capability Card

Synthesize `card.json`, `provenance.json`, and local gitignored `evidence.json` for one canonical model using `rubric/synthesis_rubric.md` and `rubric/taxonomy.yaml`.

## Output Paths & Git Discipline

For canonical model `<vendor>/<model>`:
1. `cards/<vendor>/<model>/card.json` — **checked in** (`modelcaps.schema.CardFile`, `extra="forbid"`).
2. `cards/<vendor>/<model>/provenance.json` — **checked in** (`modelcaps.schema.ProvenanceFile`, `extra="forbid"`).
3. `cards/<vendor>/<model>/evidence.json` — **strictly gitignored** (`cards/**/evidence.json` in `.gitignore`); holds verbatim source excerpts backing every synthesized claim during authoring and validation.

## Strict Ownership & Non-Fabrication Rules

1. **Never own Phase 2+4 operational fields:** `card.json` MUST NOT set `cost_tier`, `speed`, or `fast_grunt` (`CardFile` forbids `fast_grunt` in `domains` and has no `cost_tier` or `speed` fields; Phase 2+4 compute those deterministically, overridable only via `overrides/`).
2. **Qualitatively grade only unbenchmarked axes:** Populate `card.json` `domains` and `execution` **only** for Layer A (excluding `fast_grunt`) and Layer B axes where Phase 2 produced no benchmark-backed tier. Every key in `domains` or `execution` MUST appear identically in `qualitative_domains` (`set(domains) | set(execution) == set(qualitative_domains)`).
3. **`"unverified"` non-fabrication rule:** Record any unsupported hypothesis or conflicting report as `"unverified"` in local `cards/<vendor>/<model>/evidence.json`, and **omit** it from `card.json`. Never guess a tier, ergonomic tag, calibration tag, or effort claim without local evidence.
4. **Original prose only:** Write `effort_notes` (`<= 220` UTF-8 bytes, single-line plain prose) and `summary` (`<= 320` UTF-8 bytes, 1-2 short sentences) in original words. Never paste raw third-party score tables or copy `>= 12`-word n-grams from `sources/chrome/`.

## `CardFile` Schema (`cards/<vendor>/<model>/card.json`)

| Field | Type | Required | Constraints |
|---|---|---|---|
| `canonical_model_id` | `string` | Yes | Canonical `vendor/model` ID (`<= 160` bytes). |
| `verbosity` | `"concise" \| "moderate" \| "verbose" \| null` | No | Phase 3 owned; `null` if unverified. |
| `ergonomics` | `list[ErgonomicsTag]` | No | Unique tags from closed `taxonomy.yaml` `ergonomics` list. |
| `calibration` | `list[CalibrationTag]` | No | Unique tags from closed `taxonomy.yaml` `calibration` list. |
| `recommended_efforts` | `map[key, EffortLevel]` | No | Keys: `"default"` or any Layer A/B key; values: `none \| minimal \| low \| medium \| high \| xhigh \| max`. |
| `effort_notes` | `string \| null` | No | Single-line plain prose (`<= 220` UTF-8 bytes, no `\n` or `\r`). |
| `summary` | `string \| null` | No | 1-2 short sentences (`<= 320` UTF-8 bytes). |
| `domains` | `map[LayerADomainNoFastGrunt, Tier]` | No | Strictly unbenchmarked Layer A keys (never `fast_grunt`) -> `S \| A \| B \| C`. |
| `execution` | `map[LayerBExecution, Tier]` | No | Strictly unbenchmarked Layer B keys -> `S \| A \| B \| C`. |
| `qualitative_domains` | `list[LayerAorBKey]` | No | Exact unique union of keys present in `domains` and `execution`. |
| `sources_summary` | `list[SourceSummaryTag]` | No | Unique tags from `taxonomy.yaml` `sources_summary`. |

## `ProvenanceFile` Schema (`cards/<vendor>/<model>/provenance.json`)

| Field | Type | Required | Constraints |
|---|---|---|---|
| `canonical_model_id` | `string` | Yes | Must match `card.json`. |
| `sources` | `list[ProvenanceSource]` | Yes | Non-empty list. Each item has `source_url`, `source_type`, `fetched_at` (RFC 3339 UTC), `license_class`, and optional `notes` (zero verbatim quotes). |

## Procedure

1. Load Phase 2 outputs (`data/calibration_state.json`, matched-item effort deltas), `models.dev` model description, `rubric/synthesis_rubric.md`, and local captures under `sources/`.
2. Draft local `cards/<vendor>/<model>/evidence.json` mapping each candidate trait, recommended effort, and unbenchmarked domain tier to verbatim excerpts or explicit `"unverified"` status.
3. Synthesize `cards/<vendor>/<model>/card.json` keeping only verified claims, adhering strictly to UTF-8 byte limits and closed enums.
4. Write `cards/<vendor>/<model>/provenance.json` with non-copyrighted source citations.
5. Validate both JSON files against `modelcaps.schema.CardFile` and `modelcaps.schema.ProvenanceFile`, then hand off to a **different vendor family** running `validate-card`.

## Example `card.json` (`CardFile`)

```json
{
  "canonical_model_id": "openai/gpt-6.2-astra",
  "verbosity": "moderate",
  "ergonomics": ["surgical"],
  "calibration": ["well_calibrated", "high_obedience"],
  "recommended_efforts": {
    "default": "medium",
    "architecture": "high",
    "perf_opt": "medium"
  },
  "effort_notes": "Medium hits the cost/quality sweet spot for coding and perf_opt at roughly half the tokens; step up to high/xhigh for architecture and hard debugging.",
  "summary": "Top-tier systems coder and planner with strong tool discipline. Utilitarian UI taste compared to top visual models, and prone to over-engineering small edits at xhigh/max.",
  "domains": {
    "code_review": "A",
    "architecture": "S"
  },
  "execution": {
    "orchestration": "A"
  },
  "qualitative_domains": ["code_review", "architecture", "orchestration"],
  "sources_summary": ["models-dev", "epoch-ai", "terminal-bench", "intelligence-ai", "qualitative-synthesis"]
}
```

## Example `provenance.json` (`ProvenanceFile`)

```json
{
  "canonical_model_id": "openai/gpt-6.2-astra",
  "sources": [
    {
      "source_url": "https://artificialanalysis.ai/models/gpt-6-2-astra",
      "source_type": "chrome-capture",
      "fetched_at": "2026-12-08T21:30:00Z",
      "license_class": "proprietary-derived-only",
      "notes": "Used locally for effort-curve and throughput synthesis; no raw scores published."
    }
  ]
}
```
