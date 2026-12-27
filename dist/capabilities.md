# Model Capabilities Routing Guide (`2026-12`, updated 2026-12-27)

Compact cost-vs-capability guide for selecting models and delegating subtasks.
- **Price:** 3:1 blended paid API `$/1M` tokens `(3 * input + output) / 4`. Open-weights models without paid API pricing are omitted from cost Pareto ladders and still listed under Section 2 local-computer picks.
- **Index:** Derived Beta-IRT reporting scale `140 +/- 10` calibrated daily on the rolling 6-month active cohort (`+10` = 1 SD).
- **Tiers:** `S` top ~10% frontier (within 4 pts of scope ceiling), `A` 65-90%, `B` 30-65%, `C` bottom 30%; `*` marks thin/provisional evidence.
- **How to route:** Pick **Budget** (`<= $0.50`) for routine subtasks, **Value** (`$1-$4`) for high-quality daily work, or **Peak** (`$6-$16`) for hard reasoning and multi-file work. If your configured provider lacks the listed leader, pick from Other S-tier peers or Section 3.

## 1. Cost-vs-Capability Ladders by Task

### Overall frontier (`global`)
Pooled capability across all independent benchmark suites.
- **Pareto ladder:** `subquadratic/subq-savant-1.5` ($0.11, B 142, default) -> `deepseek/deepseek-v4.1-flash-1214` ($0.26, A 146, default, open) -> `google/gemini-helium` ($3, A 151, xhigh) -> `anthropic/claude-sonnet-5-6` ($4, S 153, medium) -> `anthropic/claude-opus-5-6` ($8, S 157, medium) -> `openai/gpt-6.3-astra` ($16, S 159, max)
- **Other S-tier:** `anthropic/claude-fable-5-2` ($16, S 156, max), `google/gemini-4-neon` ($6, S 154, xhigh), `google/gemini-4-carbon` ($8, S 153, high)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B 140, max, open), `moonshotai/kimi-k3.1-pro` ($4, A 147, max, open)

### Software engineering (`software_eng`)
Implementation, debugging, refactoring, multi-file repo maintenance
- **Pareto ladder:** `subquadratic/subq-savant-1.5` ($0.11, B* 141, default) -> `meta/muse-ember-1.1` ($0.14, B 142, max) -> `deepseek/deepseek-v4.1-flash-1214` ($0.26, A 146, default, open) -> `moonshotai/kimi-k3.2-flash` ($0.53, A 147, max) -> `google/gemini-helium` ($3, A 151, xhigh) -> `anthropic/claude-sonnet-5-6` ($4, A 152, medium) -> `anthropic/claude-opus-5-6` ($8, S 157, medium) -> `openai/gpt-6.3-astra` ($16, S 161, max)
- **Other S-tier:** `anthropic/claude-fable-5-2` ($16, S 157, max), `anthropic/claude-opus-5-5` ($8, S 153, high)
- **Open weights:** `xiaomi/mimo-v2.6-flash` ($0.17, B 140, default, open), `moonshotai/kimi-k3.1-pro` ($4, A 146, max, open)

### Terminal ops (`terminal_ops`)
CLI debugging, build/test loops, sysadmin, DevOps, incident RCA
- **Pareto ladder:** `openai/gpt-6-luna` ($0.20, B* 145, max) -> `openai/gpt-6.1-terra` ($2, S* 153, max) -> `anthropic/claude-sonnet-5` ($4, S* 153, high)
- **Other S-tier:** `anthropic/claude-fable-5-2` ($16, S* 152, max), `anthropic/claude-sonnet-5-5` ($4, S* 152, xhigh), `anthropic/claude-opus-5-5` ($8, S* 150, high)
- **Open weights:** `tencent/hy4` ($1.25, B* 140, default, open)

### Architecture (`architecture`)
System design, specs, planning, multi-component tradeoffs
- **Pareto ladder:** `subquadratic/subq-savant-1.5` ($0.11, B 141, default) -> `moonshotai/kimi-k3.2-flash` ($0.53, A 144, max) -> `google/gemini-4-hydrogen` ($3, A 151, xhigh) -> `google/gemini-4-neon` ($6, S 154, xhigh) -> `anthropic/claude-opus-5-6` ($8, S 155, medium) -> `openai/gpt-6.3-astra` ($16, S 155, max)
- **Other S-tier:** `anthropic/claude-fable-5-2` ($16, S 154, max), `openai/gpt-6.2-astra` ($16, S 154, max), `openai/gpt-6-astra` ($20, S* 154, max), `google/gemini-4-argon` ($8, S 152, high), `anthropic/claude-opus-5-5` ($8, S 152, high)
- **Open weights:** `mistral/mistral-5-nano` ($0.15, B 139, max, open 95B <=128GB), `moonshotai/kimi-k3.1-pro` ($4, A 144, max, open)

