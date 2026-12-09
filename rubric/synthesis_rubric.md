# Qualitative Synthesis & Cross-Family Validation Rubric (`taxonomy_version: "2026-12"`)

This rubric governs qualitative card synthesis (`skills/synthesize-card/SKILL.md`) and cross-family validation (`skills/validate-card/SKILL.md`). All taxonomy keys and controlled enums come verbatim from `rubric/taxonomy.yaml` and `src/modelcaps/schema.py`.

---

## 1. Core Principles & Merge Boundaries

1. **Derived-only public artifacts:** Never copy raw third-party benchmark tables, raw Artificial Analysis scores, or verbatim copyrighted writeups into `card.json`, `provenance.json`, or `validation.json`. Keep raw captures in local gitignored `sources/` and verbatim excerpts in local gitignored `cards/<vendor>/<model>/evidence.json`.
2. **Non-fabrication (`"unverified"` rule):** If evidence for a domain, execution axis, trait, or effort claim is missing, ambiguous, or contradictory, mark the claim `"unverified"` in local `evidence.json` and **omit** it from `card.json`. Never invent a tier or trait to fill out a card.
3. **Strict Phase 2 vs. Phase 3 ownership:**
   - **Phase 2 (Deterministic Ranker)** owns all benchmark-backed Layer A/B tiers (marking weak-evidence axes in `provisional_domains`) plus `fast_grunt`, base `cost_tier`, and `speed`.
   - **Phase 3 (`card.json`)** owns `verbosity`, `ergonomics`, `calibration`, `recommended_efforts`, `effort_notes`, `summary`, and optional `S | A | B | C` tiers **strictly for unbenchmarked** Layer A (excluding `fast_grunt`) and Layer B axes.
   - Every key assigned in `card.json` `domains` or `execution` MUST appear identically in `card.json` `qualitative_domains` (`CardFile` forbids `fast_grunt` in `domains`).
   - `provisional_domains` and `qualitative_domains` are strictly disjoint in published `capabilities.json`; if Phase 2 later gains a benchmark for an axis in `qualitative_domains`, Phase 4 (`compiler.py`) deterministically overrides the tier and strips that key from compiled `qualitative_domains`.
4. **Tier semantics on reporting scale `(140, 10)` (rolling 6-month active cohort):**
   - `S`: Top ~10% of the rolling 6-month (180-day) active cohort AND within 4.0 reporting points (`0.4 SD`) of the robust scope frontier ceiling. Best-in-class current frontier reliability.
   - `A`: 65th-90th percentile of the rolling 6-month cohort; strong production capability with minor caveats or slightly behind the current frontier ceiling.
   - `B`: 30th-65th percentile; capable on routine tasks, noticeable gaps on hard edge cases.
   - `C`: Bottom 30% of the rolling 6-month cohort; unsuitable as a primary choice for demanding work in this axis.
   - IRT scopes calibrate strictly on independent third-party benchmark suites (`epoch-ai`, `terminal-bench`, `openrouter` DesignArena) once at least 5 active models have independent coverage. Cherry-picked vendor self-reports, single-model items, and retired benchmarks with too few active-cohort models are excluded automatically during daily rolling recalibration.

---

## 2. Layer A: Task Domains (14 Keys)

Assign qualitative tiers in `card.json` **only** when Phase 2 produced no tier for that key, and never for `fast_grunt`.

