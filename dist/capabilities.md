# Model Capabilities Routing Guide (`2026-12`, updated 2026-12-10)

Compact cost-vs-capability guide for selecting models and delegating subtasks.
- **Price:** 3:1 blended paid API `$/1M` tokens `(3 * input + output) / 4`. Open-weights models without paid API pricing are omitted from cost Pareto ladders and still listed under Section 2 local-computer picks.
- **Index:** Derived Beta-IRT reporting scale `140 +/- 10` calibrated daily on the rolling 6-month active cohort (`+10` = 1 SD).
- **Tiers:** `S` top ~10% frontier (within 4 pts of scope ceiling), `A` 65-90%, `B` 30-65%, `C` bottom 30%; `*` marks thin/provisional evidence.
- **How to route:** Pick **Budget** (`<= $0.50`) for routine subtasks, **Value** (`$1-$4`) for high-quality daily work, or **Peak** (`$6-$16`) for hard reasoning and multi-file work. If your configured provider lacks the listed leader, pick from Other S-tier peers or Section 3.

## 1. Cost-vs-Capability Ladders by Task

### Overall frontier (`global`)
Pooled capability across all independent benchmark suites.
- **Pareto ladder:** `meta/muse-ember-1.1` ($0.14, A 146, max) -> `minimax/MiniMax-M4` ($1.38, A 148, default) -> `google/gemini-4-hydrogen` ($3, A 151, high) -> `google/gemini-4-neon` ($6, S 155, high) -> `anthropic/claude-fable-5-2` ($16, S 157, max)
- **Other S-tier:** `google/gemini-4-carbon` ($8, S 155, high), `anthropic/claude-opus-5-5` ($8, S 153, high), `openai/gpt-6.2-astra` ($16, S 153, max), `openai/gpt-6-astra` ($20, S 152, max)
- **Open weights:** `alibaba/qwen4-35b-a3b` ($0.14, B 139, default, open 35B <=64GB), `moonshotai/kimi-k3.1-pro` ($4, A 148, max, open)

### Software engineering (`software_eng`)
Implementation, debugging, refactoring, multi-file repo maintenance
- **Pareto ladder:** `meta/muse-ember-1.1` ($0.14, A 145, max) -> `minimax/MiniMax-M4` ($1.38, A* 148, default) -> `google/gemini-4-hydrogen` ($3, A 151, high) -> `anthropic/claude-sonnet-5-5` ($4, S 153, xhigh) -> `google/gemini-4-neon` ($6, S 155, high) -> `anthropic/claude-fable-5-2` ($16, S 158, max)
- **Other S-tier:** `anthropic/claude-opus-5-5` ($8, S 155, high), `google/gemini-4-carbon` ($8, S 155, high), `openai/gpt-6.2-astra` ($16, S 154, max), `openai/gpt-6-astra` ($20, S 153, max), `openai/gpt-6.2-sol` ($4, S 152, max)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B 140, max, open), `moonshotai/kimi-k3.1-pro` ($4, A 149, max, open)

### Terminal ops (`terminal_ops`)
CLI debugging, build/test loops, sysadmin, DevOps, incident RCA
- **Pareto ladder:** `meta/muse-ember-1.1` ($0.14, B* 145, max) -> `openai/gpt-6.1-terra` ($2, A 148, max) -> `anthropic/claude-sonnet-5-5` ($4, S 151, xhigh) -> `anthropic/claude-fable-5-2` ($16, S 152, max)
- **Other S-tier:** `anthropic/claude-opus-5-5` ($8, S 152, high), `google/gemini-4-carbon` ($8, S* 151, high), `openai/gpt-6.2-astra` ($16, S 151, max), `google/gemini-4-neon` ($6, S* 150, high)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B* 143, max, open), `moonshotai/kimi-k3.1-pro` ($4, A* 150, max, open)

