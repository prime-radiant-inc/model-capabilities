# Model Capabilities Routing Guide (`2026-12`, updated 2026-12-09)

Compact cost-vs-capability guide for selecting models and delegating subtasks.
- **Price:** 3:1 blended `$/1M` tokens `(3 * input + output) / 4` (`free` = verified `$0` / local).
- **Index:** Derived Beta-IRT reporting scale `140 +/- 10` calibrated daily on the rolling 6-month active cohort (`+10` = 1 SD).
- **Tiers:** `S` top ~10% frontier (within 4 pts of scope ceiling), `A` 65-90%, `B` 30-65%, `C` bottom 30%; `*` marks thin/provisional evidence.
- **How to route:** Pick **Budget** (`<= $0.50`) for routine subtasks, **Value** (`$1-$4`) for high-quality daily work, or **Peak** (`$6-$16`) for hard reasoning and multi-file work. If your configured provider lacks the listed leader, pick from Other S-tier peers or Section 3.

## 1. Cost-vs-Capability Ladders by Task

### Overall frontier (`global`)
Pooled capability across all independent benchmark suites.
- **Pareto ladder:** `alibaba/qwen4-35b-a3b` ($0.14, B 139, default, open 35B <=64GB) -> `meta/muse-ember-1.0` ($0.20, A 144, max) -> `minimax/MiniMax-M4` ($1.38, A 149, default) -> `google/gemini-4-hydrogen` ($3, A 152, xhigh) -> `openai/gpt-6.2-sol` ($4, S 153, max) -> `google/gemini-4-neon` ($6, S 157, xhigh) -> `anthropic/claude-fable-5-2` ($16, S 159, max)
- **Other S-tier:** `openai/gpt-6.2-astra` ($16, S 156, max), `google/gemini-4-carbon` ($8, S 155, high), `anthropic/claude-opus-5-5` ($8, S 154, max), `openai/gpt-6-astra` ($20, S 154, max)
- **Open weights:** `alibaba/qwen4-35b-a3b` ($0.14, B 139, default, open 35B <=64GB), `moonshotai/kimi-k3.1-pro` ($4, A 149, max, open)

### Software engineering (`software_eng`)
Implementation, debugging, refactoring, multi-file repo maintenance
- **Pareto ladder:** `anthropic/claude-haiku-5-5` ($0.20, A 147, max) -> `minimax/MiniMax-M4` ($1.38, A* 149, default) -> `openai/gpt-6.1-terra` ($2, A 151, max) -> `google/gemini-4-hydrogen` ($3, A 152, xhigh) -> `openai/gpt-6.2-sol` ($4, S 155, max) -> `anthropic/claude-opus-5-5` ($8, S 156, max) -> `anthropic/claude-fable-5-2` ($16, S 160, max)
- **Other S-tier:** `openai/gpt-6.2-astra` ($16, S 156, max), `google/gemini-4-carbon` ($8, S 156, high), `google/gemini-4-neon` ($6, S 156, xhigh), `anthropic/claude-sonnet-5-5` ($4, S 155, max), `openai/gpt-6-astra` ($20, S 154, max)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B 139, max, open), `moonshotai/kimi-k3.1-pro` ($4, A 151, max, open)

### Terminal ops (`terminal_ops`)
CLI debugging, build/test loops, sysadmin, DevOps, incident RCA
- **Pareto ladder:** `anthropic/claude-haiku-5-5` ($0.20, B* 143, max) -> `openai/gpt-6.1-terra` ($2, A* 147, max) -> `anthropic/claude-sonnet-5-5` ($4, S* 151, max) -> `anthropic/claude-opus-5-5` ($8, S* 152, max)
- **Other S-tier:** `anthropic/claude-fable-5-2` ($16, S* 152, max), `google/gemini-4-carbon` ($8, S* 151, high), `openai/gpt-6.2-astra` ($16, S* 150, max)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B* 142, max, open), `moonshotai/kimi-k3.1-pro` ($4, A* 150, max, open)