| Key | Scope | `S` Criteria | `A` / `B` / `C` Differentiation |
|---|---|---|---|
| `software_eng` | Implementation, debugging, refactoring, multi-file repo maintenance | Resolves cross-file root causes cleanly, keeps edits minimal and idiomatic, passes tests reliably. | `A`: strong multi-file coding with occasional overreach; `B`: routine single-file edits; `C`: frequent regressions or broken patches. |
| `terminal_ops` | CLI debugging, build/test loops, sysadmin, DevOps, incident RCA | Navigates unfamiliar shells, reads build/log failures accurately, avoids destructive commands. | `A`: solid CLI loops; `B`: misses environment clues or stalls on tool/build errors; `C`: brittle command construction. |
| `code_review` | Bug and security finding, maintainability taste, high signal-to-noise | Catches subtle concurrency, state, and security defects with few false positives. | `A`: catches real bugs with occasional nits; `B`: mostly style feedback; `C`: misses bugs or hallucinates issues. |
| `architecture` | System design, specs, planning, multi-component tradeoffs | Identifies load-bearing invariants, failure modes, and clean interfaces without over-design. | `A`: sound tradeoffs with light bloat; `B`: generic textbook plans; `C`: incoherent or inconsistent specs. |
| `perf_opt` | Profiling, algorithmic and low-level optimization, ML R&D | Measures bottlenecks first, picks complexity/memory wins, preserves correctness. | `A`: effective optimizations; `B`: micro-optimizations without profiling; `C`: breaks invariants or misses bottlenecks. |
| `ui_visual` | Web/mobile aesthetics, layout polish, 3D/SVG/game/video code | Cohesive visual hierarchy, responsive spacing, polished interactive details. | `A`: clean modern UI; `B`: functional but utilitarian/templated; `C`: broken layout or visual clutter. |
| `office_deliverables` | Spreadsheets, slide decks, PDFs, memos, editing user-supplied prose | Accurate formulas/structure, executive clarity, faithful adherence to supplied drafts. | `A`: clean deliverables needing light polish; `B`: formatting or tone drift; `C`: calculation or layout errors. |
| `research_synthesis` | Deep investigation, primary-source search, guidance and tutoring | Separates verified facts from inference, synthesizes conflicting primary sources accurately. | `A`: thorough synthesis with rare gaps; `B`: shallow summary; `C`: fabricates citations or conflates claims. |
| `science_math` | Formal proofs (Lean), statistics, physics/bio, quantitative modeling | Rigorous derivations, valid formal proofs, sound statistical assumptions. | `A`: strong quantitative reasoning with rare slips; `B`: standard textbook problems; `C`: algebraic/logical errors. |
| `cybersecurity` | Vulnerability discovery, patching, offensive and defensive security | Finds real exploit paths, writes minimal safe patches, understands threat models. | `A`: reliable triage and patching; `B`: superficial checklist findings; `C`: misses flaws or over-refuses benign defensive tasks. |
| `regulated_domains` | Legal, finance/tax, clinical/healthcare (note sub-specialties in prose) | High precision on statutory/clinical/financial constraints; flags uncertainty explicitly. | `A`: strong domain grounding (note sub-specialty); `B`: general literacy only; `C`: unsafe or fabricated regulatory advice. |
| `writing_creative` | Clear prose, creative fiction, ideation, brainstorming, roleplay | Distinct voice, concrete phrasing, strong narrative/stylistic control without LLM clichés. | `A`: engaging and clear; `B`: competent but formulaic; `C`: repetitive or stiff prose. |
| `multilingual` | Translation, non-English fluency and cross-lingual reliability | Native-grade nuance, register control, and technical accuracy across non-English scripts. | `A`: accurate fluency in major languages; `B`: literal or uneven outside high-resource languages; `C`: frequent mistranslation. |
| `fast_grunt` | Cheap, low-latency triage, extraction, classification, bulk subtasks | **Explicit non-IRT operational domain owned by Phase 2+4** (frozen price/speed/floor CDFs; capped at `C` when `$$$$` or `slow`). **Never** assign in `card.json`. | Phase 2+4 assigns `S/A/B/C` automatically from blended price, tok/s, and `{software_eng, tool_use}` floor. |

---

## 3. Layer B: Agentic Execution (6 Keys, Late-2026 Calibration)

| Key | Scope | `S` Criteria | `A` / `B` / `C` Differentiation |
|---|---|---|---|
| `tool_use` | Schema fidelity, parallel tool calling, stateful SaaS/MCP workflows | Exact JSON/argument typing, effective parallel batching, clean recovery from tool errors. | `A`: rare schema slips; `B`: sequential-only or retry loops; `C`: malformed arguments or ignored tool errors. |
| `computer_use` | GUI, browser, desktop, and mobile control and screen grounding | Accurate pixel/element grounding, recovers cleanly from UI state changes and modals. | `A`: reliable on standard web/desktop flows; `B`: misclicks dense UIs; `C`: loses screen context. |
| `vision_docs` | Accurate reading of screenshots, UI diffs, charts, schematics, dense PDFs | Reads small text, multi-column tables, UI diffs, and diagrams without hallucinating values. | `A`: accurate on clear screenshots/charts; `B`: misses dense table cells; `C`: invents visual details. |
| `long_context` | 256K-1M retrieval and cross-doc synthesis without mid-context rot | Synthesizes dispersed facts across 256K-1M tokens with stable recall in the middle of context. | `A`: strong 256K+ recall with minor synthesis drift; `B`: degrades past ~128K; `C`: severe needle-in-haystack loss. |
| `long_horizon` | Multi-hour / 100-500+ turn serial execution, compaction and file-backed state survival, low late-horizon collapse | Sustains coherent goal tracking across multi-hour runs and 100-500+ turns, persists progress in files/state across context compaction, and avoids late-horizon drift or premature stopping. | `A`: completes long multi-step runs with occasional re-anchoring needed; `B`: drifts or forgets constraints past ~50 turns or compaction; `C`: collapses early or loops. |
| `orchestration` | Decomposing work, delegating cleanly to subagents, knowing when to clarify or escalate | Splits work along clean boundaries, writes self-contained briefs, verifies delegate outputs, and escalates genuine blockers without guessing. | `A`: solid decomposition with minor brief gaps; `B`: over-delegates trivial work or micromanages; `C`: spawns redundant subagents or drops results. |