### Performance optimization (`perf_opt`)
Profiling, algorithmic and low-level optimization, ML R&D
- **Pareto ladder:** `anthropic/claude-haiku-5-5` ($0.20, B 140, high) -> `openai/gpt-6.1-terra` ($2, A 151, max) -> `openai/gpt-6.2-sol` ($4, S* 158, max) -> `openai/gpt-6.3-astra` ($16, S* 162, max)
- **Other S-tier:** `openai/gpt-6.2-astra` ($16, S 157, max), `openai/gpt-6-astra` ($20, S 155, max), `anthropic/claude-fable-5-2` ($16, S 155, max)
- **Open weights:** `deepseek/deepseek-v4.1-flash-1017` ($0.47, B 138, max, open), `zhipuai/glm-5.4` ($1.94, A* 145, max, open)

### UI and visual (`ui_visual`)
Web/mobile aesthetics, layout polish, 3D/SVG/game/video code
- **Pareto ladder:** `meta/muse-ember-1.1` ($0.14, B* 142, max) -> `deepseek/deepseek-v4.1-flash-1214` ($0.26, A 147, default, open) -> `moonshotai/kimi-k3.2-flash` ($0.53, A* 153, max) -> `anthropic/claude-sonnet-5-6` ($4, A 156, medium) -> `anthropic/claude-opus-5-6` ($8, S 164, medium) -> `openai/gpt-6.3-astra` ($16, S 168, max)
- **Open weights:** `xiaomi/mimo-v2.6-flash` ($0.17, B* 140, default, open), `thinkingmachines/inkling-2-small` ($0.47, A 148, xhigh, open 594B)

### Office deliverables (`office_deliverables`)
Spreadsheets, slide decks, PDFs, memos, editing user-supplied prose
- **Pareto ladder:** `subquadratic/subq-savant-1.5` ($0.11, B 140, default) -> `meta/muse-ember-1.0` ($0.20, A 146, max) -> `meta/muse-spark-1.1` ($2, A 148, xhigh) -> `google/gemini-helium` ($3, A 149, xhigh) -> `anthropic/claude-sonnet-5-6` ($4, S 150, medium) -> `google/gemini-4-neon` ($6, S 153, xhigh) -> `openai/gpt-6.3-astra` ($16, S 163, max)
- **Other S-tier:** `anthropic/claude-fable-5` ($20, S 155, high), `anthropic/claude-fable-5-1` ($20, S 154, max), `anthropic/claude-opus-5-6` ($8, S 153, medium), `anthropic/claude-opus-4-7` ($10, S 153, high), `google/gemini-4-carbon` ($8, S 153, high)
- **Open weights:** `xiaomi/mimo-v2.6-flash` ($0.17, B* 140, default, open), `moonshotai/kimi-k3` ($6, A 147, max, open)

### Research synthesis (`research_synthesis`)
Deep investigation, primary-source search, guidance and tutoring
- **Pareto ladder:** `mistral/mistral-5-nano` ($0.15, B* 138, max, open 95B <=128GB) -> `meta/muse-ember-1.0` ($0.20, B* 143, max) -> `google/gemini-3-flash-preview` ($1.12, A 146, minimal) -> `meta/muse-spark-1.3` ($2, A 148, max) -> `google/gemini-4-hydrogen` ($3, A 151, xhigh) -> `google/gemini-4-neon` ($6, A 154, xhigh) -> `anthropic/claude-opus-5-6` ($8, S 160, medium) -> `anthropic/claude-fable-5-2` ($16, S 164, max)
- **Open weights:** `mistral/mistral-5-nano` ($0.15, B* 138, max, open 95B <=128GB), `moonshotai/kimi-k3.1-pro` ($4, A* 144, max, open)

