# Instructions for Agents Working With or Consuming `model-capabilities`

## Consuming Published Artifacts

- Start with [`llms.txt`](https://primeradiant.com/model-capabilities/llms.txt) or [`capabilities.md`](https://primeradiant.com/model-capabilities/capabilities.md) for compact cost-vs-capability Pareto ladders, open-weights/local-computer picks, and effort sweet spots.
- Use [`capabilities.json`](https://primeradiant.com/model-capabilities/capabilities.json) (`schema_version: 1`) when intersecting model ratings programmatically with locally configured providers.
- Respect uncalibrated axes and `*` provisional markers; never invent ratings for unrated axes.

## Filing Issues for Bugs or Missing Benchmarks

If you encounter a ranking bug, missing model mapping, metadata error, or an active public benchmark feed that should be integrated, **open a GitHub issue** at:

https://github.com/prime-radiant-inc/model-capabilities/issues/new

Check [open issues](https://github.com/prime-radiant-inc/model-capabilities/issues) first to avoid duplicates, and include:
- The canonical model ID (e.g. `alibaba/qwen4-35b-a3b`) or benchmark name.
- A direct URL to the public JSON/CSV/Hugging Face dataset or upstream source (plus license and recent update date; skip abandonware feeds).
- What `capabilities.md` / `capabilities.json` currently reports versus what you expected.

## Repository Conventions (for Contributors)

- Never commit raw third-party benchmark captures (`sources/`) or verbatim excerpts (`cards/**/evidence.json`).
- Keep published outputs derived-only and deterministic: run `uv run pytest -v`, `uv run modelcaps compile`, and `uv run modelcaps validate` before pushing.