### Architecture (`architecture`)
System design, specs, planning, multi-component tradeoffs
- **Pareto ladder:** `alibaba/qwen4-35b-a3b` ($0.14, B 138, default, open 35B <=64GB) -> `meta/muse-ember-1.0` ($0.20, B 143, max) -> `google/gemini-3.8-flash` ($1.50, A 147, high) -> `google/gemini-4-hydrogen` ($3, A 151, high) -> `openai/gpt-6.1-sol` ($4, S 152, max) -> `anthropic/claude-opus-5-5` ($8, S 153, high) -> `anthropic/claude-fable-5-2` ($16, S 155, max)
- **Other S-tier:** `openai/gpt-6.2-astra` ($16, S 154, max), `google/gemini-4-neon` ($6, S 153, high), `google/gemini-4-carbon` ($8, S 153, high), `openai/gpt-6-astra` ($20, S 153, max), `google/gemini-4-argon` ($8, S 151, high)
- **Open weights:** `alibaba/qwen4-35b-a3b` ($0.14, B 138, default, open 35B <=64GB), `moonshotai/kimi-k3.1-pro` ($4, A 147, max, open)

### Performance optimization (`perf_opt`)
Profiling, algorithmic and low-level optimization, ML R&D
- **Pareto ladder:** `anthropic/claude-haiku-5-5` ($0.20, B 141, high) -> `openai/gpt-6.1-terra` ($2, A 152, max) -> `openai/gpt-6.2-sol` ($4, S* 159, max)
- **Other S-tier:** `openai/gpt-6.2-astra` ($16, S 159, max), `openai/gpt-6-astra` ($20, S 156, max), `anthropic/claude-fable-5-2` ($16, S 156, max), `openai/gpt-6.1-sol` ($4, S 155, max)
- **Open weights:** `deepseek/deepseek-v4.1-flash-1017` ($0.26, B 139, max, open), `moonshotai/kimi-k3.1-pro` ($4, B 142, max, open)

### UI and visual (`ui_visual`)
Web/mobile aesthetics, layout polish, 3D/SVG/game/video code
- **Pareto ladder:** `meta/muse-ember-1.1` ($0.14, B* 143, max) -> `meta/muse-spark-1.3` ($1.06, A 147, max) -> `alibaba/qwen4-max` ($2.12, A* 152, xhigh) -> `anthropic/claude-sonnet-5-5` ($4, S 153, xhigh) -> `google/gemini-4-neon` ($6, S 155, high) -> `anthropic/claude-opus-5-5` ($8, S 156, high) -> `anthropic/claude-fable-5-2` ($16, S 161, max)
- **Other S-tier:** `openai/gpt-6-astra` ($20, S 155, max), `openai/gpt-6.2-astra` ($16, S* 154, max), `google/gemini-4-carbon` ($8, S 154, high)
- **Open weights:** `xiaomi/mimo-v2.6-flash` ($0.17, B* 142, none, open), `moonshotai/kimi-k3.1-pro` ($4, A 149, max, open)

### Office deliverables (`office_deliverables`)
Spreadsheets, slide decks, PDFs, memos, editing user-supplied prose
- **Pareto ladder:** `alibaba/qwen4-35b-a3b` ($0.14, B 140, default, open 35B <=64GB) -> `meta/muse-ember-1.0` ($0.20, A 144, max) -> `meta/muse-spark-1.3` ($1.06, A 146, max) -> `minimax/MiniMax-M4` ($1.38, A 147, default) -> `google/gemini-4-hydrogen` ($3, A 150, high) -> `google/gemini-4-neon` ($6, S 154, high) -> `anthropic/claude-opus-4-7` ($10, S* 155, high) -> `anthropic/claude-fable-5` ($20, S* 156, high)
- **Other S-tier:** `anthropic/claude-fable-5-2` ($16, S 155, max), `google/gemini-4-carbon` ($8, S 154, high), `anthropic/claude-opus-5-5` ($8, S 152, high), `anthropic/claude-fable-5-1` ($20, S 151, max), `google/gemini-4-argon` ($8, S 150, high)
- **Open weights:** `alibaba/qwen4-35b-a3b` ($0.14, B 140, default, open 35B <=64GB), `moonshotai/kimi-k3.1-pro` ($4, A 149, max, open)