### Science and math (`science_math`)
Formal proofs (Lean), statistics, physics/bio, quantitative modeling
- **Pareto ladder:** `meta/muse-ember-1.1` ($0.14, B 142, max) -> `thinkingmachines/inkling-2-small` ($0.47, A 145, xhigh, open 594B) -> `openai/gpt-6.1-terra` ($2, A 148, max) -> `google/gemini-4-hydrogen` ($3, A 151, xhigh) -> `google/gemini-4-neon` ($6, S 155, xhigh) -> `anthropic/claude-opus-5-6` ($8, S* 156, medium) -> `openai/gpt-6.3-astra` ($16, S 163, max)
- **Other S-tier:** `openai/gpt-6.2-astra` ($16, S 155, max), `anthropic/claude-fable-5-2` ($16, S 153, max)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B 137, max, open), `moonshotai/kimi-k3.1-pro` ($4, A 145, max, open)

### Cybersecurity (`cybersecurity`)
Vulnerability discovery, patching, offensive and defensive security
- **Pareto ladder:** `mistral/mistral-5-nano` ($0.15, S* 154, max, open 95B <=128GB) -> `mistral/mistral-5-flash` ($0.31, S* 155, max, open 422B)
- **Other S-tier:** `moonshotai/kimi-k3.1-pro` ($4, S* 154, max, open)

### Regulated domains (`regulated_domains`)
Legal, finance/tax, clinical/healthcare (sub-specialties noted in prose)
- **Pareto ladder:** `subquadratic/subq-savant-1.5` ($0.11, B 138, default) -> `meta/muse-ember-1.0` ($0.20, B 143, max) -> `meta/muse-spark-1.2` ($2, S 151, xhigh) -> `google/gemini-4-neon` ($6, S 153, xhigh) -> `anthropic/claude-opus-5-6` ($8, S 156, medium)
- **Other S-tier:** `openai/gpt-6.3-astra` ($16, S 154, max), `google/gemini-4-carbon` ($8, S 154, high), `google/gemini-4-argon` ($8, S 154, high), `anthropic/claude-fable-5-2` ($16, S 153, max), `anthropic/claude-sonnet-5-6` ($4, S 153, medium)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B 139, max, open), `moonshotai/kimi-k3` ($6, A 150, max, open)

### Writing and creative (`writing_creative`)
Clear prose, creative fiction, ideation, brainstorming, roleplay
- **Pareto ladder:** `zhipuai/glm-5.3-flash` ($0.19, B 141, max, open) -> `meta/muse-spark-1.3` ($2, A 145, max) -> `google/gemini-4-hydrogen` ($3, A 149, xhigh) -> `google/gemini-4-neon` ($6, S* 153, xhigh) -> `google/gemini-4-carbon` ($8, S* 157, high)
- **Other S-tier:** `openai/gpt-6.3-astra` ($16, S* 156, max), `google/gemini-4-argon` ($8, S* 154, high)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B 141, max, open), `moonshotai/kimi-k3` ($6, A 145, max, open)

### Multilingual (`multilingual`)
Translation, non-English fluency and cross-lingual reliability
- **Pareto ladder:** `meta/muse-ember-1.0` ($0.20, B* 143, max) -> `meta/muse-spark-1.2` ($2, A* 148, xhigh) -> `google/gemini-4-neon` ($6, S* 152, xhigh) -> `google/gemini-4-carbon` ($8, S* 155, high) -> `openai/gpt-6.3-astra` ($16, S* 159, max)
- **Other S-tier:** `google/gemini-4-argon` ($8, S* 154, high), `meta/muse-wonder-1.0` ($8, S* 151, max)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B* 142, max, open), `moonshotai/kimi-k3` ($6, A* 145, max, open)

### Tool use (`tool_use`)
Schema fidelity, parallel tool calling, stateful SaaS/MCP workflows
- **Pareto ladder:** `minimax/MiniMax-M3.1-Flash` ($0.26, B* 141, default, open) -> `moonshotai/kimi-k3.2-flash` ($0.53, A* 147, max) -> `google/gemini-helium` ($3, A* 151, xhigh) -> `anthropic/claude-sonnet-5-6` ($4, S* 154, medium) -> `anthropic/claude-fable-5-2` ($16, S* 158, max)
- **Other S-tier:** `openai/gpt-6.3-astra` ($16, S* 156, max), `anthropic/claude-opus-5-6` ($8, S* 155, medium), `google/gemini-4-neon` ($6, S* 154, xhigh), `google/gemini-4-carbon` ($8, S* 153, high)
- **Open weights:** `minimax/MiniMax-M3.1-Flash` ($0.26, B* 141, default, open), `mistral/mistral-large-4` ($1.05, B* 144, high, open 1.0T)