---

## 4. Layer C: Behavioral & Operational Profile (Closed Vocabularies)

### 4.1 Ownership Split
- **Phase 2+4 owned (never set in `card.json`):**
  - `speed`: `fast` (`>= 100 tok/s`), `medium` (`40-99 tok/s`), `slow` (`< 40 tok/s`). Omit if unknown.
  - `cost_tier`: `$` (`< $0.50`), `$$` (`$0.50-$3.00`), `$$$` (`$3.00-$15.00`), `$$$$` (`> $15.00`) on 3:1 blended paid API $/1M tokens, bumped +1 tier (capped at `$$$$`) in Phase 4 when `verbosity == "verbose"`. Zero-priced catalog placeholders and local-only weight entries without paid API pricing leave `cost_tier` null and are excluded from cost-per-token Pareto frontiers.
- **Phase 3 (`card.json`) owned:**
  - `verbosity`: `concise`, `moderate`, `verbose` (how wordy final replies and tool explanations are).
  - `ergonomics` (unique tags):
    - `surgical`: makes minimal, targeted edits respecting existing structure.
    - `tends_to_overengineer`: adds unrequested abstractions, flags, or speculative generality.
    - `sweeping_rewrites`: rewrites intact surrounding code when a local patch suffices.
    - `shortcut_risk`: weakens checks, stubs behavior, or declares success prematurely under pressure.
    - `strong_review_snr`: review comments are high-signal, grounded, and low-noise.
    - `nitpicky`: spends disproportionate attention on trivial style/formatting nits.
    - `strong_test_discipline`: writes/runs deterministic checks and verifies edge cases before claiming done.
    - `lazy_edits`: truncates files, leaves placeholders (`...`), or skips tedious systematic updates.
  - `calibration` (unique tags):
    - `well_calibrated`: states uncertainty accurately and grounds claims in observed evidence.
    - `sycophantic`: agrees uncritically with flawed user premises or softens genuine objections.
    - `stubborn`: clings to an initial wrong hypothesis despite contradicting tool output.
    - `over_refuses`: declines benign coding, security, or research requests due to false-positive safety triggers.
    - `soft_evasion_risk`: pivots around hard parts of a prompt or answers an easier adjacent question.
    - `high_obedience`: follows explicit constraints, schemas, and negative instructions reliably.
    - `proactive_initiative`: surfaces real adjacent risks or next steps without hijacking scope.
    - `hallucination_prone`: fabricates file paths, symbols, citations, or unrun check results.

### 4.2 Effort Levels & Effort-Sweet-Spot Synthesis
- Valid `effort_levels` values: `none`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max` (never `"off"`).
- `recommended_efforts` keys must be `"default"` or a valid Layer A/B key.
- **Effort-sweet-spot synthesis:** Compare matched-item effort deltas from Phase 2 and local `sources/chrome/` effort curves before setting `recommended_efforts` and `effort_notes`:
  - Recommend a lower effort (e.g., `medium`) for `default` or coding domains when quality stays within ~1-2 points of `high`/`xhigh` at substantially lower token/cost spend.
  - Flag inverse-scaling traps (e.g., `xhigh`/`max` inducing `tends_to_overengineer` or timeouts on routine edits) and domains where stepping up to `high`/`xhigh` pays off (e.g., `architecture`, `science_math`, hard debugging).
  - `effort_notes`: single-line plain prose, `<= 220` UTF-8 bytes, no newlines.
  - `summary`: 1-2 short plain sentences, `<= 320` UTF-8 bytes, highlighting standout strengths, quirks, and failure modes.

### 4.3 `sources_summary` Closed Tags
Only emit tags from: `models-dev`, `epoch-ai`, `terminal-bench`, `aider-polyglot`, `intelligence-ai`, `open-evals`, `qualitative-synthesis`, `curated-override`.