### Research synthesis (`research_synthesis`)
Deep investigation, primary-source search, guidance and tutoring
- **Pareto ladder:** `alibaba/qwen4-35b-a3b` ($0.14, B* 137, default, open 35B <=64GB) -> `meta/muse-ember-1.0` ($0.20, B 143, max) -> `meta/muse-spark-1.3` ($1.06, A 148, max) -> `google/gemini-3.7-flash` ($1.50, A 150, high) -> `google/gemini-4-hydrogen` ($3, S 153, high) -> `google/gemini-4-neon` ($6, S 156, high) -> `anthropic/claude-fable-5-2` ($16, S 165, max)
- **Other S-tier:** `google/gemini-4-carbon` ($8, S 156, high), `openai/gpt-6.2-astra` ($16, S 154, max), `google/gemini-4-argon` ($8, S 154, high), `openai/gpt-6.1-sol` ($4, S 153, max), `openai/gpt-6-astra` ($20, S 153, max)
- **Open weights:** `alibaba/qwen4-35b-a3b` ($0.14, B* 137, default, open 35B <=64GB), `moonshotai/kimi-k3.1-pro` ($4, A* 148, max, open)

### Science and math (`science_math`)
Formal proofs (Lean), statistics, physics/bio, quantitative modeling
- **Pareto ladder:** `meta/muse-ember-1.0` ($0.20, B 139, max) -> `deepseek/deepseek-v4.1-flash-1017` ($0.26, B 143, max, open) -> `thinkingmachines/inkling-2-small` ($0.47, A 146, xhigh, open 594B) -> `openai/gpt-6.1-terra` ($2, A 150, max) -> `google/gemini-4-hydrogen` ($3, A 151, high) -> `openai/gpt-6.1-sol` ($4, S 153, max) -> `google/gemini-4-neon` ($6, S 156, high) -> `openai/gpt-6.2-astra` ($16, S 158, max)
- **Other S-tier:** `anthropic/claude-fable-5-2` ($16, S 156, max), `google/gemini-4-carbon` ($8, S 154, high), `openai/gpt-6-astra` ($20, S 153, max), `anthropic/claude-opus-5-5` ($8, S 153, high)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B 138, max, open), `thinkingmachines/inkling-2-small` ($0.47, A 146, xhigh, open 594B)

### Cybersecurity (`cybersecurity`)
Vulnerability discovery, patching, offensive and defensive security
- **Pareto ladder:** `openai/gpt-6-luna` ($0.20, A* 148, max) -> `deepseek/deepseek-v4.1-flash-1017` ($0.26, S* 151, max, open) -> `moonshotai/kimi-k3.1-pro` ($4, S* 156, max, open)
- **Other S-tier:** `tencent/hy4` ($1.25, S* 152, max, open)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B* 146, max, open), `moonshotai/kimi-k3.1-pro` ($4, S* 156, max, open)

### Regulated domains (`regulated_domains`)
Legal, finance/tax, clinical/healthcare (sub-specialties noted in prose)
- **Pareto ladder:** `alibaba/qwen4-35b-a3b` ($0.14, B 138, default, open 35B <=64GB) -> `meta/muse-ember-1.0` ($0.20, B 141, max) -> `xiaomi/mimo-v2.5-pro` ($0.81, B 144, default, open) -> `meta/muse-spark-1.2` ($1.06, S 152, xhigh) -> `google/gemini-4-neon` ($6, S 154, high) -> `anthropic/claude-fable-5-2` ($16, S 156, max)
- **Other S-tier:** `google/gemini-4-carbon` ($8, S 155, high), `anthropic/claude-opus-4-7` ($10, S* 154, high), `anthropic/claude-opus-5-5` ($8, S 153, high), `anthropic/claude-opus-4-6` ($10, S* 153, high), `anthropic/claude-fable-5` ($20, S 152, high)
- **Open weights:** `alibaba/qwen4-35b-a3b` ($0.14, B 138, default, open 35B <=64GB), `moonshotai/kimi-k3.1-pro` ($4, A 147, max, open)

### Writing and creative (`writing_creative`)
Clear prose, creative fiction, ideation, brainstorming, roleplay
- **Pareto ladder:** `zhipuai/glm-5.3-flash` ($0.19, B 141, max, open) -> `xiaomi/mimo-v2.6-pro` ($0.54, B 143, none, open) -> `meta/muse-spark-1.3` ($1.06, A 146, max) -> `google/gemini-3.8-flash` ($1.50, A 148, high) -> `google/gemini-4-neon` ($6, S* 151, high) -> `google/gemini-4-carbon` ($8, S* 154, high)
- **Other S-tier:** `google/gemini-4-argon` ($8, S* 153, high), `anthropic/claude-opus-5-5` ($8, S* 153, high), `anthropic/claude-fable-5-2` ($16, S* 153, max), `anthropic/claude-fable-5` ($20, S* 151, high), `anthropic/claude-opus-4-6` ($10, S 150, high)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B 141, max, open), `moonshotai/kimi-k3` ($6, A 145, max, open)