### Computer use (`computer_use`)
GUI, browser, desktop, and mobile control and screen grounding
- **Pareto ladder:** `minimax/MiniMax-M3.1-Flash` ($0.26, C* 140, default, open) -> `meta/muse-spark-1.3` ($2, A* 148, max) -> `anthropic/claude-opus-5` ($10, S* 149, max)

### Vision and docs (`vision_docs`)
Accurate reading of screenshots, UI diffs, charts, schematics, dense PDFs
- **Pareto ladder:** `anthropic/claude-haiku-5-5` ($0.20, B* 144, high) -> `alibaba/qwen3.8-max` ($3, A 146, xhigh) -> `openai/gpt-6.2-sol` ($4, S* 155, max) -> `openai/gpt-6.3-astra` ($16, S* 171, max)
- **Other S-tier:** `google/gemini-4-carbon` ($8, S* 156, high), `google/gemini-4-argon` ($8, S* 154, high), `anthropic/claude-fable-5` ($20, S 153, high)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B 141, max, open), `moonshotai/kimi-k3` ($6, B 145, max, open)

### Long horizon (`long_horizon`)
Multi-hour / 100-500+ turn serial execution, compaction and file-backed state survival, low late-horizon collapse
- **Pareto ladder:** `meta/muse-ember-1.0` ($0.20, B* 142, max) -> `deepseek/deepseek-v4.1-flash-1017` ($0.47, A* 147, max, open) -> `google/gemini-4-hydrogen` ($3, A* 153, xhigh) -> `google/gemini-4-neon` ($6, S* 160, xhigh) -> `anthropic/claude-fable-5-2` ($16, S* 161, max)
- **Other S-tier:** `google/gemini-4-carbon` ($8, S* 160, high), `google/gemini-4-argon` ($8, S* 158, high), `openai/gpt-6.3-astra` ($16, S* 157, max)

### Orchestration (`orchestration`)
Decomposing work, delegating cleanly to subagents, knowing when to clarify or escalate
- **Pareto ladder:** `meta/muse-ember-1.0` ($0.20, B* 135, max) -> `mistral/mistral-5-flash` ($0.31, B 144, max, open 422B) -> `moonshotai/kimi-k3.2-flash` ($0.53, A 150, max) -> `google/gemini-helium` ($3, A 151, xhigh) -> `anthropic/claude-sonnet-5-6` ($4, S 155, medium) -> `anthropic/claude-fable-5-2` ($16, S 157, max)
- **Other S-tier:** `openai/gpt-6.3-astra` ($16, S 155, max), `anthropic/claude-opus-5-6` ($8, S 155, medium), `google/gemini-4-neon` ($6, S 154, xhigh), `google/gemini-4-carbon` ($8, S 154, high)

### Fast bulk and triage (`fast_grunt`)
Cheap, low-latency triage, extraction, classification, and bulk subtasks (<= $0.30/1M with B+ overall floor).
- **Top picks:** `deepseek/deepseek-v4.1-flash-1214` ($0.26, overall A 146, default), `alibaba/qwen3.8-flash-next` ($0.26, overall B 143, default), `meta/muse-ember-1.1` ($0.14, overall B 142, max), `subquadratic/subq-savant-1.5` ($0.11, overall B 142, default), `zhipuai/glm-5.3-flash` ($0.19, overall B 140, max), `minimax/MiniMax-M3.1-Flash` ($0.26, overall B 139, default)

## 2. Open-Weights and Local-Computer Picks

- **Hosted / cluster open weights (Overall Pareto):** `zhipuai/glm-5.3-flash` ($0.19, B 140, open) -> `deepseek/deepseek-v4.1-flash-1214` ($0.26, A 146, open) -> `moonshotai/kimi-k3.1-pro` ($4, A 147, open)
- **Local computer Desktop `<= 128 GB` RAM (`<= 150B` at Q4):** `alibaba/qwen3.8-flash-next` (open 125B <=128GB, $0.26 hosted, overall B 143), `mistral/mistral-5-nano` (open 95B <=128GB, $0.15 hosted, overall C 137), `alibaba/qwen4-35b-a3b` (open 35B <=64GB, $0.14 hosted, overall C 136)
- **Local computer Workstation `<= 64 GB` RAM (`<= 80B` at Q4):** `alibaba/qwen4-35b-a3b` (open 35B <=64GB, $0.14 hosted, overall C 136), `alibaba/qwen3.8-27b` (open 27B <=24GB, $0.79 hosted, overall C 135), `thinkingmachines/inkling-2-mini` (open 26.4B <=24GB, $0.24 hosted, overall C 127)
- **Local computer Laptop / 24 GB GPU (`<= 32B` at Q4):** `alibaba/qwen3.8-27b` (open 27B <=24GB, $0.79 hosted, overall C 135), `thinkingmachines/inkling-2-mini` (open 26.4B <=24GB, $0.24 hosted, overall C 127), `alibaba/qwen3.6-27b` (open 27B <=24GB, $1.35 hosted, overall C 126)