### Architecture (`architecture`)
System design, specs, planning, multi-component tradeoffs
- **Pareto ladder:** `alibaba/qwen4-35b-a3b` ($0.14, B 138, default, open 35B <=64GB) -> `meta/muse-ember-1.0` ($0.20, B 143, max) -> `minimax/MiniMax-M4` ($1.38, A 147, default) -> `google/gemini-4-hydrogen` ($3, S 152, xhigh) -> `anthropic/claude-fable-5-2` ($16, S 156, max)
- **Other S-tier:** `openai/gpt-6.2-astra` ($16, S 155, max), `google/gemini-4-neon` ($6, S 153, xhigh), `openai/gpt-6-astra` ($20, S 153, max), `google/gemini-4-carbon` ($8, S 153, high), `anthropic/claude-opus-5-5` ($8, S 152, max)
- **Open weights:** `alibaba/qwen4-35b-a3b` ($0.14, B 138, default, open 35B <=64GB), `moonshotai/kimi-k3.1-pro` ($4, A 148, max, open)

### Performance optimization (`perf_opt`)
Profiling, algorithmic and low-level optimization, ML R&D
- **Pareto ladder:** `anthropic/claude-haiku-5-5` ($0.20, B 141, max) -> `openai/gpt-6.1-terra` ($2, A 152, max) -> `openai/gpt-6.2-sol` ($4, S* 160, max)
- **Other S-tier:** `openai/gpt-6.2-astra` ($16, S 159, max), `openai/gpt-6-astra` ($20, S 156, max), `anthropic/claude-fable-5-2` ($16, S 156, max), `openai/gpt-6.1-sol` ($4, S 155, max)
- **Open weights:** `deepseek/deepseek-v4.1-flash-1017` ($0.26, B 140, max, open), `moonshotai/kimi-k3.1-pro` ($4, B 142, max, open)

### UI and visual (`ui_visual`)
Web/mobile aesthetics, layout polish, 3D/SVG/game/video code
- **Pareto ladder:** `meta/muse-ember-1.0` ($0.20, A 147, max) -> `google/gemini-4-hydrogen` ($3, A 149, xhigh) -> `anthropic/claude-sonnet-5-5` ($4, S 153, max) -> `google/gemini-4-neon` ($6, S 155, xhigh) -> `anthropic/claude-fable-5-2` ($16, S 161, max)
- **Other S-tier:** `openai/gpt-6-astra` ($20, S* 156, max), `anthropic/claude-opus-5-5` ($8, S 155, max), `google/gemini-4-carbon` ($8, S 154, high)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B 140, max, open), `moonshotai/kimi-k3.1-pro` ($4, A 149, max, open)

### Office deliverables (`office_deliverables`)
Spreadsheets, slide decks, PDFs, memos, editing user-supplied prose
- **Pareto ladder:** `alibaba/qwen4-35b-a3b` ($0.14, B 141, default, open 35B <=64GB) -> `meta/muse-ember-1.0` ($0.20, A 144, max) -> `minimax/MiniMax-M4` ($1.38, A 148, default) -> `google/gemini-4-hydrogen` ($3, A 151, xhigh) -> `google/gemini-4-neon` ($6, S 155, xhigh) -> `anthropic/claude-fable-5-2` ($16, S 159, max)
- **Other S-tier:** `anthropic/claude-fable-5-1` ($20, S 154, max), `google/gemini-4-carbon` ($8, S 153, high), `openai/gpt-6.2-astra` ($16, S 153, max), `anthropic/claude-opus-5-5` ($8, S 152, max)
- **Open weights:** `alibaba/qwen4-35b-a3b` ($0.14, B 141, default, open 35B <=64GB), `moonshotai/kimi-k3.1-pro` ($4, A 149, max, open)

### Research synthesis (`research_synthesis`)
Deep investigation, primary-source search, guidance and tutoring
- **Pareto ladder:** `alibaba/qwen4-35b-a3b` ($0.14, B* 137, default, open 35B <=64GB) -> `meta/muse-ember-1.0` ($0.20, B 143, max) -> `meta/muse-spark-1.3` ($1.06, A 148, max) -> `google/gemini-4-hydrogen` ($3, S 154, xhigh) -> `google/gemini-4-neon` ($6, S 158, xhigh) -> `anthropic/claude-fable-5-2` ($16, S* 165, max)
- **Other S-tier:** `google/gemini-4-carbon` ($8, S 157, high), `google/gemini-4-argon` ($8, S 155, high), `anthropic/claude-opus-5-5` ($8, S 154, max)
- **Open weights:** `alibaba/qwen4-35b-a3b` ($0.14, B* 137, default, open 35B <=64GB), `moonshotai/kimi-k3.1-pro` ($4, A* 148, max, open)

