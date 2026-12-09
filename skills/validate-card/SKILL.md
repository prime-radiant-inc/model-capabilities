---
name: validate-card
description: Use when performing cross-family validation on a synthesized capability card, checking prose hygiene against local sources, and writing validation.json.
---

# Validate Model Capability Card (Cross-Family)

Independently audit `cards/<vendor>/<model>/card.json` and `provenance.json` using a **different vendor family** than the target model, and write `cards/<vendor>/<model>/validation.json`.

## Cross-Family Eligibility Gate

1. Load `rubric/vendor_families.yaml` (via `modelcaps.schema.load_vendor_families`).
2. Resolve `target_family` from the target model's vendor prefix in `canonical_model_id`.
3. Resolve `validator_family` from the reviewing model's vendor prefix in `validator_model`.
4. **Reject** if either family is missing from `rubric/vendor_families.yaml`, or if `validator_family == target_family`. A model family must never validate its own card.

## Verification Checks

1. **Schema & Rubric Compliance:**
   - Validate `card.json` against `modelcaps.schema.CardFile` and `provenance.json` against `modelcaps.schema.ProvenanceFile`.
   - Confirm `card.json` makes zero claims for `fast_grunt`, `cost_tier`, or `speed`, and obeys `rubric/synthesis_rubric.md`.
2. **Evidence & `"unverified"` Audit:**
   - Read local `cards/<vendor>/<model>/evidence.json` (when present locally). Confirm every trait, `recommended_efforts` entry, `effort_notes` claim, `summary` claim, and `qualitative_domains` tier has grounded support and no `"unverified"` claim slipped into `card.json`.
3. **Prose Hygiene & Leak Scan (`prose_check_status`):**
   - Scan `card.json` (`effort_notes`, `summary`) and `provenance.json` (`notes`) for raw upstream score dumps, benchmark tables, or verbatim copied writeups.
   - Check against local `sources/chrome/` captures (when present) for `>= 12`-word n-gram overlap. Set `prose_check_status` to `"pass"` only when clean, else `"fail"` and append a descriptive entry to `issues`.
4. **Integrity Digests:**
   - `card_sha256`: lowercase 64-char hex SHA-256 of `cards/<vendor>/<model>/card.json` raw bytes.
   - `provenance_sha256`: lowercase 64-char hex SHA-256 of `cards/<vendor>/<model>/provenance.json` raw bytes.
   - `rank_projection_sha256`: lowercase 64-char hex SHA-256 of canonical sorted JSON (`sort_keys=True`, `separators=(",", ":")`) containing **only** the target model's discrete Phase 2 tier projection:
     `{"confidence": ..., "domains": ..., "execution": ..., "graded_effort": ..., "provisional_domains": ...}`.

## Output Contract (`cards/<vendor>/<model>/validation.json`)

Schema target: `modelcaps.schema.ValidationFile` (`extra="forbid"`). Set `status` to `"pass"` only when `prose_check_status == "pass"`, `validator_family != target_family`, and `issues` is empty.

| Field | Type | Required | Rules |
|---|---|---|---|
| `canonical_model_id` | `string` | Yes | Canonical `vendor/model` ID matching `card.json`. |
| `card_sha256` | `Sha256Hex` | Yes | 64-char lowercase hex SHA-256 of `card.json`. |
| `provenance_sha256` | `Sha256Hex` | Yes | 64-char lowercase hex SHA-256 of `provenance.json`. |
| `rank_projection_sha256` | `Sha256Hex` | Yes | 64-char lowercase hex SHA-256 of single-model discrete Phase 2 projection. |
| `prose_check_status` | `"pass" \| "fail"` | Yes | Result of original-prose and local corpus n-gram leak scan. |
| `validator_model` | `ModelID` | Yes | Canonical `vendor/model` ID of the reviewing model. |
| `validator_family` | `string` | Yes | Canonical family from `rubric/vendor_families.yaml` (`!= target_family`). |
| `target_family` | `string` | Yes | Canonical family from `rubric/vendor_families.yaml`. |
| `status` | `"pass" \| "fail"` | Yes | Overall validation verdict. |
| `checked_at` | `RFC3339UTC` | Yes | UTC timestamp (`YYYY-MM-DDTHH:MM:SSZ`). |
| `issues` | `list[string]` | No | Empty `[]` when `status == "pass"`; concrete defect notes when `"fail"`. |

## Example `validation.json` (`ValidationFile`)

```json
{
  "canonical_model_id": "openai/gpt-6.2-astra",
  "card_sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
  "provenance_sha256": "abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789",
  "rank_projection_sha256": "fedcba9876543210fedcba9876543210fedcba9876543210fedcba9876543210",
  "prose_check_status": "pass",
  "validator_model": "anthropic/claude-opus-4-6",
  "validator_family": "anthropic",
  "target_family": "openai",
  "status": "pass",
  "checked_at": "2026-12-08T22:00:00Z",
  "issues": []
}
```