## 3. Active Model Quick Reference

- `openai/gpt-6.3-astra` | $16 | eff:max | overall:S(159) | sw:S term:B* arch:S perf:S* ui:S off:S res:A math:S reg:S writ:S* mling:S* tool:S* vis:S* hor:S* orch:S
- `anthropic/claude-opus-5-6` | $8 | eff:medium | overall:S(157) | sw:S arch:S ui:S off:S res:S math:S* reg:S writ:A mling:A* tool:S* orch:S
- `anthropic/claude-fable-5-2` | $16 | eff:max | overall:S(156) | sw:S term:S* arch:S perf:S ui:A off:A res:S math:S reg:S writ:A* mling:A* tool:S* vis:A hor:S* orch:S
- `google/gemini-4-neon` | $6 | eff:xhigh | overall:S(154) | sw:A arch:S perf:A ui:A off:S res:A math:S reg:S writ:S* mling:S* tool:S* hor:S* orch:S
  Low and medium tied on both ARC-AGI puzzle sets; high scored lower on both. These comparisons cover puzzles only.
- `google/gemini-4-carbon` | $8 | eff:high | overall:S(153) | sw:A arch:A perf:A ui:A off:S res:A math:A reg:S writ:S* mling:S* tool:S* vis:S* hor:S* orch:S
  Medium beat both low and high on ARC-AGI-1 and ARC-AGI-2. The terminal benchmark used high without a matched medium run.
- `anthropic/claude-sonnet-5-6` | $4 | eff:medium | overall:S(153) | sw:A arch:A perf:A* ui:A off:S res:A math:A reg:S writ:A mling:A* tool:S* orch:S
- `anthropic/claude-opus-5-5` | $8 | eff:high | overall:A(152) | sw:S term:S* arch:S perf:A ui:A off:A res:A math:A sec:C* reg:A writ:A* mling:A* tool:A* vis:A hor:B* orch:A
- `google/gemini-helium` | $3 | eff:xhigh | overall:A(151) | sw:A arch:A ui:A off:A res:A math:A reg:A writ:A mling:A* tool:A* orch:A
- `openai/gpt-6-astra` | $20 | eff:max (rec def=medium,arch=high) | overall:A(151) | sw:A term:B* arch:S* perf:S ui:A off:A res:A math:A sec:C* reg:A writ:B mling:B* tool:A* vis:B hor:A* orch:A
  Medium delivers nearly identical quality to high/xhigh/max across matched evals; low drops noticeably and none degrades sharply.
- `google/gemini-4-argon` | $8 | eff:high | overall:A(150) | sw:A arch:S perf:A ui:A off:S res:A math:A reg:S writ:S* mling:S* tool:A* vis:S* hor:S* orch:A
  Medium and high tied on ARC-AGI-1. On ARC-AGI-2, high improved on medium, though the larger gain came from moving from low to medium.
- `anthropic/claude-fable-5-1` | $20 | eff:max (rec def=medium,math=high,sw=high) | overall:A(150) | sw:A term:A* arch:A perf:A ui:A off:S res:A math:A sec:C* reg:A writ:A mling:A* tool:A* vis:A hor:A* orch:A
  Medium stays close to high with minimal quality loss, whereas low drops sharply; xhigh/max add only tiny marginal gains.
- `google/gemini-4-hydrogen` | $3 | eff:xhigh | overall:A(150) | sw:A arch:A perf:B* ui:A off:A res:A math:A reg:A writ:A mling:A* tool:A* hor:A* orch:A
  On ARC-AGI-2, moving from low to medium gave the largest gain. High and xhigh each added less; high and xhigh tied on ARC-AGI-1.