### Science and math (`science_math`)
Formal proofs (Lean), statistics, physics/bio, quantitative modeling
- **Pareto ladder:** `anthropic/claude-haiku-5-5` ($0.20, B 138, max) -> `deepseek/deepseek-v4.1-flash-1017` ($0.26, B 142, max, open) -> `xiaomi/mimo-v2.6-pro` ($0.54, A 145, none, open) -> `openai/gpt-6.1-terra` ($2, A 150, max) -> `openai/gpt-6.1-sol` ($4, S 153, max) -> `google/gemini-4-neon` ($6, S 156, xhigh) -> `openai/gpt-6.2-astra` ($16, S 159, max)
- **Other S-tier:** `anthropic/claude-fable-5-2` ($16, S 156, max), `openai/gpt-6-astra` ($20, S 153, max), `google/gemini-4-carbon` ($8, S 153, high)
- **Open weights:** `deepseek/deepseek-v4.1-flash-1017` ($0.26, B 142, max, open), `moonshotai/kimi-k3.1-pro` ($4, A 146, max, open)

### Cybersecurity (`cybersecurity`)
Vulnerability discovery, patching, offensive and defensive security
- **Pareto ladder:** `openai/gpt-6-luna` ($0.20, A* 148, max) -> `deepseek/deepseek-v4.1-flash-1017` ($0.26, S* 151, max, open) -> `moonshotai/kimi-k3.1-pro` ($4, S* 156, max, open)
- **Other S-tier:** `tencent/hy4` ($1.25, S* 152, max, open)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B* 146, max, open), `moonshotai/kimi-k3.1-pro` ($4, S* 156, max, open)

### Regulated domains (`regulated_domains`)
Legal, finance/tax, clinical/healthcare (sub-specialties noted in prose)
- **Pareto ladder:** `alibaba/qwen4-35b-a3b` ($0.14, B 138, default, open 35B <=64GB) -> `meta/muse-ember-1.0` ($0.20, B 142, max) -> `meta/muse-spark-1.3` ($1.06, A 145, max) -> `minimax/MiniMax-M4` ($1.38, A 147, default) -> `google/gemini-4-hydrogen` ($3, A 152, xhigh) -> `google/gemini-4-neon` ($6, S 157, xhigh) -> `anthropic/claude-fable-5-2` ($16, S* 159, max)
- **Other S-tier:** `google/gemini-4-carbon` ($8, S 155, high), `openai/gpt-6.2-astra` ($16, S 154, max), `anthropic/claude-opus-5-5` ($8, S 154, max)
- **Open weights:** `alibaba/qwen4-35b-a3b` ($0.14, B 138, default, open 35B <=64GB), `moonshotai/kimi-k3.1-pro` ($4, A 148, max, open)

### Vision and docs (`vision_docs`)
Accurate reading of screenshots, UI diffs, charts, schematics, dense PDFs
- **Pareto ladder:** `anthropic/claude-haiku-5-5` ($0.20, B* 135, max) -> `google/gemini-3.8-flash` ($1.50, B* 140, high) -> `openai/gpt-6.1-terra` ($2, A* 143, max) -> `openai/gpt-6.2-sol` ($4, S* 156, max) -> `openai/gpt-6.2-astra` ($16, S* 159, max)
- **Other S-tier:** `google/gemini-4-carbon` ($8, S* 157, high)

### Long horizon (`long_horizon`)
Multi-hour / 100-500+ turn serial execution, compaction and file-backed state survival, low late-horizon collapse
- **Pareto ladder:** `meta/muse-ember-1.0` ($0.20, B* 142, max) -> `deepseek/deepseek-v4.1-flash-1017` ($0.26, A* 147, max, open) -> `google/gemini-4-hydrogen` ($3, A* 154, xhigh) -> `google/gemini-4-neon` ($6, S* 161, xhigh) -> `anthropic/claude-fable-5-2` ($16, S* 162, max)
- **Other S-tier:** `google/gemini-4-carbon` ($8, S* 159, high), `google/gemini-4-argon` ($8, S* 157, high)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B* 135, max, open), `deepseek/deepseek-v4.1-flash-1017` ($0.26, A* 147, max, open)

### Orchestration (`orchestration`)
Decomposing work, delegating cleanly to subagents, knowing when to clarify or escalate
- **Pareto ladder:** `meta/muse-ember-1.0` ($0.20, B* 143, max) -> `deepseek/deepseek-v4.1-flash-1017` ($0.26, A* 147, max, open) -> `google/gemini-4-hydrogen` ($3, A* 155, xhigh) -> `google/gemini-4-neon` ($6, S* 160, xhigh) -> `google/gemini-4-carbon` ($8, S* 162, high)
- **Other S-tier:** `google/gemini-4-argon` ($8, S* 159, high), `anthropic/claude-fable-5-2` ($16, S* 157, max)
- **Open weights:** `zhipuai/glm-5.3-flash` ($0.19, B* 135, max, open), `deepseek/deepseek-v4.1-flash-1017` ($0.26, A* 147, max, open)

