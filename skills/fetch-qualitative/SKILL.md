---
name: fetch-qualitative
description: Use when capturing qualitative evaluations, per-effort performance curves, throughput telemetry, and release notes for a canonical model via Chrome into local gitignored sources/.
---

# Fetch Qualitative Sources

Capture per-effort evaluation curves, throughput telemetry (`tokens_per_sec`), and qualitative behavior notes for a canonical model into local `sources/chrome/` storage.

## Output Contract

- **Exact output path:** `sources/chrome/<source_slug>/<vendor>__<model>.json`
  - Example: `sources/chrome/artificial-analysis/openai__gpt-6.2-astra.json`
  - `<vendor>__<model>` uses `__` (double underscore) in place of `/` from `canonical_model_id`.
- **Gitignore invariant:** Everything under `sources/` is strictly gitignored. Never commit raw captured JSON, markdown snapshots, or copied third-party tables.
- **Schema target:** `modelcaps.schema.ChromeCaptureRecord` (`extra="forbid"`). `src/modelcaps/fetchers/chrome_ingest.py` loads every `*.json` under `sources/chrome/` and validates it directly against `ChromeCaptureRecord`.

## Fields (`ChromeCaptureRecord`)

| Field | Type | Required | Rules |
|---|---|---|---|
| `canonical_model_id` | `string` | Yes | Canonical `vendor/model` ID (`<= 160` UTF-8 bytes, matching `^[a-z0-9._-]+/[A-Za-z0-9._:@-]+$`). |
| `source_slug` | `string` | Yes | Non-empty source identifier matching `<source_slug>` directory (e.g., `artificial-analysis`, `intelligence-ai`, `vendor-release-notes`). |
| `source_url` | `string` | Yes | Non-empty HTTPS URL of the captured page. |
| `captured_at` | `string` | Yes | RFC 3339 UTC timestamp (`YYYY-MM-DDTHH:MM:SSZ`). |
| `raw_markdown_path` | `string \| null` | No | Optional local path under `sources/chrome/` to saved markdown/DOM capture, or `null`. |
| `effort_observations` | `list[object]` | No | Per-effort metrics/observations (e.g., `effort`, `benchmark`, `score`, `tokens`, `cost_usd`, `notes`). |
| `qualitative_notes` | `list[string]` | No | Concise factual notes on observed strengths, quirks, failure modes, and calibration. |
| `tokens_per_sec` | `number \| null` | No | Output throughput in tokens/sec when reported (`> 0`), else `null`. |

## Procedure

1. Resolve the target `canonical_model_id` (`<vendor>/<model>`) from `models.dev` / `rubric/aliases.yaml` (never collapse genuinely distinct dated checkpoints unless listed in `rubric/aliases.yaml`).
2. Use `superpowers-chrome` to open public evaluation or documentation pages (for example Artificial Analysis effort/speed curves, `intelligence.ai` leaderboards, official vendor model cards/release notes, or published coding agent evaluations).
3. Save an optional raw page dump inside `sources/chrome/<source_slug>/raw/<vendor>__<model>.md` if useful for later local n-gram checks, and record its relative path in `raw_markdown_path`.
4. Extract structured `effort_observations`, `tokens_per_sec` (when measured), and grounded `qualitative_notes`. Keep every observation factual and linked to the captured page.
5. Write the JSON file to `sources/chrome/<source_slug>/<vendor>__<model>.json` and verify it validates against `ChromeCaptureRecord`.

## Example JSON (`ChromeCaptureRecord`)

```json
{
  "canonical_model_id": "openai/gpt-6.2-astra",
  "source_slug": "artificial-analysis",
  "source_url": "https://artificialanalysis.ai/models/gpt-6-2-astra",
  "captured_at": "2026-12-08T21:30:00Z",
  "raw_markdown_path": "sources/chrome/artificial-analysis/raw/openai__gpt-6.2-astra.md",
  "effort_observations": [
    {
      "effort": "medium",
      "benchmark": "AA-Coding-Index",
      "score": 0.84,
      "output_tokens": 12400
    },
    {
      "effort": "high",
      "benchmark": "AA-Coding-Index",
      "score": 0.85,
      "output_tokens": 25800
    }
  ],
  "qualitative_notes": [
    "Medium effort achieves within 1% of high effort coding accuracy at roughly half the output tokens.",
    "Throughput averages 72 tokens/sec on first-party API."
  ],
  "tokens_per_sec": 72.0
}
```