### Multilingual (`multilingual`)
Translation, non-English fluency and cross-lingual reliability
- **Pareto ladder:** `zhipuai/glm-5.3-flash` ($0.19, B* 143, max, open) -> `meta/muse-spark-1.3` ($1.06, A* 148, max) -> `google/gemini-4-neon` ($6, S* 153, high) -> `google/gemini-4-carbon` ($8, S* 155, high)
- **Other S-tier:** `google/gemini-4-argon` ($8, S* 154, high), `meta/muse-wonder-1.0` ($8, S* 151, max), `anthropic/claude-fable-5-2` ($16, S* 150, max)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B* 143, max, open), `moonshotai/kimi-k3` ($6, A* 146, max, open)

### Tool use (`tool_use`)
Schema fidelity, parallel tool calling, stateful SaaS/MCP workflows
- **Pareto ladder:** `meta/muse-ember-1.1` ($0.14, B* 134, max) -> `deepseek/deepseek-v4.1-flash-1017` ($0.26, S* 155, max, open) -> `anthropic/claude-fable-5-2` ($16, S* 158, max)
- **Other S-tier:** `thinkingmachines/inkling-2-small` ($0.47, S* 155, xhigh, open 594B), `google/gemini-4-carbon` ($8, S* 152, high), `google/gemini-4-neon` ($6, S* 152, high)

### Computer use (`computer_use`)
GUI, browser, desktop, and mobile control and screen grounding
- **Pareto ladder:** `minimax/MiniMax-M3.1-Flash` ($0.26, C* 140, default, open) -> `meta/muse-spark-1.3` ($1.06, A* 148, max) -> `anthropic/claude-opus-5` ($10, S* 149, max)

### Vision and docs (`vision_docs`)
Accurate reading of screenshots, UI diffs, charts, schematics, dense PDFs
- **Pareto ladder:** `anthropic/claude-haiku-5-5` ($0.20, B* 144, high) -> `meta/muse-spark-1.3` ($1.06, A 146, max) -> `google/gemini-3.8-flash` ($1.50, A 148, high) -> `openai/gpt-6.2-sol` ($4, S* 155, max) -> `openai/gpt-6.2-astra` ($16, S* 157, max)
- **Other S-tier:** `google/gemini-4-carbon` ($8, S* 156, high), `google/gemini-4-argon` ($8, S* 154, high), `anthropic/claude-fable-5` ($20, S* 154, high)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B 141, max, open), `moonshotai/kimi-k3` ($6, B* 142, max, open)

### Long horizon (`long_horizon`)
Multi-hour / 100-500+ turn serial execution, compaction and file-backed state survival, low late-horizon collapse
- **Pareto ladder:** `meta/muse-ember-1.0` ($0.20, B* 142, max) -> `deepseek/deepseek-v4.1-flash-1017` ($0.26, A* 147, max, open) -> `google/gemini-4-hydrogen` ($3, A* 155, high) -> `google/gemini-4-neon` ($6, S* 161, high) -> `google/gemini-4-carbon` ($8, S* 161, high)
- **Other S-tier:** `anthropic/claude-fable-5-2` ($16, S* 161, max), `google/gemini-4-argon` ($8, S* 158, high)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B* 135, max, open), `deepseek/deepseek-v4.1-flash-1017` ($0.26, A* 147, max, open)

### Orchestration (`orchestration`)
Decomposing work, delegating cleanly to subagents, knowing when to clarify or escalate
- **Pareto ladder:** `meta/muse-ember-1.1` ($0.14, B* 142, max) -> `minimax/MiniMax-M4` ($1.38, A 150, default) -> `google/gemini-4-hydrogen` ($3, S 154, high) -> `google/gemini-4-neon` ($6, S 156, high) -> `anthropic/claude-fable-5-2` ($16, S 160, max)
- **Other S-tier:** `google/gemini-4-carbon` ($8, S 156, high), `anthropic/claude-sonnet-5-5` ($4, S 154, xhigh), `anthropic/claude-fable-5-1` ($20, S 153, max)
- **Open weights:** `alibaba/qwen4-35b-a3b` ($0.14, B* 136, default, open 35B <=64GB), `tencent/hy4` ($1.25, A* 145, max, open)