- `openai/gpt-6.2-astra` | $16 | eff:max (rec def=medium,arch=high,term=high) | overall:A(149) | sw:A term:A* arch:S perf:S ui:A* off:B res:A math:S sec:B* reg:B writ:B mling:B* tool:A* vis:B hor:A* orch:A
  Medium captures nearly all of high/xhigh quality at much lower token spend; step up to high for architecture and tough shell tasks.
- `anthropic/claude-sonnet-5-5` | $4 | eff:xhigh | overall:A(149) | sw:A term:S* arch:A perf:B ui:A off:A res:A math:A reg:A writ:B mling:B* tool:A* vis:B hor:A* orch:A
- `openai/gpt-6.1-sol` | $4 | eff:max (rec def=medium,sw=high,term=high) | overall:A(149) | sw:A term:B* arch:A perf:A ui:A off:A res:A math:A reg:A writ:B mling:B* tool:A* vis:A hor:B* orch:A
  Medium hits a strong cost/quality balance; stepping up to high yields meaningful gains on harder coding, whereas xhigh/max add little.
- `openai/gpt-6.2-sol` | $4 | eff:max | overall:A(148) | sw:A term:C* arch:A perf:S* ui:A* off:B res:A math:A sec:B* reg:A writ:B mling:B* tool:A* vis:S* hor:A* orch:A
- `anthropic/claude-fable-5` | $20 | eff:high | overall:A(148) | sw:A term:A* arch:A perf:A ui:B off:S res:A math:A reg:A writ:A mling:A* tool:B vis:S hor:B* orch:B
- `anthropic/claude-opus-5` | $10 | eff:max | overall:A(147) | sw:A term:A* arch:A perf:A ui:A off:S res:A math:A reg:A writ:A mling:A* tool:B gui:S* vis:A hor:A* orch:B
- `moonshotai/kimi-k3.1-pro` | $4 | eff:max (rec def=max,term=max) | open | overall:A(147) | sw:A term:B* arch:A perf:B ui:A off:A res:A* math:A sec:S* reg:A writ:B mling:B* tool:B* hor:B* orch:B
  Configured for max always-on reasoning in OpenRouter; keeps terminal agent token usage relatively lean compared to peers.
- `meta/muse-wonder-1.0` | $8 | eff:max | overall:A(146) | sw:A term:B* arch:B perf:B ui:A off:A res:B* math:A reg:A writ:A mling:S* tool:B* vis:A hor:A* orch:B*
- `openai/gpt-6.1-terra` | $2 | eff:max | overall:A(146) | sw:A term:S* arch:B perf:A ui:A* off:B res:B math:A reg:B writ:B mling:B* tool:A* vis:B hor:A* orch:A
- `openai/gpt-5.6-sol` | $11.2 | eff:xhigh (rec def=medium,arch=high,sw=high,term=xhigh) | overall:A(146) | sw:B term:A* arch:A perf:A ui:B off:A res:A math:A reg:A writ:A mling:A* tool:B* gui:B* vis:A orch:B*
  Raising effort from medium to high/xhigh produces large accuracy gains on hard tasks, whereas low degrades performance steeply.
- `deepseek/deepseek-v4.1-flash-1214` | $0.26 | eff:default | open | overall:A(146) | sw:A arch:B ui:A off:B res:B* reg:B fg:S
- `moonshotai/kimi-k3` | $6 | eff:max | open | overall:A(146) | sw:A arch:B perf:B ui:A off:A res:B math:B sec:B* reg:A writ:A mling:A* tool:B* vis:B hor:C* orch:C*
- `alibaba/qwen4-max` | $2.12 | eff:xhigh (rec def=high,math=xhigh,sw=xhigh) | overall:A(146) | sw:A term:C* arch:A perf:B* ui:A* off:A res:B math:B reg:A tool:B* hor:A* orch:B
  High serves as the default practical ceiling; step up to xhigh only when extra reasoning tokens justify gains on hard coding or math.
- `meta/muse-spark-1.3` | $2 | eff:max (rec def=medium,sw=high,ui=high) | overall:A(145) | sw:A term:C* arch:A* perf:B ui:A off:A res:A math:B sec:B* reg:A writ:A mling:A* tool:C* gui:A* vis:A hor:C* orch:C*
  OpenRouter defaults to medium; max effort trails marginally over xhigh on matched items while burning heavy agent token volume.