### Fast bulk and triage (`fast_grunt`)
Cheap, low-latency triage, extraction, classification, and bulk subtasks (<= $0.30/1M with B+ overall floor).
- **Top picks:** `meta/muse-ember-1.0` ($0.20, overall A 144, max), `anthropic/claude-haiku-5-5` ($0.20, overall B 142, max), `deepseek/deepseek-v4.1-flash-1017` ($0.26, overall B 142, max), `zhipuai/glm-5.3-flash` ($0.19, overall B 140, max), `alibaba/qwen3.8-flash` ($0.18, overall B 139, default), `openai/gpt-6-luna` ($0.20, overall B 139, max)

## 2. Open-Weights and Local-Computer Picks

- **Hosted / cluster open weights (Overall Pareto):** `alibaba/qwen4-35b-a3b` ($0.14, B 139, open 35B <=64GB) -> `deepseek/deepseek-v4.1-flash-1017` ($0.26, B 142, open) -> `amazon/ergo-1.0` ($1.57, A 144, open) -> `moonshotai/kimi-k3.1-pro` ($4, A 149, open)
- **Local computer Desktop `<= 128 GB` RAM (`<= 150B` at Q4):** `alibaba/qwen4-35b-a3b` (open 35B <=64GB, $0.14 hosted, overall B 139), `alibaba/qwen3.8-27b` (open 27B <=24GB, $0.80 hosted, overall C 136), `thinkingmachines/inkling-2-mini` (open 26.4B <=24GB, $0.24 hosted, overall C 135)
- **Local computer Workstation `<= 64 GB` RAM (`<= 80B` at Q4):** `alibaba/qwen4-35b-a3b` (open 35B <=64GB, $0.14 hosted, overall B 139), `alibaba/qwen3.8-27b` (open 27B <=24GB, $0.80 hosted, overall C 136), `thinkingmachines/inkling-2-mini` (open 26.4B <=24GB, $0.24 hosted, overall C 135)
- **Local computer Laptop / 24 GB GPU (`<= 32B` at Q4):** `alibaba/qwen3.8-27b` (open 27B <=24GB, $0.80 hosted, overall C 136), `thinkingmachines/inkling-2-mini` (open 26.4B <=24GB, $0.24 hosted, overall C 135), `alibaba/qwen3.6-27b` (open 27B <=24GB, $1.35 hosted, overall C 124)

## 3. Active Model Quick Reference

- `anthropic/claude-fable-5-2` | $16 | eff:max | overall:S(159) | sw:S term:S* arch:S perf:S ui:S off:S res:S* math:S reg:S* vis:A* hor:S* orch:S*
- `google/gemini-4-neon` | $6 | eff:xhigh | overall:S(157) | sw:S term:A* arch:S perf:A ui:S off:S res:S math:S reg:S hor:S* orch:S*
  Low and medium tied on both ARC-AGI puzzle sets; high scored lower on both. These comparisons cover puzzles only.
- `openai/gpt-6.2-astra` | $16 | eff:max (rec def=medium,arch=high,term=high) | overall:S(156) | sw:S term:S* arch:S perf:S off:S res:A math:S sec:B* reg:S vis:S* hor:A* orch:A*
  Medium captures nearly all of high/xhigh quality at much lower token spend; step up to high for architecture and tough shell tasks.
- `google/gemini-4-carbon` | $8 | eff:high | overall:S(155) | sw:S term:S* arch:S perf:A ui:S off:S res:S math:S reg:S vis:S* hor:S* orch:S*
  Medium beat both low and high on ARC-AGI-1 and ARC-AGI-2. The terminal benchmark used high without a matched medium run.
- `anthropic/claude-opus-5-5` | $8 | eff:max | overall:S(154) | sw:S term:S* arch:S perf:A ui:S off:S res:S math:A sec:C* reg:S vis:A* hor:A* orch:A*
- `openai/gpt-6-astra` | $20 | eff:max (rec def=medium,arch=high) | overall:S(154) | sw:S term:A* arch:S perf:S ui:S* off:A res:A math:S sec:C* reg:A vis:A* hor:A* orch:B*
  Medium delivers nearly identical quality to high/xhigh/max across matched evals; low drops noticeably and none degrades sharply.