### Fast bulk and triage (`fast_grunt`)
Cheap, low-latency triage, extraction, classification, and bulk subtasks (<= $0.30/1M with B+ overall floor).
- **Top picks:** `meta/muse-ember-1.1` ($0.14, overall A 146, max), `meta/muse-ember-1.0` ($0.20, overall A 144, max), `alibaba/qwen3.8-flash-next` ($0.28, overall B 144, default), `deepseek/deepseek-v4.1-flash-1017` ($0.26, overall B 143, max), `zhipuai/glm-5.3-flash` ($0.19, overall B 141, max), `minimax/MiniMax-M3.1-Flash` ($0.26, overall B 140, default)

## 2. Open-Weights and Local-Computer Picks

- **Hosted / cluster open weights (Overall Pareto):** `alibaba/qwen4-35b-a3b` ($0.14, B 139, open 35B <=64GB) -> `zhipuai/glm-5.3-flash` ($0.19, B 141, open) -> `alibaba/qwen3.8-flash-next` ($0.28, B 144, open 125B <=128GB) -> `moonshotai/kimi-k3.1-pro` ($4, A 148, open)
- **Local computer Desktop `<= 128 GB` RAM (`<= 150B` at Q4):** `alibaba/qwen3.8-flash-next` (open 125B <=128GB, $0.28 hosted, overall B 144), `alibaba/qwen4-35b-a3b` (open 35B <=64GB, $0.14 hosted, overall B 139), `alibaba/qwen3.8-27b` (open 27B <=24GB, $0.80 hosted, overall C 136)
- **Local computer Workstation `<= 64 GB` RAM (`<= 80B` at Q4):** `alibaba/qwen4-35b-a3b` (open 35B <=64GB, $0.14 hosted, overall B 139), `alibaba/qwen3.8-27b` (open 27B <=24GB, $0.80 hosted, overall C 136), `thinkingmachines/inkling-2-mini` (open 26.4B <=24GB, $0.24 hosted, overall C 129)
- **Local computer Laptop / 24 GB GPU (`<= 32B` at Q4):** `alibaba/qwen3.8-27b` (open 27B <=24GB, $0.80 hosted, overall C 136), `thinkingmachines/inkling-2-mini` (open 26.4B <=24GB, $0.24 hosted, overall C 129), `alibaba/qwen3.6-27b` (open 27B <=24GB, $1.35 hosted, overall C 126)

## 3. Active Model Quick Reference

- `anthropic/claude-fable-5-2` | $16 | eff:max | overall:S(157) | sw:S term:S arch:S perf:S ui:S off:S res:S math:S reg:S writ:S* mling:S* tool:S* vis:A hor:S* orch:S
- `google/gemini-4-neon` | $6 | eff:high | overall:S(155) | sw:S term:S* arch:S perf:A ui:S off:S res:S math:S reg:S writ:S* mling:S* tool:S* hor:S* orch:S
  Low and medium tied on both ARC-AGI puzzle sets; high scored lower on both. These comparisons cover puzzles only.
- `google/gemini-4-carbon` | $8 | eff:high | overall:S(155) | sw:S term:S* arch:S perf:A ui:S off:S res:S math:S reg:S writ:S* mling:S* tool:S* vis:S* hor:S* orch:S
  Medium beat both low and high on ARC-AGI-1 and ARC-AGI-2. The terminal benchmark used high without a matched medium run.
- `anthropic/claude-opus-5-5` | $8 | eff:high | overall:S(153) | sw:S term:S arch:S perf:A ui:S off:S res:A math:S sec:C* reg:S writ:S* mling:A* tool:A* vis:A hor:B* orch:A
- `openai/gpt-6.2-astra` | $16 | eff:max (rec def=medium,arch=high,term=high) | overall:S(153) | sw:S term:S arch:S perf:S ui:S* off:A res:S math:S sec:B* reg:A writ:A mling:B* tool:A* vis:S* hor:A* orch:A
  Medium captures nearly all of high/xhigh quality at much lower token spend; step up to high for architecture and tough shell tasks.
- `openai/gpt-6-astra` | $20 | eff:max (rec def=medium,arch=high) | overall:S(152) | sw:S term:A arch:S perf:S ui:S off:A res:S math:S sec:C* reg:A writ:B mling:B* tool:A* vis:B hor:A* orch:A
  Medium delivers nearly identical quality to high/xhigh/max across matched evals; low drops noticeably and none degrades sharply.