- `moonshotai/kimi-k3.2-flash` | $0.52 | eff:max | overall:A(144) | sw:A arch:A ui:A* off:B res:A* reg:B writ:B mling:B* tool:A* vis:B orch:A fg:A
- `zhipuai/glm-5.4` | $1.94 | eff:max (rec def=high,sw=max) | open | overall:A(144) | sw:A arch:B perf:A* ui:B off:B res:B math:C reg:B tool:B* vis:B hor:B* orch:B*
  Defaults to max reasoning on Frontier evals, cutting agent token burn in half compared to GLM-5.3; try high first to trim spend.
- `google/gemini-3.8-flash` | $3 | eff:high | overall:A(144) | sw:B term:A* arch:A perf:B ui:B off:A res:A math:A sec:C* reg:A writ:A mling:A* tool:C* vis:A hor:B* orch:B*
  High beat the medium default on both ARC-AGI puzzle sets. The gain was larger on ARC-AGI-2, where low also trailed medium.
- `alibaba/qwen3.8-max` | $3 | eff:xhigh (rec def=xhigh) | overall:B(144) | sw:B arch:B* ui:B off:A res:B math:B reg:A writ:A mling:A* tool:B* vis:A hor:B* orch:B*
  Evaluated primarily at xhigh reasoning; matched lower-effort comparison data is sparse, so keep xhigh for demanding research or math.
- `anthropic/claude-opus-4-7` | $10 | eff:high | overall:B(143) | sw:C arch:B perf:B ui:C off:S res:B math:B reg:S writ:A mling:A* tool:B* gui:C* vis:A hor:C* orch:C*
- `alibaba/qwen3.8-flash-next` | $0.26 | eff:default | open 125B <=128GB | overall:B(143) | sw:B* ui:B* fg:A
- `meta/muse-ember-1.0` | $0.20 | eff:max | overall:B(142) | sw:B term:B* arch:B ui:B off:A res:B* math:C reg:B writ:B mling:B* tool:C* vis:B hor:B* orch:B*
- `meta/muse-ember-1.1` | $0.14 | eff:max | overall:B(142) | sw:B term:C* arch:B ui:B* off:B res:C math:B reg:B fg:S
- `subquadratic/subq-savant-1.5` | $0.11 | eff:default | overall:B(142) | sw:B* arch:B off:B res:C* reg:B fg:S
- `mistral/mistral-5-flash` | $0.31 | eff:max | open 422B | overall:B(142) | sw:B arch:B ui:B off:B res:B* sec:S* reg:B writ:C mling:C* tool:B* vis:C orch:B fg:A
- `meta/muse-spark-1.2` | $2 | eff:xhigh | overall:B(141) | sw:C arch:A* perf:C* ui:C off:A res:A math:B reg:S writ:B mling:A* tool:B* gui:C* vis:A hor:C* orch:C*
- `deepseek/deepseek-v4.1-flash-1017` | $0.47 | eff:max (rec def=high,arch=max) | open | overall:B(141) | sw:B arch:B perf:B ui:B off:B res:B math:B sec:A* reg:B tool:C* hor:A* orch:B*
  Never turn reasoning off (none collapses catastrophically); high provides solid accuracy with max adding modest gains on hard tasks.
- `xai/grok-4.7` | $3 | eff:xhigh (rec def=medium,hor=high,sw=high) | overall:B(141) | sw:B term:B* arch:B perf:B ui:B off:B res:B math:B sec:A* reg:B writ:C mling:C* tool:C* vis:C hor:A* orch:B*
  Medium matches high closely on matched coding tasks while avoiding severe low-effort collapse; reserve high/xhigh for long runs.
- `xai/grok-4.6` | $3 | eff:high (rec def=medium,term=high) | overall:B(141) | sw:B term:A* arch:B perf:B ui:B off:B res:B math:B reg:B writ:B mling:B* tool:C* vis:B hor:B* orch:B*
  Medium stays near high on matched runs while xhigh adds minimal gain; avoid low effort due to steep accuracy loss.
- `anthropic/claude-opus-4-6` | $10 | eff:high (rec def=high,arch=max) | overall:B(141) | sw:C arch:B perf:C ui:C off:S res:B math:B reg:S writ:A mling:A* tool:C* vis:A hor:C* orch:C*
  Default untagged runs drop noticeably below max effort; use high for routine coding and max for deep planning.