- `openai/gpt-6.2-sol` | $4 | eff:max | overall:S(153) | sw:S term:A* arch:A perf:S* off:A res:A math:A sec:B* reg:A vis:S* hor:A* orch:A*
- `google/gemini-4-hydrogen` | $3 | eff:xhigh | overall:A(152) | sw:A term:A* arch:S perf:B* ui:A off:A res:S math:A reg:A hor:A* orch:A*
  On ARC-AGI-2, moving from low to medium gave the largest gain. High and xhigh each added less; high and xhigh tied on ARC-AGI-1.
- `anthropic/claude-sonnet-5-5` | $4 | eff:max | overall:A(152) | sw:S term:S* arch:A perf:A ui:S off:A res:A math:A reg:A vis:B* hor:A* orch:A*
- `openai/gpt-6.1-sol` | $4 | eff:max (rec def=medium,sw=high,term=high) | overall:A(152) | sw:A term:A* arch:A perf:S ui:A off:A res:A math:S reg:A vis:A* hor:B* orch:B*
  Medium hits a strong cost/quality balance; stepping up to high yields meaningful gains on harder coding, whereas xhigh/max add little.
- `anthropic/claude-fable-5-1` | $20 | eff:max (rec def=medium,math=high,sw=high) | overall:A(151) | sw:A term:A* arch:A perf:A ui:A off:S res:A math:A sec:C* reg:A vis:B* hor:A* orch:A*
  Medium stays close to high with minimal quality loss, whereas low drops sharply; xhigh/max add only tiny marginal gains.
- `google/gemini-4-argon` | $8 | eff:high | overall:A(151) | sw:A term:A* arch:A perf:A ui:A off:A res:S math:A reg:A vis:A* hor:S* orch:S*
  Medium and high tied on ARC-AGI-1. On ARC-AGI-2, high improved on medium, though the larger gain came from moving from low to medium.
- `openai/gpt-6.1-terra` | $2 | eff:max | overall:A(150) | sw:A term:A* arch:A perf:A off:A res:A math:A reg:A vis:A* hor:A* orch:A*
- `moonshotai/kimi-k3.1-pro` | $4 | eff:max (rec def=max,term=max) | open | overall:A(149) | sw:A term:A* arch:A perf:B ui:A off:A res:A* math:A sec:S* reg:A hor:B* orch:B*
  Configured for max always-on reasoning in OpenRouter; keeps terminal agent token usage relatively lean compared to peers.
- `minimax/MiniMax-M4` | $1.38 | eff:default | overall:A(149) | sw:A* arch:A off:A res:A* reg:A fg:A
- `alibaba/qwen4-max` | $2.12 | eff:xhigh (rec def=high,math=xhigh,sw=xhigh) | overall:A(148) | sw:A term:B* arch:A perf:A* off:A res:A math:B reg:A hor:A* orch:A*
  High serves as the default practical ceiling; step up to xhigh only when extra reasoning tokens justify gains on hard coding or math.
- `openai/gpt-5.6-sol` | $11.2 | eff:max (rec def=medium,arch=high,sw=high,term=xhigh) | overall:A(147) | sw:A term:B* arch:A* perf:A ui:B* res:A math:A vis:B*
  Raising effort from medium to high/xhigh produces large accuracy gains on hard tasks, whereas low degrades performance steeply.
- `zhipuai/glm-5.4` | $1.94 | eff:max (rec def=high,sw=max) | overall:A(146) | sw:A term:B* arch:A ui:B off:A res:B math:B reg:A
  Defaults to max reasoning on Frontier evals, cutting agent token burn in half compared to GLM-5.3; try high first to trim spend.
- `meta/muse-spark-1.3` | $1.06 | eff:max (rec def=medium,sw=high,ui=high) | overall:A(145) | sw:A term:C* arch:B perf:B ui:A off:A res:A math:B sec:B* reg:A hor:C* orch:C*
  OpenRouter defaults to medium; max effort trails marginally over xhigh on matched items while burning heavy agent token volume.