- `google/gemini-4-argon` | $8 | eff:high | overall:A(151) | sw:A term:A* arch:S perf:A ui:A off:S res:S math:A reg:S writ:S* mling:S* tool:A* vis:S* hor:S* orch:A
  Medium and high tied on ARC-AGI-1. On ARC-AGI-2, high improved on medium, though the larger gain came from moving from low to medium.
- `google/gemini-4-hydrogen` | $3 | eff:high | overall:A(151) | sw:A term:A* arch:A perf:B* ui:A off:A res:S math:A reg:A writ:A mling:A* tool:A* hor:A* orch:S
  On ARC-AGI-2, moving from low to medium gave the largest gain. High and xhigh each added less; high and xhigh tied on ARC-AGI-1.
- `anthropic/claude-fable-5-1` | $20 | eff:max (rec def=medium,math=high,sw=high) | overall:A(151) | sw:A term:A arch:A perf:A ui:A off:S res:A math:A sec:C* reg:A writ:A mling:A* tool:A* vis:A hor:A* orch:S
  Medium stays close to high with minimal quality loss, whereas low drops sharply; xhigh/max add only tiny marginal gains.
- `openai/gpt-6.1-sol` | $4 | eff:max (rec def=medium,sw=high,term=high) | overall:A(151) | sw:A term:A* arch:S perf:S ui:A off:A res:S math:S reg:A writ:B mling:B* tool:A* vis:A hor:B* orch:A
  Medium hits a strong cost/quality balance; stepping up to high yields meaningful gains on harder coding, whereas xhigh/max add little.
- `anthropic/claude-sonnet-5-5` | $4 | eff:xhigh | overall:A(151) | sw:S term:S arch:A perf:A ui:S off:A res:A math:A reg:A writ:B mling:B* tool:A* vis:B hor:A* orch:S
- `openai/gpt-6.2-sol` | $4 | eff:max | overall:A(150) | sw:S term:A* arch:A perf:S* ui:A* off:A res:A math:A sec:B* reg:A writ:B mling:B* tool:B* vis:S* hor:A* orch:A
- `anthropic/claude-opus-5` | $10 | eff:max | overall:A(148) | sw:A term:A arch:A perf:A ui:A off:A res:A math:A reg:A writ:A mling:A* tool:B gui:S* vis:A hor:A* orch:B
- `minimax/MiniMax-M4` | $1.38 | eff:default | overall:A(148) | sw:A* arch:A off:A res:A* reg:A tool:B* orch:A fg:A
- `anthropic/claude-fable-5` | $20 | eff:high | overall:A(148) | sw:A term:B arch:A perf:A ui:B off:S* res:A math:A reg:S writ:S* mling:A* tool:B vis:S* hor:B* orch:A
- `moonshotai/kimi-k3.1-pro` | $4 | eff:max (rec def=max,term=max) | open | overall:A(148) | sw:A term:A* arch:A perf:B ui:A off:A res:A* math:A sec:S* reg:A writ:B mling:B* tool:B* hor:B* orch:B
  Configured for max always-on reasoning in OpenRouter; keeps terminal agent token usage relatively lean compared to peers.
- `openai/gpt-6.1-terra` | $2 | eff:max | overall:A(148) | sw:A term:A arch:A perf:A ui:A* off:B res:A math:A reg:A writ:B mling:B* tool:A* vis:B hor:A* orch:A
- `alibaba/qwen4-max` | $2.12 | eff:xhigh (rec def=high,math=xhigh,sw=xhigh) | overall:A(147) | sw:A term:B* arch:A perf:A* ui:A* off:A res:A math:B reg:A tool:B* hor:A* orch:A
  High serves as the default practical ceiling; step up to xhigh only when extra reasoning tokens justify gains on hard coding or math.
- `meta/muse-wonder-1.0` | $8 | eff:max | overall:A(147) | sw:A term:A* arch:A perf:A ui:A off:A res:A* math:A reg:A writ:A mling:S* tool:C* vis:B* hor:A* orch:B*
- `openai/gpt-5.6-sol` | $11.2 | eff:xhigh (rec def=medium,arch=high,sw=high,term=xhigh) | overall:A(146) | sw:A term:B arch:A perf:A ui:B off:A* res:A math:A reg:A writ:A mling:A* tool:B* gui:B* vis:A orch:B*
  Raising effort from medium to high/xhigh produces large accuracy gains on hard tasks, whereas low degrades performance steeply.
