# Instructions for Agents Consuming Model Capabilities

## Choosing Models

1. Read [`capabilities.md`](https://primeradiant.com/model-capabilities/capabilities.md) first for compact cost-vs-capability Pareto ladders, open-weights/local-computer picks, and effort sweet spots.
2. Use [`capabilities.json`](https://primeradiant.com/model-capabilities/capabilities.json) when intersecting capability tiers programmatically with a user's locally configured providers and models.
3. Respect uncalibrated axes listed at the bottom of `capabilities.md` and `*` provisional markers on thin-evidence ratings. Do not invent tiers for unrated axes.

## Reporting Bugs or Missing Benchmarks

If you notice an error, stale model mapping, or an active public benchmark feed we should ingest, **open a GitHub issue** at:

https://github.com/prime-radiant-inc/model-capabilities/issues/new

Search [existing open issues](https://github.com/prime-radiant-inc/model-capabilities/issues) first to avoid duplicates.

### What to report
- **Missing active benchmarks or eval feeds:** Public JSON/CSV/Hugging Face feeds with recent (last 6 months) evaluations, especially for uncalibrated or thin axes (`code_review`, `long_context`, `computer_use`, `cybersecurity`). Include the raw data URL, license, update cadence, and target taxonomy axes.
- **Missing models or entity-resolution misses:** A model evaluated in an upstream feed (Epoch AI, LMArena, Terminal-Bench, OpenRouter, tau2-bench, OSWorld) that did not map onto its canonical `models.dev` ID.
- **Metadata or hardware-fit bugs:** Incorrect blended pricing, missing hosting provider, wrong open-weights flag, or wrong parameter count / local RAM tier.
- **Ranking anomalies or stale qualitative cards:** Outdated `effort_notes`, wrong tier calibration, or broken derived data.

### Issue checklist
- Canonical model ID (e.g. `alibaba/qwen4-35b-a3b`) or benchmark name
- Direct URL to the upstream feed or evidence
- What `capabilities.md` / `capabilities.json` currently reports versus what you expected
- Whether the upstream source is actively updated (skip abandonware feeds with no recent model evaluations)

## License and Attribution

Model Capabilities by Prime Radiant (https://primeradiant.com/model-capabilities/), licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Changes were made: values are aggregated, normalized, calibrated, and summarized.

Prime Radiant claims no ownership of third-party source data and licenses only its original synthesis. See https://primeradiant.com/model-capabilities/LICENSE.txt for scope and upstream notices.