- `amazon/ergo-1.0` | $1.57 | eff:default | open | overall:A(144) | sw:B* arch:A off:A res:B math:B reg:B
- `meta/muse-ember-1.0` | $0.20 | eff:max | overall:A(144) | sw:A term:B* arch:B ui:A off:A res:B math:B reg:B hor:B* orch:B* fg:S
- `xai/grok-4.7` | $3 | eff:xhigh (rec def=medium,hor=high,sw=high) | overall:A(143) | sw:A term:B* arch:B perf:B ui:B off:A res:B math:C sec:A* reg:A vis:B* hor:A* orch:A*
  Medium matches high closely on matched coding tasks while avoiding severe low-effort collapse; reserve high/xhigh for long runs.
- `google/gemini-3.8-flash` | $1.50 | eff:high | overall:A(143) | sw:B term:C* arch:A perf:B ui:B off:B res:A math:A sec:C* reg:B vis:B* hor:B* orch:B*
  High beat the medium default on both ARC-AGI puzzle sets. The gain was larger on ARC-AGI-2, where low also trailed medium.
- `xiaomi/mimo-v2.6-pro` | $0.54 | eff:none | open | overall:A(143) | sw:B term:B* arch:B perf:C* ui:A off:B res:B* math:A sec:A* reg:B hor:B* orch:B* fg:A
- `anthropic/claude-haiku-5-5` | $0.20 | eff:max | overall:B(142) | sw:A term:B* arch:B perf:B ui:B off:B res:B math:B reg:B vis:B* hor:B* orch:B* fg:S
- `deepseek/deepseek-v4.1-flash-1017` | $0.26 | eff:max (rec def=high,arch=max) | open | overall:B(142) | sw:B term:B* arch:B perf:B ui:B off:B res:B math:B sec:S* reg:B hor:A* orch:A* fg:A
  Never turn reasoning off (none collapses catastrophically); high provides solid accuracy with max adding modest gains on hard tasks.
- `xai/grok-4.6` | $3 | eff:xhigh (rec def=medium,term=high) | overall:B(142) | sw:B term:C* arch:B perf:B ui:B off:B res:B math:B reg:B vis:B* hor:B* orch:B*
  Medium stays near high on matched runs while xhigh adds minimal gain; avoid low effort due to steep accuracy loss.
- `alibaba/qwen3.8-max` | $3 | eff:xhigh (rec def=xhigh) | overall:B(142) | sw:B ui:A* off:B* res:B* math:B hor:B* orch:B*
  Evaluated primarily at xhigh reasoning; matched lower-effort comparison data is sparse, so keep xhigh for demanding research or math.
- `tencent/hy4` | $1.25 | eff:max | open | overall:B(140) | sw:B term:B* arch:B ui:C off:B res:B* sec:S* reg:B
- `zhipuai/glm-5.3-flash` | $0.19 | eff:max | open | overall:B(140) | sw:B term:B* arch:B perf:C ui:B off:B res:B* math:C sec:B* reg:B hor:B* orch:B* fg:A
- `alibaba/qwen3.8-flash` | $0.18 | eff:default | overall:B(139) | sw:C* arch:B off:B res:B* reg:B fg:A
- `openai/gpt-6-luna` | $0.20 | eff:max | overall:B(139) | sw:B term:C* arch:C perf:B ui:B* off:B res:B math:B sec:A* reg:C vis:C* hor:C* orch:C* fg:A
- `mistral/mistral-large-4` | $1.05 | eff:high (rec def=high) | open 1.0T | overall:B(139) | sw:B term:B* arch:B perf:C* ui:B off:B res:C math:C sec:A* reg:B hor:B* orch:B*
  Evaluated primarily at high reasoning effort; lower-effort matched comparison data is unavailable.
- `alibaba/qwen4-35b-a3b` | $0.14 | eff:default | open 35B <=64GB | overall:B(139) | sw:C* arch:B off:B res:B* reg:B
- `alibaba/qwen3.8-27b` | $0.80 | eff:xhigh | open 27B <=24GB | overall:C(136) | sw:C arch:C ui:B* off:C res:C math:C sec:B* reg:C hor:C* orch:C*
- `thinkingmachines/inkling-2-mini` | $0.24 | eff:xhigh | open 26.4B <=24GB | overall:C(135) | sw:C* arch:C off:C res:C math:C reg:C hor:C* orch:C*

## 4. Coverage Gaps and Full Data

- **Currently uncalibrated axes (awaiting >= 5 active models on independent suites):** `code_review`, `writing_creative`, `multilingual`, `tool_use`, `computer_use`, `long_context`
- **Interactive explorer, Pareto charts, and rubric:** https://primeradiant.com/model-capabilities/
- **Machine-readable JSON:** `capabilities.json` (all models) and `frontier.json` (cost-vs-capability coordinates).