- `meta/muse-ember-1.1` | $0.14 | eff:max | overall:A(146) | sw:A term:B* ui:B* tool:B* orch:B* fg:S
- `zhipuai/glm-5.4` | $1.94 | eff:max (rec def=high,sw=max) | overall:A(145) | sw:A term:B* arch:A ui:A off:A res:B math:C reg:A tool:C* orch:B*
  Defaults to max reasoning on Frontier evals, cutting agent token burn in half compared to GLM-5.3; try high first to trim spend.
- `meta/muse-spark-1.3` | $1.06 | eff:max (rec def=medium,sw=high,ui=high) | overall:A(145) | sw:A term:C* arch:B perf:B ui:A off:A res:A math:B sec:B* reg:A writ:A mling:A* tool:C* gui:A* vis:A hor:C* orch:C*
  OpenRouter defaults to medium; max effort trails marginally over xhigh on matched items while burning heavy agent token volume.
- `alibaba/qwen3.8-max` | $3 | eff:xhigh (rec def=xhigh) | overall:A(145) | sw:B arch:B* ui:A off:A* res:B math:B reg:A writ:A mling:A* tool:A* vis:A hor:B* orch:B*
  Evaluated primarily at xhigh reasoning; matched lower-effort comparison data is sparse, so keep xhigh for demanding research or math.
- `meta/muse-ember-1.0` | $0.20 | eff:max | overall:A(144) | sw:B term:B arch:B ui:B off:A res:B math:B reg:B hor:B* orch:B* fg:S
- `google/gemini-3.8-flash` | $1.50 | eff:high | overall:A(144) | sw:B term:C arch:A perf:B ui:B off:B res:A math:A sec:C* reg:B writ:A mling:A* tool:B* vis:A hor:B* orch:B*
  High beat the medium default on both ARC-AGI puzzle sets. The gain was larger on ARC-AGI-2, where low also trailed medium.
- `alibaba/qwen3.8-flash-next` | $0.28 | eff:default | open 125B <=128GB | overall:B(144) | sw:B* ui:B* fg:S
- `google/gemini-3.7-flash` | $1.50 | eff:high | overall:B(143) | sw:B term:C* arch:A perf:C ui:B off:B res:A math:A reg:A writ:A mling:A* tool:B* vis:A hor:B* orch:A*
- `anthropic/claude-opus-4-7` | $10 | eff:high | overall:B(143) | sw:B arch:B perf:B ui:C off:S* res:B math:B reg:S* writ:A mling:A* tool:B* gui:C* vis:A hor:C* orch:C*
- `moonshotai/kimi-k3` | $6 | eff:max | open | overall:B(143) | sw:A term:B* arch:C perf:B ui:A off:C res:B math:B sec:B* reg:C writ:A mling:A* tool:B* vis:B* hor:C* orch:C*
- `deepseek/deepseek-v4.1-flash-1017` | $0.26 | eff:max (rec def=high,arch=max) | open | overall:B(143) | sw:B term:B* arch:B perf:B ui:B off:B res:B math:B sec:S* reg:B tool:S* hor:A* orch:B* fg:S
  Never turn reasoning off (none collapses catastrophically); high provides solid accuracy with max adding modest gains on hard tasks.
- `xai/grok-4.7` | $3 | eff:xhigh (rec def=medium,hor=high,sw=high) | overall:B(142) | sw:A term:B arch:B perf:B ui:B off:A res:B math:C sec:A* reg:B writ:C mling:C* tool:C* vis:C hor:A* orch:B*
  Medium matches high closely on matched coding tasks while avoiding severe low-effort collapse; reserve high/xhigh for long runs.
- `xiaomi/mimo-v2.6-pro` | $0.54 | eff:none | open | overall:B(142) | sw:B term:B* arch:B perf:C* ui:B off:B res:B* math:A sec:A* reg:B writ:B mling:B* tool:C* vis:C hor:B* orch:C*
- `xai/grok-4.6` | $3 | eff:high (rec def=medium,term=high) | overall:B(142) | sw:B term:B arch:B perf:B ui:B off:A res:B math:B reg:B writ:B mling:B* tool:C* vis:B hor:B* orch:B*
  Medium stays near high on matched runs while xhigh adds minimal gain; avoid low effort due to steep accuracy loss.