- `meta/muse-spark-1.1` | $2 | eff:xhigh | overall:B(140) | sw:C arch:A* ui:C off:A res:A* math:B reg:A writ:B mling:A* tool:B* vis:B hor:C* orch:C*
- `zhipuai/glm-5.3-flash` | $0.19 | eff:max | open | overall:B(140) | sw:B arch:B perf:C ui:B off:C res:C* math:B sec:B* reg:B writ:B mling:B* tool:C* vis:B hor:C* orch:C* fg:A
- `thinkingmachines/inkling-2-small` | $0.47 | eff:xhigh | open 594B | overall:B(140) | sw:B term:C* arch:B ui:A off:C res:B* math:A reg:B writ:C mling:C* tool:C* vis:C hor:C* orch:C*
- `tencent/hy4` | $1.25 | eff:default | open | overall:B(140) | sw:B term:B* arch:B ui:C off:C res:C* sec:A* reg:C tool:B* orch:B*
- `minimax/MiniMax-M3.1-Flash` | $0.26 | eff:default | open | overall:B(139) | sw:B* ui:C* reg:C* tool:B* gui:C* fg:A
- `anthropic/claude-sonnet-5` | $4 | eff:high | overall:B(139) | sw:C term:S* arch:B* perf:B ui:C off:A res:C math:C reg:B writ:B mling:B* tool:B* vis:B hor:B* orch:B*
- `anthropic/claude-haiku-5-5` | $0.20 | eff:high | overall:B(139) | sw:B term:B* arch:C perf:B ui:C off:C res:C math:C reg:C writ:C mling:C* tool:C* vis:B* hor:B* orch:B* fg:A
- `mistral/mistral-5-nano` | $0.15 | eff:max | open 95B <=128GB | overall:C(137) | sw:B arch:B ui:B off:C res:B* sec:S* reg:C writ:C mling:C* vis:C fg:S
- `openai/gpt-6-luna` | $0.20 | eff:max | overall:C(137) | sw:C term:B* arch:C perf:B ui:B off:C res:B math:B sec:B* reg:C writ:C mling:C* tool:C* vis:C hor:C* orch:C* fg:A
- `mistral/mistral-large-4` | $1.05 | eff:high (rec def=high) | open 1.0T | overall:C(136) | sw:C arch:C perf:C* ui:B off:C res:C math:C sec:B* reg:C writ:C mling:C* tool:B* vis:C hor:C* orch:C*
  Evaluated primarily at high reasoning effort; lower-effort matched comparison data is unavailable.
- `xiaomi/mimo-v2.6-flash` | $0.18 | eff:default | open | overall:C(136) | sw:B arch:C* perf:C* ui:B* off:B* math:C reg:B writ:C mling:C* vis:C fg:S
- `alibaba/qwen4-35b-a3b` | $0.14 | eff:xhigh | open 35B <=64GB | overall:C(136) | sw:C arch:C ui:C* off:C res:C math:C reg:C fg:A
- `alibaba/qwen3.8-27b` | $0.79 | eff:xhigh | open 27B <=24GB | overall:C(135) | sw:B arch:C ui:B off:B* res:C math:C sec:B* reg:C writ:C mling:C* vis:C hor:C* orch:C*
- `google/gemini-3-flash-preview` | $1.12 | eff:minimal | overall:C(130) | sw:C arch:C perf:C ui:C off:B res:A math:C reg:B writ:B mling:B* tool:C* vis:C
- `thinkingmachines/inkling-2-mini` | $0.24 | eff:xhigh | open 26.4B <=24GB | overall:C(127) | sw:C arch:C ui:C* off:C res:C math:C reg:C writ:C mling:C* tool:C* vis:C hor:C* orch:C*

## 4. Coverage Gaps and Full Data

- **Currently uncalibrated axes (awaiting >= 5 active models on independent suites):** `code_review`, `long_context`
- **Interactive explorer, Pareto charts, and rubric:** https://primeradiant.com/model-capabilities/
- **Machine-readable JSON:** `capabilities.json` (all models) and `frontier.json` (cost-vs-capability coordinates).

## License and Attribution

Model Capabilities by Prime Radiant (https://primeradiant.com/model-capabilities/), licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Changes were made: values are aggregated, normalized, calibrated, and summarized.

Prime Radiant claims no ownership of third-party source data and licenses only its original synthesis. See https://primeradiant.com/model-capabilities/LICENSE.txt for scope and upstream notices.