- `meta/muse-spark-1.2` | $1.06 | eff:xhigh | overall:B(142) | sw:C arch:A* perf:C* ui:B off:B* res:A math:B reg:S writ:B mling:A* tool:B* gui:C* vis:B hor:C* orch:C*
- `tencent/hy4` | $1.25 | eff:max | open | overall:B(141) | sw:B term:B* arch:B ui:C off:B res:B* sec:S* reg:B tool:B* orch:A*
- `zhipuai/glm-5.3-flash` | $0.19 | eff:max | open | overall:B(141) | sw:B term:B* arch:B perf:C ui:B off:B res:B* math:B sec:B* reg:B writ:B mling:B* tool:C* vis:B hor:B* orch:B* fg:A
- `anthropic/claude-opus-4-6` | $10 | eff:high (rec def=high,arch=max) | overall:B(141) | sw:C arch:A* perf:C ui:C off:A* res:B math:C reg:S* writ:S mling:A* tool:C* vis:A hor:C* orch:C*
  Default untagged runs drop noticeably below max effort; use high for routine coding and max for deep planning.
- `minimax/MiniMax-M3.1-Flash` | $0.26 | eff:default | open | overall:B(140) | sw:B arch:B ui:B* off:B res:B* reg:B tool:B* gui:C* fg:A
- `anthropic/claude-haiku-5-5` | $0.20 | eff:high | overall:B(140) | sw:B term:B arch:C perf:B ui:B off:C res:C math:C reg:C writ:C mling:C* tool:C* vis:B* hor:B* orch:C*
- `thinkingmachines/inkling-2-small` | $0.47 | eff:xhigh | open 594B | overall:B(139) | sw:B term:C* arch:B ui:B* off:B res:B* math:A reg:B writ:C mling:C* tool:S* vis:C hor:C* orch:C* fg:S
- `alibaba/qwen4-35b-a3b` | $0.14 | eff:default | open 35B <=64GB | overall:B(139) | sw:C arch:B ui:C* off:B res:B* reg:B orch:B* fg:S
- `openai/gpt-6-luna` | $0.20 | eff:max | overall:C(138) | sw:B term:C arch:C perf:B ui:B off:C res:B math:B sec:A* reg:C writ:C mling:C* tool:C* vis:C hor:C* orch:C* fg:A
- `mistral/mistral-large-4` | $1.05 | eff:high (rec def=high) | open 1.0T | overall:C(138) | sw:B term:B* arch:C perf:C* ui:B off:C res:C math:C sec:A* reg:C writ:C mling:C* tool:A* vis:C hor:C* orch:B* fg:A
  Evaluated primarily at high reasoning effort; lower-effort matched comparison data is unavailable.
- `xiaomi/mimo-v2.6-flash` | $0.18 | eff:none | open | overall:C(137) | sw:B term:C* arch:B perf:C* ui:B* off:B res:C* math:C reg:C writ:C mling:C* vis:C fg:S
- `xiaomi/mimo-v2.5-pro` | $0.81 | eff:default | open | overall:C(137) | sw:C arch:B* perf:C* ui:C off:B* math:C reg:B writ:B mling:B*
- `alibaba/qwen3.8-27b` | $0.80 | eff:xhigh | open 27B <=24GB | overall:C(136) | sw:B arch:C ui:B off:C res:C math:C sec:B* reg:C writ:C mling:C* vis:C hor:C* orch:C*
- `thinkingmachines/inkling-2-mini` | $0.24 | eff:xhigh | open 26.4B <=24GB | overall:C(129) | sw:C term:C* arch:C ui:C* off:C res:C math:C reg:C writ:C mling:C* tool:C* vis:C hor:C* orch:C*

## 4. Coverage Gaps and Full Data

- **Currently uncalibrated axes (awaiting >= 5 active models on independent suites):** `code_review`, `long_context`
- **Interactive explorer, Pareto charts, and rubric:** https://primeradiant.com/model-capabilities/
- **Machine-readable JSON:** `capabilities.json` (all models) and `frontier.json` (cost-vs-capability coordinates).
