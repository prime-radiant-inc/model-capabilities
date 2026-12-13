(() => {
  "use strict";

  const TIER_SCORE = { S: 4, A: 3, B: 2, C: 1 };
  const COST_SCORE = { "$": 1, "$$": 2, "$$$": 3, "$$$$": 4 };
  const PAGE_SIZE = 75;

  const COLUMN_PRESETS = {
    core: [
      "software_eng",
      "terminal_ops",
      "architecture",
      "ui_visual",
      "long_horizon",
      "orchestration",
      "fast_grunt",
    ],
    research: [
      "science_math",
      "research_synthesis",
      "office_deliverables",
      "code_review",
      "cybersecurity",
      "multilingual",
    ],
    execution: [
      "tool_use",
      "computer_use",
      "vision_docs",
      "long_context",
      "long_horizon",
      "orchestration",
    ],
    all: [
      "software_eng",
      "terminal_ops",
      "code_review",
      "architecture",
      "perf_opt",
      "ui_visual",
      "office_deliverables",
      "research_synthesis",
      "science_math",
      "cybersecurity",
      "regulated_domains",
      "writing_creative",
      "multilingual",
      "fast_grunt",
      "tool_use",
      "computer_use",
      "vision_docs",
      "long_context",
      "long_horizon",
      "orchestration",
    ],
  };

  function readJsonScript(id) {
    const el = document.getElementById(id);
    if (!el) return null;
    try {
      return JSON.parse(el.textContent || "null");
    } catch (_err) {
      return null;
    }
  }

  const SITE_META = readJsonScript("site-meta") || {};
  const RUBRIC = readJsonScript("rubric-data") || {
    taxonomy_version: "",
    tiers: [],
    principles: [],
    domains: [],
    execution: [],
    traits: { speed: [], cost_tier: [], verbosity: [], ergonomics: [], calibration: [] },
    effort_levels: [],
    effort_guidance: [],
    sources_summary: [],
    benchmarks: [],
    vendor_families: [],
  };

  const AXIS_META = new Map();
  for (const item of RUBRIC.domains) {
    AXIS_META.set(item.key, { ...item, layer: "domains" });
  }
  for (const item of RUBRIC.execution) {
    AXIS_META.set(item.key, { ...item, layer: "execution" });
  }

  const PRIORITY_PROVIDERS = [
    "openrouter",
    "amazon-bedrock",
    "google-vertex",
    "azure",
    "openai",
    "anthropic",
    "google",
    "github-copilot",
    "deepinfra",
    "fireworks-ai",
    "togetherai",
    "groq",
    "cerebras",
    "xai",
    "deepseek",
    "mistral",
    "huggingface",
    "ollama-cloud",
    "lmstudio",
    "cloudflare-workers-ai",
    "venice",
    "baseten",
  ];

  const LOCAL_TIER_LABELS = {
    laptop_24gb: "Laptop / 24 GB GPU",
    workstation_64gb: "Workstation <= 64 GB",
    desktop_128gb: "Local <= 128 GB",
    cluster: "Cluster > 128 GB",
    open_unknown: "Open weights (size unspecified)",
  };

  const MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

  const state = {
    view: "models",
    search: "",
    vendor: "",
    provider: "",
    weights: "",
    axis: "",
    minTier: "any",
    cost: "",
    confidence: "",
    scope: "all",
    preset: "core",
    sortKey: "frontier",
    sortDir: "desc",
    expandedId: null,
    visibleLimit: PAGE_SIZE,
    dateFrom: "",
    dateTo: "",
    benchDomain: "",
    benchSearch: "",
    frontierCat: "software_eng",
    frontierVendor: "",
    frontierProvider: "",
    frontierWeights: "",
    frontierDateFrom: "",
    frontierDateTo: "",
    frontierShowCi: false,
    updatesFilter: "all",
    updatesDay: "",
    updatesCat: "",
    updatesVendor: "",
    updatesSearch: "",
  };

  let allModels = [];
  let aliasesByTarget = new Map();
  let axisStats = new Map();
  let rawDoc = null;
  let explorerData = null;
  let frontierData = null;
  let updatesData = null;
  let providerNamesMap = {};
  let allMonths = [];
  const updatesChartTabByDay = new Map();

  const dom = {
    tabModels: document.getElementById("tab-models"),
    tabFrontiers: document.getElementById("tab-frontiers"),
    tabUpdates: document.getElementById("tab-updates"),
    tabRubric: document.getElementById("tab-rubric"),
    viewModels: document.getElementById("view-models"),
    viewFrontiers: document.getElementById("view-frontiers"),
    viewUpdates: document.getElementById("view-updates"),
    viewRubric: document.getElementById("view-rubric"),
    navModelCount: document.getElementById("nav-model-count"),
    filterSearch: document.getElementById("filter-search"),
    filterVendor: document.getElementById("filter-vendor"),
    filterProvider: document.getElementById("filter-provider"),
    filterWeights: document.getElementById("filter-weights"),
    filterAxis: document.getElementById("filter-axis"),
    filterTier: document.getElementById("filter-tier"),
    filterCost: document.getElementById("filter-cost"),
    filterConfidence: document.getElementById("filter-confidence"),
    modelsDateMin: document.getElementById("models-date-min"),
    modelsDateMax: document.getElementById("models-date-max"),
    modelsDateFill: document.getElementById("models-date-fill"),
    modelsDateLabel: document.getElementById("models-date-label"),
    modelsDate6m: document.getElementById("models-date-6m"),
    modelsDateAll: document.getElementById("models-date-all"),
    scopeControl: document.getElementById("scope-control"),
    presetControl: document.getElementById("preset-control"),
    sortSelect: document.getElementById("sort-select"),
    resetFilters: document.getElementById("reset-filters"),
    resultSummary: document.getElementById("result-summary"),
    loadError: document.getElementById("load-error"),
    capThead: document.getElementById("cap-thead"),
    capTbody: document.getElementById("cap-tbody"),
    mobileLedger: document.getElementById("mobile-ledger"),
    emptyState: document.getElementById("empty-state"),
    emptyReset: document.getElementById("empty-reset"),
    paginationBar: document.getElementById("pagination-bar"),
    paginationInfo: document.getElementById("pagination-info"),
    showMoreBtn: document.getElementById("show-more-btn"),
    rubricContent: document.getElementById("rubric-content"),
    rubricMeta: document.getElementById("rubric-meta"),
    countScopeAll: document.getElementById("count-scope-all"),
    countScopeBench: document.getElementById("count-scope-benchmarked"),
    countScopeProf: document.getElementById("count-scope-profiled"),
    footerCompiled: document.getElementById("footer-compiled"),
    frontierCatTabs: document.getElementById("frontier-cat-tabs"),
    frontierCatSelect: document.getElementById("frontier-cat-select"),
    frontierVendor: document.getElementById("frontier-vendor"),
    frontierProvider: document.getElementById("frontier-provider"),
    frontierWeights: document.getElementById("frontier-weights"),
    frontierDateMin: document.getElementById("frontier-date-min"),
    frontierDateMax: document.getElementById("frontier-date-max"),
    frontierDateFill: document.getElementById("frontier-date-fill"),
    frontierDateLabel: document.getElementById("frontier-date-label"),
    frontierDate6m: document.getElementById("frontier-date-6m"),
    frontierDateAll: document.getElementById("frontier-date-all"),
    frontierShowCi: document.getElementById("frontier-show-ci"),
    frontierReset: document.getElementById("frontier-reset"),
    frontierStatus: document.getElementById("frontier-status"),
    frontierError: document.getElementById("frontier-error"),
    frontierEmpty: document.getElementById("frontier-empty"),
    frontierEmptyReset: document.getElementById("frontier-empty-reset"),
    frontierStage: document.getElementById("frontier-stage"),
    frontierTitle: document.getElementById("frontier-title"),
    frontierScope: document.getElementById("frontier-scope"),
    frontierPlotWrap: document.getElementById("frontier-plot-wrap"),
    frontierSvg: document.getElementById("frontier-svg"),
    frontierTooltip: document.getElementById("frontier-tooltip"),
    frontierFootnote: document.getElementById("frontier-footnote"),
    ladderCount: document.getElementById("ladder-count"),
    frontierLadderBody: document.getElementById("frontier-ladder-body"),
    ladderNote: document.getElementById("ladder-note"),
    frontierMultiples: document.getElementById("frontier-multiples"),
    updatesFilterControl: document.getElementById("updates-filter-control"),
    updatesSearch: document.getElementById("updates-search"),
    updatesDay: document.getElementById("updates-day"),
    updatesCategory: document.getElementById("updates-category"),
    updatesVendor: document.getElementById("updates-vendor"),
    updatesReset: document.getElementById("updates-reset"),
    updatesStatus: document.getElementById("updates-status"),
    updatesError: document.getElementById("updates-error"),
    updatesEmpty: document.getElementById("updates-empty"),
    updatesEmptyReset: document.getElementById("updates-empty-reset"),
    updatesTimeline: document.getElementById("updates-timeline"),
  };

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v === null || v === undefined || v === false) continue;
        if (k === "class") node.className = v;
        else if (k === "text") node.textContent = String(v);
        else if (k.startsWith("on") && typeof v === "function") {
          node.addEventListener(k.slice(2).toLowerCase(), v);
        } else if (v === true) {
          node.setAttribute(k, "");
        } else {
          node.setAttribute(k, String(v));
        }
      }
    }
    if (children) {
      for (const child of Array.isArray(children) ? children : [children]) {
        if (child === null || child === undefined || child === false) continue;
        if (typeof child === "string" || typeof child === "number") {
          node.appendChild(document.createTextNode(String(child)));
        } else {
          node.appendChild(child);
        }
      }
    }
    return node;
  }

  function formatDateShort(iso) {
    if (!iso || typeof iso !== "string") return "";
    return iso.slice(0, 10);
  }

  function formatMonthLabel(ym) {
    if (!ym || ym.length < 7) return ym || "";
    const yr = ym.slice(0, 4);
    const mo = parseInt(ym.slice(5, 7), 10);
    if (!mo || mo < 1 || mo > 12) return ym;
    return `${MONTH_NAMES[mo - 1]} ${yr}`;
  }

  function buildMonthTimeline(dates) {
    const valid = dates
      .filter((d) => typeof d === "string" && /^\d{4}-\d{2}/.test(d))
      .map((d) => d.slice(0, 7))
      .sort();
    if (!valid.length) return ["2025-01", "2026-12"];
    const start = valid[0];
    const end = valid[valid.length - 1];
    let [y, m] = start.split("-").map(Number);
    const [ey, em] = end.split("-").map(Number);
    const out = [];
    while (y < ey || (y === ey && m <= em)) {
      out.push(`${y}-${String(m).padStart(2, "0")}`);
      m += 1;
      if (m > 12) {
        m = 1;
        y += 1;
      }
      if (out.length > 240) break;
    }
    return out;
  }

  function sixMonthsAgoMonth() {
    if (!allMonths.length) return "";
    const idx = Math.max(0, allMonths.length - 7);
    return allMonths[idx];
  }

  function matchesWeightsFilter(openWeights, localTier, filterVal) {
    if (!filterVal) return true;
    if (filterVal === "open") return Boolean(openWeights);
    if (filterVal === "proprietary") return !openWeights;
    if (filterVal === "local_128") {
      return localTier === "laptop_24gb" || localTier === "workstation_64gb" || localTier === "desktop_128gb";
    }
    if (filterVal === "local_64") {
      return localTier === "laptop_24gb" || localTier === "workstation_64gb";
    }
    if (filterVal === "local_24") {
      return localTier === "laptop_24gb";
    }
    return true;
  }

  function matchesDateWindow(releaseDate, fromYm, toYm) {
    if (!fromYm && !toYm) return true;
    const ym = (releaseDate || "").slice(0, 7);
    if (!ym) return true;
    if (fromYm && ym < fromYm) return false;
    if (toYm && ym > toYm) return false;
    return true;
  }

  function populateProviderSelect(selectEl, providerCounts, namesMap) {
    selectEl.replaceChildren(el("option", { value: "", text: "All providers" }));
    const prioritySet = new Set(PRIORITY_PROVIDERS);

    const primary = PRIORITY_PROVIDERS.filter((pid) => (providerCounts.get(pid) || 0) > 0);
    const others = Array.from(providerCounts.entries())
      .filter(([pid, cnt]) => cnt > 0 && !prioritySet.has(pid))
      .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
      .map(([pid]) => pid);

    if (primary.length > 0) {
      const grpPrimary = el("optgroup", { label: "Primary providers" });
      for (const pid of primary) {
        const label = namesMap[pid] || pid;
        grpPrimary.appendChild(
          el("option", { value: pid, text: `${label} (${providerCounts.get(pid)})` })
        );
      }
      selectEl.appendChild(grpPrimary);
    }

    if (others.length > 0) {
      const grpOther = el("optgroup", { label: "Other providers" });
      for (const pid of others) {
        const label = namesMap[pid] || pid;
        grpOther.appendChild(
          el("option", { value: pid, text: `${label} (${providerCounts.get(pid)})` })
        );
      }
      selectEl.appendChild(grpOther);
    }
  }

  function syncDateSliderUi(minInput, maxInput, fillEl, labelEl, btn6m, btnAll, fromYm, toYm) {
    if (!allMonths.length) return;
    const maxIdx = allMonths.length - 1;
    minInput.min = "0";
    minInput.max = String(maxIdx);
    maxInput.min = "0";
    maxInput.max = String(maxIdx);

    let lo = fromYm ? allMonths.indexOf(fromYm) : 0;
    let hi = toYm ? allMonths.indexOf(toYm) : maxIdx;
    if (lo < 0) lo = 0;
    if (hi < 0) hi = maxIdx;
    if (lo > hi) lo = hi;

    minInput.value = String(lo);
    maxInput.value = String(hi);
    const leftPct = maxIdx > 0 ? (lo / maxIdx) * 100 : 0;
    const rightPct = maxIdx > 0 ? (hi / maxIdx) * 100 : 100;
    fillEl.style.left = `${leftPct}%`;
    fillEl.style.width = `${Math.max(0, rightPct - leftPct)}%`;

    if (lo === 0 && hi === maxIdx) {
      labelEl.textContent = `${formatMonthLabel(allMonths[0])} to ${formatMonthLabel(allMonths[maxIdx])}`;
    } else {
      labelEl.textContent = `${formatMonthLabel(allMonths[lo])} to ${formatMonthLabel(allMonths[hi])}`;
    }

    const sixIdx = Math.max(0, allMonths.length - 7);
    if (btn6m) btn6m.classList.toggle("is-active", lo === sixIdx && hi === maxIdx);
    if (btnAll) btnAll.classList.toggle("is-active", lo === 0 && hi === maxIdx);
  }

  function computeFrontierScore(entry) {
    const qual = new Set(entry.qualitative_domains || []);
    const weights = { S: 4.0, A: 2.5, B: 1.0, C: 0.0 };
    let sum = 0;
    let count = 0;
    let sCount = 0;
    let aCount = 0;

    for (const [key, tier] of Object.entries(entry.domains || {})) {
      if (key === "fast_grunt") continue;
      let w = weights[tier] ?? 0;
      if (qual.has(key)) w *= 0.92;
      sum += w;
      count += 1;
      if (tier === "S") sCount += 1;
      else if (tier === "A") aCount += 1;
    }
    for (const [key, tier] of Object.entries(entry.execution || {})) {
      let w = weights[tier] ?? 0;
      if (qual.has(key)) w *= 0.92;
      sum += w;
      count += 1;
      if (tier === "S") sCount += 1;
      else if (tier === "A") aCount += 1;
    }

    if (count === 0) {
      const fg = entry.domains && entry.domains.fast_grunt;
      return fg ? 0.1 * (weights[fg] ?? 0) : 0;
    }

    // Shrink mean tier quality slightly toward neutral (1.2) with pseudo-count k=3 so a single
    // isolated domain does not beat a broad S/A flagship, and reward S/A breadth without favoring
    // older models for accumulating historical B/C rows or hand-authored cards.
    const shrunkMean = (sum + 3.0 * 1.2) / (count + 3.0);
    return shrunkMean + 0.22 * sCount + 0.05 * aCount;
  }

  function normalizeModels(doc, explorer) {
    const modelsObj = doc && doc.models ? doc.models : {};
    const expModels = explorer && explorer.models ? explorer.models : {};
    providerNamesMap = { ...providerNamesMap, ...((explorer && explorer.provider_names) || {}) };

    aliasesByTarget = new Map();
    for (const [aliasId, targetId] of Object.entries((doc && doc.aliases) || {})) {
      if (!aliasesByTarget.has(targetId)) aliasesByTarget.set(targetId, []);
      aliasesByTarget.get(targetId).push(aliasId);
    }

    axisStats = new Map();
    for (const key of AXIS_META.keys()) {
      axisStats.set(key, { total: 0, S: 0, A: 0, B: 0, C: 0 });
    }

    const list = [];
    for (const [cid, entry] of Object.entries(modelsObj)) {
      const vendor = cid.includes("/") ? cid.split("/", 1)[0] : "unknown";
      const domains = entry.domains || {};
      const execution = entry.execution || {};
      const allAxes = { ...domains, ...execution };
      const provSet = new Set(entry.provisional_domains || []);
      const qualSet = new Set(entry.qualitative_domains || []);
      const traits = entry.traits || {};
      const aliases = aliasesByTarget.get(cid) || [];
      const extra = expModels[cid] || {};
      const providers = Array.isArray(extra.providers) ? extra.providers : [];
      const providerLabels = providers.map((pid) => providerNamesMap[pid] || pid);
      const releaseDate = extra.release_date || formatDateShort(entry.updated_at) || "";
      const openWeights = Boolean(extra.open_weights);
      const localTier = extra.local_tier || null;
      const paramsB = typeof extra.params_b === "number" ? extra.params_b : null;

      for (const [axisKey, tier] of Object.entries(allAxes)) {
        const bucket = axisStats.get(axisKey);
        if (bucket) {
          bucket.total += 1;
          if (bucket[tier] !== undefined) bucket[tier] += 1;
        }
      }

      const nonFastCount =
        Object.keys(domains).filter((k) => k !== "fast_grunt").length +
        Object.keys(execution).length;

      const searchParts = [
        cid,
        entry.name || "",
        vendor,
        entry.summary || "",
        entry.effort_notes || "",
        traits.verbosity || "",
        ...(traits.ergonomics || []),
        ...(traits.calibration || []),
        ...(entry.sources_summary || []),
        ...aliases,
        ...providers,
        ...providerLabels,
        openWeights ? "open weights" : "proprietary",
        localTier ? LOCAL_TIER_LABELS[localTier] || localTier : "",
        extra.license || "",
      ];

      list.push({
        cid,
        vendor,
        name: entry.name || cid,
        confidence: entry.confidence || "provisional",
        gradedEffort: entry.graded_effort || "default",
        updatedAt: entry.updated_at || "",
        releaseDate,
        openWeights,
        paramsB,
        localTier,
        license: extra.license || "",
        weightsUrl: extra.weights_url || "",
        providers,
        scopes: extra.scopes || {},
        evals: Array.isArray(extra.evals) ? extra.evals : [],
        domains,
        execution,
        allAxes,
        provisionalSet: provSet,
        qualitativeSet: qualSet,
        traits,
        costTier: traits.cost_tier || "",
        speed: traits.speed || "",
        verbosity: traits.verbosity || "",
        ergonomics: traits.ergonomics || [],
        calibration: traits.calibration || [],
        recommendedEfforts: entry.recommended_efforts || {},
        effortNotes: entry.effort_notes || "",
        summary: entry.summary || "",
        sources: entry.sources_summary || [],
        aliases,
        isProfiled: Boolean(entry.summary),
        isBenchmarked: nonFastCount > 0,
        ratedCount: Object.keys(allAxes).length,
        frontierScore: computeFrontierScore(entry),
        searchHaystack: searchParts.join(" ").toLowerCase(),
      });
    }
    return list;
  }

  function populateSelectOptions() {
    // Labs with counts
    const vendorCounts = new Map();
    const providerCounts = new Map();
    for (const m of allModels) {
      vendorCounts.set(m.vendor, (vendorCounts.get(m.vendor) || 0) + 1);
      for (const pid of m.providers) {
        providerCounts.set(pid, (providerCounts.get(pid) || 0) + 1);
      }
    }
    const sortedVendors = Array.from(vendorCounts.entries()).sort((a, b) => {
      if (b[1] !== a[1]) return b[1] - a[1];
      return a[0].localeCompare(b[0]);
    });

    dom.filterVendor.replaceChildren(el("option", { value: "", text: "All labs" }));
    for (const [vendor, count] of sortedVendors) {
      dom.filterVendor.appendChild(
        el("option", { value: vendor, text: `${vendor} (${count})` })
      );
    }

    populateProviderSelect(dom.filterProvider, providerCounts, providerNamesMap);

    // Axes: calibrated/populated selectable, uncalibrated (0) cleanly separated & disabled
    dom.filterAxis.replaceChildren(el("option", { value: "", text: "Any axis" }));
    const groupA = el("optgroup", { label: "Layer A: Task domains" });
    const groupB = el("optgroup", { label: "Layer B: Agentic execution" });
    const groupUncal = el("optgroup", { label: "Uncalibrated (awaiting independent evals)" });

    for (const item of RUBRIC.domains) {
      const st = axisStats.get(item.key);
      const count = st ? st.total : 0;
      if (count > 0) {
        groupA.appendChild(el("option", { value: item.key, text: `${item.label} (${count})` }));
      } else {
        groupUncal.appendChild(
          el("option", { value: item.key, disabled: true, text: `${item.label} (uncalibrated)` })
        );
      }
    }
    for (const item of RUBRIC.execution) {
      const st = axisStats.get(item.key);
      const count = st ? st.total : 0;
      if (count > 0) {
        groupB.appendChild(el("option", { value: item.key, text: `${item.label} (${count})` }));
      } else {
        groupUncal.appendChild(
          el("option", { value: item.key, disabled: true, text: `${item.label} (uncalibrated)` })
        );
      }
    }
    if (groupA.children.length) dom.filterAxis.appendChild(groupA);
    if (groupB.children.length) dom.filterAxis.appendChild(groupB);
    if (groupUncal.children.length) dom.filterAxis.appendChild(groupUncal);

    // If URL pre-selected an uncalibrated 0-model axis, reset it cleanly
    if (state.axis && ((axisStats.get(state.axis)?.total || 0) === 0)) {
      state.axis = "";
      state.minTier = "any";
    }

    // Sort select axis optgroups: include only populated axes
    for (const oldGrp of dom.sortSelect.querySelectorAll("optgroup[data-axis-sort]")) {
      oldGrp.remove();
    }
    const sortA = el("optgroup", { label: "Sort by task domain", "data-axis-sort": "1" });
    for (const item of RUBRIC.domains) {
      if ((axisStats.get(item.key)?.total || 0) === 0) continue;
      sortA.appendChild(
        el("option", { value: `axis:${item.key}:desc`, text: `${item.label} (best first)` })
      );
    }
    const sortB = el("optgroup", { label: "Sort by execution axis", "data-axis-sort": "1" });
    for (const item of RUBRIC.execution) {
      if ((axisStats.get(item.key)?.total || 0) === 0) continue;
      sortB.appendChild(
        el("option", { value: `axis:${item.key}:desc`, text: `${item.label} (best first)` })
      );
    }
    if (sortA.children.length) dom.sortSelect.appendChild(sortA);
    if (sortB.children.length) dom.sortSelect.appendChild(sortB);
  }

  function activeFiltersExist() {
    const firstMo = allMonths[0] || "";
    const lastMo = allMonths[allMonths.length - 1] || "";
    const dateFiltered = Boolean(
      (state.dateFrom && state.dateFrom > firstMo) || (state.dateTo && state.dateTo < lastMo)
    );
    return Boolean(
      state.search.trim() ||
        state.vendor ||
        state.provider ||
        state.weights ||
        state.axis ||
        state.cost ||
        state.confidence ||
        state.scope !== "all" ||
        dateFiltered
    );
  }

  function filterModels() {
    const tokens = state.search
      .trim()
      .toLowerCase()
      .split(/\s+/)
      .filter(Boolean);
    const minScore =
      state.minTier === "S" ? 4 : state.minTier === "A" ? 3 : state.minTier === "B" ? 2 : 1;

    return allModels.filter((m) => {
      if (state.scope === "benchmarked" && !m.isBenchmarked) return false;
      if (state.scope === "profiled" && !m.isProfiled) return false;
      if (state.vendor && m.vendor !== state.vendor) return false;
      if (state.provider && !m.providers.includes(state.provider)) return false;
      if (!matchesWeightsFilter(m.openWeights, m.localTier, state.weights)) return false;
      if (!matchesDateWindow(m.releaseDate, state.dateFrom, state.dateTo)) return false;
      if (state.confidence && m.confidence !== state.confidence) return false;

      if (state.cost) {
        if (state.cost === "budget") {
          if (m.costTier !== "$" && m.costTier !== "$$") return false;
        } else if (m.costTier !== state.cost) {
          return false;
        }
      }

      if (state.axis) {
        const t = m.allAxes[state.axis];
        if (!t) return false;
        if ((TIER_SCORE[t] || 0) < minScore) return false;
      }

      for (const tok of tokens) {
        if (!m.searchHaystack.includes(tok)) return false;
      }
      return true;
    });
  }

  function axisEvidenceRank(model, axisKey) {
    if (model.qualitativeSet.has(axisKey)) return 1;
    if (model.provisionalSet.has(axisKey)) return 2;
    return 3;
  }

  function sortModels(list) {
    const dir = state.sortDir === "asc" ? 1 : -1;
    const key = state.sortKey;

    return list.slice().sort((a, b) => {
      if (key === "frontier") {
        if (b.frontierScore !== a.frontierScore) {
          return (a.frontierScore - b.frontierScore) * dir;
        }
        return a.cid.localeCompare(b.cid);
      }

      if (key === "name") {
        const cmp = a.name.localeCompare(b.name, undefined, { sensitivity: "base" });
        return cmp !== 0 ? cmp * dir : a.cid.localeCompare(b.cid);
      }

      if (key === "cost") {
        const ca = COST_SCORE[a.costTier] || 0;
        const cb = COST_SCORE[b.costTier] || 0;
        if (ca === 0 && cb === 0) return b.frontierScore - a.frontierScore;
        if (ca === 0) return 1;
        if (cb === 0) return -1;
        if (ca !== cb) return (ca - cb) * dir;
        return b.frontierScore - a.frontierScore;
      }

      if (key === "effort") {
        const order = { none: 0, minimal: 1, low: 2, default: 3, medium: 4, high: 5, xhigh: 6, max: 7 };
        const ea = order[a.gradedEffort] ?? 3;
        const eb = order[b.gradedEffort] ?? 3;
        if (ea !== eb) return (ea - eb) * dir;
        return b.frontierScore - a.frontierScore;
      }

      if (key === "coverage") {
        if (a.ratedCount !== b.ratedCount) return (a.ratedCount - b.ratedCount) * dir;
        return b.frontierScore - a.frontierScore;
      }

      if (key === "released" || key === "updated") {
        const da = key === "released" ? a.releaseDate : a.updatedAt;
        const db = key === "released" ? b.releaseDate : b.updatedAt;
        const cmp = da.localeCompare(db);
        if (cmp !== 0) return cmp * dir;
        return b.frontierScore - a.frontierScore;
      }

      if (AXIS_META.has(key)) {
        const ta = TIER_SCORE[a.allAxes[key]] || 0;
        const tb = TIER_SCORE[b.allAxes[key]] || 0;
        // Unrated rows stay at the bottom regardless of sort direction
        if (ta === 0 && tb === 0) {
          if (b.frontierScore !== a.frontierScore) return b.frontierScore - a.frontierScore;
          return a.cid.localeCompare(b.cid);
        }
        if (ta === 0) return 1;
        if (tb === 0) return -1;
        if (ta !== tb) return (ta - tb) * dir;

        // Tie-break within same tier: benchmark established > benchmark provisional > qualitative
        const evA = axisEvidenceRank(a, key);
        const evB = axisEvidenceRank(b, key);
        if (evA !== evB) return evB - evA;
        if (b.frontierScore !== a.frontierScore) return b.frontierScore - a.frontierScore;
        return a.cid.localeCompare(b.cid);
      }

      return b.frontierScore - a.frontierScore;
    });
  }

  function makeTierCell(model, axisKey) {
    const tier = model.allAxes[axisKey];
    if (!tier) {
      return el("span", { class: "muted-dash", "aria-label": "Unrated", text: "-" });
    }
    const isProv = model.provisionalSet.has(axisKey);
    const isQual = model.qualitativeSet.has(axisKey);
    const mark = isQual ? "~" : isProv ? "*" : "";
    const meta = AXIS_META.get(axisKey);
    const axisLabel = meta ? meta.label : axisKey;
    const statusText = isQual
      ? "qualitative tier"
      : isProv
        ? "provisional benchmark tier"
        : "established benchmark tier";

    const cell = el(
      "span",
      {
        class: `tier-cell tier-${tier}`,
        title: `${axisLabel}: ${tier} (${statusText})`,
      },
      [tier, mark ? el("span", { class: "tier-mark", text: mark }) : null]
    );
    return cell;
  }

  function getActiveColumns() {
    let cols = (COLUMN_PRESETS[state.preset] || COLUMN_PRESETS.core).slice();
    if (state.preset !== "all") {
      const populated = cols.filter((k) => (axisStats.get(k)?.total || 0) > 0);
      if (populated.length > 0) cols = populated;
    }
    if (state.axis && !cols.includes(state.axis)) {
      cols.unshift(state.axis);
    }
    return cols;
  }

  function handleHeaderSort(sortKey) {
    if (state.sortKey === sortKey) {
      state.sortDir = state.sortDir === "desc" ? "asc" : "desc";
    } else {
      state.sortKey = sortKey;
      state.sortDir = sortKey === "name" || sortKey === "cost" ? "asc" : "desc";
    }
    syncSortSelect();
    syncUrlState();
    renderModels();
  }

  function syncSortSelect() {
    const candidate = AXIS_META.has(state.sortKey)
      ? `axis:${state.sortKey}:desc`
      : `${state.sortKey}:${state.sortDir}`;
    const hasOpt = Array.from(dom.sortSelect.options).some((o) => o.value === candidate);
    if (hasOpt) {
      dom.sortSelect.value = candidate;
    } else if (AXIS_META.has(state.sortKey)) {
      dom.sortSelect.value = `axis:${state.sortKey}:desc`;
    } else {
      dom.sortSelect.value = "frontier:desc";
    }
  }

  function buildDossierElement(model) {
    const panel = el("div", { class: "dossier-panel" });

    const leftCol = el("div", { class: "dossier-main" });
    const copyBtn = el("button", {
      type: "button",
      class: "copy-id-btn",
      text: model.cid,
      title: "Copy canonical model ID",
      onClick: (ev) => {
        ev.stopPropagation();
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(model.cid).then(() => {
            copyBtn.textContent = "Copied";
            window.setTimeout(() => {
              copyBtn.textContent = model.cid;
            }, 1400);
          });
        }
      },
    });

    leftCol.appendChild(
      el("div", { class: "dossier-head" }, [
        el("h3", { class: "dossier-title", text: model.name }),
        copyBtn,
      ])
    );

    if (model.summary) {
      leftCol.appendChild(el("p", { class: "dossier-summary", text: model.summary }));
    } else {
      leftCol.appendChild(
        el("p", {
          class: "dossier-empty-note",
          text: "No qualitative summary card checked in yet. Tiers below reflect deterministic benchmark rankings.",
        })
      );
    }

    if (model.effortNotes) {
      leftCol.appendChild(
        el("p", { class: "dossier-effort-note", text: model.effortNotes })
      );
    }

    const buildScopeItem = (k) => {
      const meta = AXIS_META.get(k);
      const st = model.scopes && model.scopes[k];
      return el("div", { class: "axis-item" }, [
        el("a", {
          class: "axis-link",
          href: `#rubric-axis-${k}`,
          text: meta ? meta.label : k,
          onClick: (ev) => {
            ev.preventDefault();
            ev.stopPropagation();
            openRubricSection(`rubric-axis-${k}`);
          },
        }),
        el("span", { class: "axis-item-right" }, [
          st
            ? el("span", {
                class: "axis-standing-meta",
                title: `Rank #${st.rank} of ${st.total}, derived index ${st.c.toFixed(1)} +/- ${(1.645 * st.se).toFixed(1)} (S cutoff ${st.s_cut.toFixed(1)})`,
                text: `#${st.rank}/${st.total} (${st.c.toFixed(1)})`,
              })
            : null,
          makeTierCell(model, k),
        ]),
      ]);
    };

    const domainKeys = RUBRIC.domains
      .map((d) => d.key)
      .filter((k) => model.domains[k] !== undefined);
    if (domainKeys.length > 0) {
      leftCol.appendChild(el("h4", { class: "dossier-subhead", text: "Task domains (Layer A)" }));
      leftCol.appendChild(el("div", { class: "axis-grid" }, domainKeys.map(buildScopeItem)));
    }

    const execKeys = RUBRIC.execution
      .map((e) => e.key)
      .filter((k) => model.execution[k] !== undefined);
    if (execKeys.length > 0) {
      leftCol.appendChild(el("h4", { class: "dossier-subhead", text: "Agentic execution (Layer B)" }));
      leftCol.appendChild(el("div", { class: "axis-grid" }, execKeys.map(buildScopeItem)));
    }

    if (model.evals && model.evals.length > 0) {
      leftCol.appendChild(
        el("h4", {
          class: "dossier-subhead",
          text: `How it compares on evaluations (${model.evals.length} independent suites)`,
        })
      );
      const tbody = el(
        "tbody",
        null,
        model.evals.map((evRow) => {
          const domLabels = (evRow.domains || [])
            .map((dk) => (dk === "global" ? "Overall" : AXIS_META.get(dk)?.short_label || dk))
            .join(", ");
          const pct = Math.max(0, Math.min(100, Number(evRow.pct) || 0));
          const fillClass =
            pct >= 90 ? "pct-fill is-top" : pct >= 65 ? "pct-fill is-high" : pct >= 30 ? "pct-fill is-mid" : "pct-fill";
          return el("tr", null, [
            el("td", { class: "eval-name", text: evRow.name }),
            el("td", { text: domLabels }),
            el("td", { class: "eval-num", text: evRow.effort }),
            el("td", { class: "eval-num", text: `#${evRow.rank} / ${evRow.total}` }),
            el(
              "td",
              null,
              el("div", { class: "pct-bar-cell", title: `${pct}th percentile among ${evRow.active_n} active 6-month models` }, [
                el("div", { class: "pct-track" }, el("div", { class: fillClass, style: `width:${pct}%` })),
                el("span", { class: "eval-num", text: `${pct}%` }),
              ])
            ),
          ]);
        })
      );
      leftCol.appendChild(
        el(
          "div",
          { class: "eval-table-wrap" },
          el("table", { class: "eval-table" }, [
            el(
              "thead",
              null,
              el("tr", null, [
                el("th", { scope: "col", text: "Evaluation" }),
                el("th", { scope: "col", text: "Axes" }),
                el("th", { scope: "col", text: "Effort" }),
                el("th", { scope: "col", text: "Overall rank" }),
                el("th", { scope: "col", text: "6m cohort pct" }),
              ])
            ),
            tbody,
          ])
        )
      );
    }

    // Right column: operational metadata, weights/local hardware, providers, efforts, behavioral traits
    const rightCol = el("div", { class: "dossier-side" });
    rightCol.appendChild(el("h4", { class: "dossier-subhead", text: "Operational and behavioral profile" }));

    const dl = el("dl", { class: "dossier-meta-list" });
    const addMetaRow = (label, valueNode) => {
      dl.appendChild(el("dt", { text: label }));
      dl.appendChild(el("dd", null, valueNode));
    };

    addMetaRow("Confidence", model.confidence);
    if (model.releaseDate) addMetaRow("Released", model.releaseDate);
    addMetaRow("Graded effort", el("code", { text: model.gradedEffort }));
    addMetaRow("Cost tier", model.costTier ? el("code", { text: model.costTier }) : "Unrated");

    if (model.openWeights) {
      const parts = [];
      if (model.paramsB !== null) {
        parts.push(model.paramsB >= 1000 ? `${(model.paramsB / 1000).toFixed(1)}T params` : `${model.paramsB}B params`);
      }
      if (model.localTier && LOCAL_TIER_LABELS[model.localTier]) {
        parts.push(LOCAL_TIER_LABELS[model.localTier]);
      }
      const weightText = parts.length ? `Open weights (${parts.join(", ")})` : "Open weights";
      const weightNode = model.weightsUrl
        ? el("span", null, [
            weightText,
            " ",
            el("a", {
              href: model.weightsUrl,
              target: "_blank",
              rel: "noopener",
              text: "Weights",
              onClick: (ev) => ev.stopPropagation(),
            }),
          ])
        : weightText;
      addMetaRow("Weights", weightNode);
    } else {
      addMetaRow("Weights", "Proprietary API");
    }

    if (model.license) addMetaRow("License", model.license);

    if (model.providers && model.providers.length > 0) {
      const priSet = new Set(PRIORITY_PROVIDERS);
      const sortedProvs = model.providers.slice().sort((a, b) => {
        const ai = priSet.has(a) ? PRIORITY_PROVIDERS.indexOf(a) : 999;
        const bi = priSet.has(b) ? PRIORITY_PROVIDERS.indexOf(b) : 999;
        if (ai !== bi) return ai - bi;
        return (providerNamesMap[a] || a).localeCompare(providerNamesMap[b] || b);
      });
      const shownCount = 8;
      const labels = sortedProvs.map((pid) => providerNamesMap[pid] || pid);
      if (labels.length <= shownCount) {
        addMetaRow("Providers", labels.join(", "));
      } else {
        const provWrap = el("span");
        const textSpan = el("span", { text: labels.slice(0, shownCount).join(", ") });
        let expandedProvs = false;
        const toggleBtn = el("button", {
          type: "button",
          class: "provider-more-btn",
          text: `+${labels.length - shownCount} more`,
          onClick: (ev) => {
            ev.stopPropagation();
            expandedProvs = !expandedProvs;
            textSpan.textContent = expandedProvs ? labels.join(", ") : labels.slice(0, shownCount).join(", ");
            toggleBtn.textContent = expandedProvs ? "Show fewer" : `+${labels.length - shownCount} more`;
          },
        });
        provWrap.appendChild(textSpan);
        provWrap.appendChild(toggleBtn);
        addMetaRow("Providers", provWrap);
      }
    }

    if (model.speed) addMetaRow("Speed", el("code", { text: model.speed }));
    if (model.verbosity) addMetaRow("Verbosity", el("code", { text: model.verbosity }));

    const recEntries = Object.entries(model.recommendedEfforts || {}).sort(([ka], [kb]) => {
      if (ka === "default") return -1;
      if (kb === "default") return 1;
      return ka.localeCompare(kb);
    });
    if (recEntries.length > 0) {
      const ul = el("ul", { class: "effort-list" });
      for (const [k, eff] of recEntries) {
        const label = k === "default" ? "default" : (AXIS_META.get(k)?.short_label || k);
        ul.appendChild(
          el("li", null, [label, ": ", el("code", { text: eff })])
        );
      }
      addMetaRow("Recommended", ul);
    }

    if (model.ergonomics.length > 0) {
      addMetaRow("Ergonomics", el("code", { text: model.ergonomics.join(", ") }));
    }
    if (model.calibration.length > 0) {
      addMetaRow("Calibration", el("code", { text: model.calibration.join(", ") }));
    }
    if (model.sources.length > 0) {
      addMetaRow("Feeds", el("code", { text: model.sources.join(", ") }));
    }
    if (model.aliases.length > 0) {
      addMetaRow("Aliases", el("code", { text: model.aliases.join(", ") }));
    }
    if (model.updatedAt) {
      addMetaRow("Updated", formatDateShort(model.updatedAt));
    }

    rightCol.appendChild(dl);
    panel.appendChild(leftCol);
    panel.appendChild(rightCol);
    return panel;
  }

  function renderTableHeader(cols) {
    const tr = el("tr");
    const makeTh = (label, sortKey, className, title) => {
      const isSorted = state.sortKey === sortKey;
      const ariaSort = isSorted
        ? state.sortDir === "asc"
          ? "ascending"
          : "descending"
        : "none";
      const indicator = isSorted ? (state.sortDir === "asc" ? "▲" : "▼") : "↕";
      return el(
        "th",
        {
          scope: "col",
          class: className,
          "aria-sort": ariaSort,
          title: title || `Sort by ${label}`,
        },
        el(
          "button",
          {
            type: "button",
            class: "th-sort-btn",
            onClick: () => handleHeaderSort(sortKey),
          },
          [label, el("span", { class: "sort-indicator", "aria-hidden": "true", text: indicator })]
        )
      );
    };

    tr.appendChild(makeTh("Model", "name", "col-model", "Sort alphabetically by model name"));
    tr.appendChild(makeTh("Effort", "effort", "col-effort", "Graded effort level"));
    tr.appendChild(makeTh("Cost", "cost", "col-cost", "3:1 blended token cost tier"));

    for (const axisKey of cols) {
      const meta = AXIS_META.get(axisKey);
      const shortLabel = meta ? meta.short_label : axisKey;
      const fullDesc = meta ? `${meta.label}: ${meta.scope}` : axisKey;
      tr.appendChild(makeTh(shortLabel, axisKey, "col-tier", fullDesc));
    }

    dom.capThead.replaceChildren(tr);
  }

  function toggleExpanded(cid) {
    state.expandedId = state.expandedId === cid ? null : cid;
    syncUrlState();
    renderModels();
  }

  function renderModels() {
    const filtered = sortModels(filterModels());
    const totalFiltered = filtered.length;
    const shown = filtered.slice(0, state.visibleLimit);
    const cols = getActiveColumns();

    dom.resetFilters.hidden = !activeFiltersExist();
    dom.filterTier.disabled = !state.axis;

    const scopeNoun =
      state.scope === "profiled"
        ? "profiled models"
        : state.scope === "benchmarked"
          ? "benchmarked models"
          : "models";
    if (totalFiltered === allModels.length) {
      dom.resultSummary.textContent = `Showing ${shown.length} of ${totalFiltered} models`;
    } else {
      dom.resultSummary.textContent = `Showing ${shown.length} of ${totalFiltered} matching ${scopeNoun} (${allModels.length} total)`;
    }

    if (totalFiltered === 0) {
      dom.capThead.replaceChildren();
      dom.capTbody.replaceChildren();
      dom.mobileLedger.replaceChildren();
      dom.emptyState.hidden = false;
      dom.paginationBar.hidden = true;
      return;
    }

    dom.emptyState.hidden = true;
    renderTableHeader(cols);

    // Desktop table rows
    const tbodyFrag = document.createDocumentFragment();
    for (const model of shown) {
      const expanded = state.expandedId === model.cid;
      const tr = el("tr", {
        class: expanded ? "model-row is-expanded" : "model-row",
        tabindex: "0",
        "aria-expanded": expanded ? "true" : "false",
        onClick: () => toggleExpanded(model.cid),
        onKeydown: (ev) => {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            toggleExpanded(model.cid);
          }
        },
      });

      const chevronSvg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      chevronSvg.setAttribute("class", "model-chevron");
      chevronSvg.setAttribute("width", "14");
      chevronSvg.setAttribute("height", "14");
      chevronSvg.setAttribute("viewBox", "0 0 14 14");
      chevronSvg.setAttribute("fill", "none");
      chevronSvg.setAttribute("aria-hidden", "true");
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", "M5.25 3.5L8.75 7L5.25 10.5");
      path.setAttribute("stroke", "currentColor");
      path.setAttribute("stroke-width", "1.5");
      path.setAttribute("stroke-linecap", "round");
      path.setAttribute("stroke-linejoin", "round");
      chevronSvg.appendChild(path);

      const modelTd = el("td", { class: "col-model" }, [
        el("div", { class: "model-cell-head" }, [
          el("span", { class: "model-name", text: model.name }),
          chevronSvg,
        ]),
        el("div", { class: "model-id-line" }, [
          el("span", { class: "model-cid", text: model.cid, title: model.cid }),
          el("span", {
            class:
              model.confidence === "established"
                ? "model-conf-text is-established"
                : "model-conf-text",
            text: model.confidence,
          }),
        ]),
        model.summary
          ? el("p", { class: "model-summary-preview", text: model.summary })
          : null,
      ]);
      tr.appendChild(modelTd);

      tr.appendChild(
        el("td", { class: "col-effort", text: model.gradedEffort === "default" ? "default" : model.gradedEffort })
      );
      tr.appendChild(
        el(
          "td",
          { class: "col-cost" },
          model.costTier || el("span", { class: "muted-dash", text: "-" })
        )
      );

      for (const axisKey of cols) {
        tr.appendChild(el("td", { class: "col-tier" }, makeTierCell(model, axisKey)));
      }

      tbodyFrag.appendChild(tr);

      if (expanded) {
        const dossierRow = el(
          "tr",
          { class: "dossier-row" },
          el("td", { colspan: String(cols.length + 3) }, buildDossierElement(model))
        );
        tbodyFrag.appendChild(dossierRow);
      }
    }
    dom.capTbody.replaceChildren(tbodyFrag);

    // Mobile ledger rows
    const mobileFrag = document.createDocumentFragment();
    for (const model of shown) {
      const expanded = state.expandedId === model.cid;
      const topAxes = cols.filter((k) => model.allAxes[k] !== undefined).slice(0, 6);
      if (topAxes.length === 0) {
        for (const k of Object.keys(model.allAxes).slice(0, 6)) {
          topAxes.push(k);
        }
      }

      const rowWrap = el("div", {
        class: expanded ? "mobile-row is-expanded" : "mobile-row",
      });

      const btn = el(
        "button",
        {
          type: "button",
          class: "mobile-row-btn",
          "aria-expanded": expanded ? "true" : "false",
          onClick: () => toggleExpanded(model.cid),
        },
        [
          el("div", { class: "mobile-row-top" }, [
            el("span", { class: "model-name", text: model.name }),
            el("span", { class: "mobile-row-meta" }, [
              model.gradedEffort,
              model.costTier ? ` ${model.costTier}` : "",
            ]),
          ]),
          el("div", { class: "model-id-line" }, [
            el("span", { class: "model-cid", text: model.cid }),
            el("span", {
              class:
                model.confidence === "established"
                  ? "model-conf-text is-established"
                  : "model-conf-text",
              text: model.confidence,
            }),
          ]),
          topAxes.length > 0
            ? el(
                "div",
                { class: "mobile-axes" },
                topAxes.map((k) =>
                  el("span", { class: "mobile-axis-pair" }, [
                    AXIS_META.get(k)?.short_label || k,
                    makeTierCell(model, k),
                  ])
                )
              )
            : null,
          model.summary
            ? el("p", { class: "model-summary-preview", text: model.summary })
            : null,
        ]
      );

      rowWrap.appendChild(btn);
      if (expanded) {
        rowWrap.appendChild(el("div", { class: "mobile-dossier" }, buildDossierElement(model)));
      }
      mobileFrag.appendChild(rowWrap);
    }
    dom.mobileLedger.replaceChildren(mobileFrag);

    // Pagination bar
    if (totalFiltered > shown.length) {
      const remaining = totalFiltered - shown.length;
      dom.paginationBar.hidden = false;
      dom.paginationInfo.textContent = `Showing ${shown.length} of ${totalFiltered} models`;
      dom.showMoreBtn.textContent = `Show ${Math.min(PAGE_SIZE, remaining)} more`;
    } else {
      dom.paginationBar.hidden = true;
    }
  }

  function jumpToAxisFilter(axisKey) {
    state.view = "models";
    state.axis = axisKey;
    state.minTier = "any";
    state.scope = "all";
    state.sortKey = axisKey;
    state.sortDir = "desc";
    state.expandedId = null;
    state.visibleLimit = PAGE_SIZE;

    if (COLUMN_PRESETS.core.includes(axisKey)) state.preset = "core";
    else if (COLUMN_PRESETS.execution.includes(axisKey)) state.preset = "execution";
    else if (COLUMN_PRESETS.research.includes(axisKey)) state.preset = "research";
    else state.preset = "all";

    syncControlsFromState();
    applyView("models");
    syncUrlState();
    renderModels();
    window.scrollTo(0, 0);
  }

  function openRubricSection(anchorId) {
    applyView("rubric");
    syncUrlState();
    window.requestAnimationFrame(() => {
      const target = document.getElementById(anchorId);
      if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }

  function buildAxisSpecTable(items) {
    const tbody = el("tbody");
    for (const item of items) {
      const st = axisStats.get(item.key) || { total: 0, S: 0 };
      const coverageCell =
        st.total > 0
          ? el("button", {
              type: "button",
              class: "spec-coverage-btn",
              text: `${st.total} rated (${st.S} S)`,
              title: `Filter models by ${item.label}`,
              onClick: () => jumpToAxisFilter(item.key),
            })
          : el("span", { class: "spec-uncalibrated", text: "Uncalibrated" });

      tbody.appendChild(
        el("tr", { id: `rubric-axis-${item.key}` }, [
          el("td", { class: "spec-axis-cell" }, [
            el("span", { class: "spec-axis-label", text: item.label }),
            el("code", { class: "spec-axis-key", text: item.key }),
          ]),
          el("td", { text: item.scope }),
          el("td", { text: item.s_criteria }),
          el("td", { text: item.abc_criteria }),
          el("td", null, coverageCell),
        ])
      );
    }

    return el(
      "div",
      { class: "spec-table-wrap" },
      el("table", { class: "spec-table" }, [
        el(
          "thead",
          null,
          el("tr", null, [
            el("th", { scope: "col", text: "Axis" }),
            el("th", { scope: "col", text: "Scope" }),
            el("th", { scope: "col", text: "S tier criteria" }),
            el("th", { scope: "col", text: "A / B / C differentiation" }),
            el("th", { scope: "col", text: "Coverage" }),
          ])
        ),
        tbody,
      ])
    );
  }

  function renderBenchmarksTable(container) {
    const q = state.benchSearch.trim().toLowerCase();
    const filtered = RUBRIC.benchmarks.filter((b) => {
      if (state.benchDomain && !b.domains.includes(state.benchDomain)) return false;
      if (q) {
        const hay = `${b.name} ${b.domains.join(" ")} ${b.scale_type}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    const countEl = document.getElementById("bench-count");
    if (countEl) {
      countEl.textContent = `${filtered.length} of ${RUBRIC.benchmarks.length} canonical benchmarks`;
    }

    const tbody = el("tbody");
    for (const b of filtered) {
      tbody.appendChild(
        el("tr", null, [
          el("td", { text: b.name }),
          el(
            "td",
            null,
            b.domains.map((d, idx) =>
              el("span", null, [
                idx > 0 ? ", " : null,
                el("code", { text: d }),
              ])
            )
          ),
          el("td", null, el("code", { text: b.scale_type })),
          el("td", { text: b.harness_sensitive ? "Yes" : "No" }),
        ])
      );
    }

    container.replaceChildren(
      el("table", { class: "spec-table" }, [
        el(
          "thead",
          null,
          el("tr", null, [
            el("th", { scope: "col", text: "Canonical benchmark" }),
            el("th", { scope: "col", text: "Mapped axes" }),
            el("th", { scope: "col", text: "Scale" }),
            el("th", { scope: "col", text: "Harness-sensitive" }),
          ])
        ),
        tbody,
      ])
    );
  }

  function renderRubric() {
    const frag = document.createDocumentFragment();

    // 1. Scale and principles
    const secScale = el("section", { class: "rubric-section", id: "rubric-scale" }, [
      el("h2", { text: "Tiers, confidence, and grading principles" }),
      el("p", {
        class: "rubric-prose",
        text: "Capabilities are projected onto discrete S, A, B, and C tiers on a reporting scale of (140, 10) calibrated against the rolling 6-month (180-day) active model cohort. Each model carries an overall confidence status (established or provisional) plus cell markers when an individual axis has thin benchmark evidence (*) or comes from cross-family qualitative synthesis (~).",
      }),
      el(
        "div",
        { class: "tier-scale-grid" },
        RUBRIC.tiers.map((t) =>
          el("div", { class: "tier-scale-item" }, [
            el("div", { class: "tier-scale-head" }, [
              el("span", { class: `tier-cell tier-${t.tier}`, text: t.tier }),
              el("span", { class: "tier-scale-band", text: t.band }),
            ]),
            el("p", { class: "tier-scale-desc", text: t.summary }),
          ])
        )
      ),
      el(
        "div",
        { class: "principles-list" },
        RUBRIC.principles.map((p) =>
          el("div", { class: "principle-item" }, [
            el("h3", { text: p.title }),
            el("p", { text: p.body }),
          ])
        )
      ),
    ]);
    frag.appendChild(secScale);

    // 2. Layer A: Task domains
    frag.appendChild(
      el("section", { class: "rubric-section", id: "rubric-domains" }, [
        el("h2", { text: "Layer A: Task domains (14)" }),
        el("p", {
          class: "rubric-prose",
          text: "Task domains measure what kinds of real engineering, research, design, and operational work a model completes reliably. Select any coverage count to filter and sort the model table by that domain.",
        }),
        buildAxisSpecTable(RUBRIC.domains),
      ])
    );

    // 3. Layer B: Agentic execution
    frag.appendChild(
      el("section", { class: "rubric-section", id: "rubric-execution" }, [
        el("h2", { text: "Layer B: Agentic execution (6)" }),
        el("p", {
          class: "rubric-prose",
          text: "Execution axes capture how reliably a model operates tools, interfaces, long contexts, multi-hour runs, and subagent delegation under late-2026 agentic workloads.",
        }),
        buildAxisSpecTable(RUBRIC.execution),
      ])
    );

    // 4. Layer C: Behavioral and operational profile
    const makeTraitList = (title, ownerNote, entries) =>
      el("div", null, [
        el("h3", { text: `${title} (${ownerNote})` }),
        el(
          "ul",
          { class: "trait-group-list" },
          entries.map((entry) =>
            el("li", null, [
              el("code", { class: "trait-key", text: entry.key }),
              el("span", { class: "trait-desc", text: entry.description }),
            ])
          )
        ),
      ]);

    frag.appendChild(
      el("section", { class: "rubric-section", id: "rubric-traits" }, [
        el("h2", { text: "Layer C: Behavioral and operational profile" }),
        el("p", {
          class: "rubric-prose",
          text: "Behavioral and operational traits use closed vocabularies to capture cost, throughput, verbosity, editing ergonomics, and calibration quirks that raw capability tiers hide.",
        }),
        el("div", { class: "trait-grid" }, [
          makeTraitList("Cost tier", "deterministic", RUBRIC.traits.cost_tier),
          makeTraitList("Speed", "deterministic", RUBRIC.traits.speed),
          makeTraitList("Verbosity", "qualitative card", RUBRIC.traits.verbosity),
          makeTraitList("Source tags", "compiled provenance", RUBRIC.sources_summary),
          makeTraitList("Ergonomics", "qualitative card", RUBRIC.traits.ergonomics),
          makeTraitList("Calibration", "qualitative card", RUBRIC.traits.calibration),
        ]),
      ])
    );

    // 5. Effort levels and sweet spots
    frag.appendChild(
      el("section", { class: "rubric-section", id: "rubric-efforts" }, [
        el("h2", { text: "Effort levels and sweet spots" }),
        el("p", {
          class: "rubric-prose",
          text: "Reasoning effort levels follow a shared enum across the dataset and downstream clients:",
        }),
        el(
          "div",
          { class: "effort-scale-row", "aria-label": "Valid effort levels" },
          RUBRIC.effort_levels.map((lvl) => el("span", { text: lvl }))
        ),
        el(
          "ul",
          { class: "rubric-bullets" },
          RUBRIC.effort_guidance.map((line) => el("li", { text: line }))
        ),
      ])
    );

    // 6. Benchmark coverage map
    const benchTableWrap = el("div", { class: "spec-table-wrap bench-table-wrap" });
    const benchSelect = el("select", {
      id: "bench-domain-filter",
      onChange: (ev) => {
        state.benchDomain = ev.target.value;
        renderBenchmarksTable(benchTableWrap);
      },
    });
    benchSelect.appendChild(el("option", { value: "", text: "All mapped axes" }));
    for (const item of [...RUBRIC.domains, ...RUBRIC.execution]) {
      if (item.key === "fast_grunt") continue;
      benchSelect.appendChild(el("option", { value: item.key, text: item.label }));
    }

    const benchSearch = el("input", {
      type: "search",
      id: "bench-search",
      placeholder: "Filter benchmarks...",
      onInput: (ev) => {
        state.benchSearch = ev.target.value;
        renderBenchmarksTable(benchTableWrap);
      },
    });

    const benchSearchIcon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    benchSearchIcon.setAttribute("class", "search-icon");
    benchSearchIcon.setAttribute("width", "16");
    benchSearchIcon.setAttribute("height", "16");
    benchSearchIcon.setAttribute("viewBox", "0 0 16 16");
    benchSearchIcon.setAttribute("fill", "none");
    benchSearchIcon.setAttribute("aria-hidden", "true");
    const c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    c.setAttribute("cx", "7");
    c.setAttribute("cy", "7");
    c.setAttribute("r", "4.75");
    c.setAttribute("stroke", "currentColor");
    c.setAttribute("stroke-width", "1.5");
    const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
    p.setAttribute("d", "M10.75 10.75L14 14");
    p.setAttribute("stroke", "currentColor");
    p.setAttribute("stroke-width", "1.5");
    p.setAttribute("stroke-linecap", "round");
    benchSearchIcon.appendChild(c);
    benchSearchIcon.appendChild(p);

    const benchSection = el("section", { class: "rubric-section", id: "rubric-benchmarks" }, [
      el("h2", { text: "Benchmark coverage map" }),
      el("p", {
        class: "rubric-prose",
        text: "Canonical benchmarks from rubric/benchmark_map.yaml map into Layer A and Layer B IRT scopes. Harness-sensitive evaluations are keyed separately by harness and variant to prevent cross-harness confounding. fast_grunt is excluded from IRT and computed deterministically from frozen price, speed, and capability-floor CDFs.",
      }),
      el("div", { class: "bench-filter-bar" }, [
        el("div", { class: "search-field" }, [benchSearchIcon, benchSearch]),
        el("div", { class: "select-field" }, [
          el("label", { for: "bench-domain-filter", text: "Axis" }),
          benchSelect,
        ]),
        el("span", { class: "bench-count", id: "bench-count" }),
      ]),
      benchTableWrap,
    ]);
    frag.appendChild(benchSection);

    // 7. Cross-family validation groups
    frag.appendChild(
      el("section", { class: "rubric-section", id: "rubric-families" }, [
        el("h2", { text: "Cross-family validation groups" }),
        el("p", {
          class: "rubric-prose",
          text: "To prevent self-grading, a qualitative card for any vendor slug inside one family must be audited and signed by a validator model from a different family.",
        }),
        el(
          "div",
          { class: "family-grid" },
          RUBRIC.vendor_families.map((grp) =>
            el("div", { class: "family-item" }, [
              el("div", { class: "family-name", text: grp.family }),
              el("div", { class: "family-members", text: grp.members.join(", ") }),
            ])
          )
        ),
      ])
    );

    dom.rubricContent.replaceChildren(frag);
    renderBenchmarksTable(benchTableWrap);

    // TOC sidebar metadata
    const modelCount = allModels.length || SITE_META.model_count || 0;
    const profiledCount = allModels.filter((m) => m.isProfiled).length || SITE_META.profiled_count || 0;
    const establishedCount =
      allModels.filter((m) => m.confidence === "established").length ||
      SITE_META.established_count ||
      0;
    const genAt = (rawDoc && rawDoc.generated_at) || SITE_META.generated_at || "";

    dom.rubricMeta.replaceChildren(
      el("div", { text: `Taxonomy ${RUBRIC.taxonomy_version}` }),
      el("div", { text: `${modelCount} compiled models` }),
      el("div", { text: `${establishedCount} established` }),
      el("div", { text: `${profiledCount} frontier cards` }),
      genAt ? el("div", { text: `Updated ${formatDateShort(genAt)}` }) : null
    );
  }

  function svgEl(tag, attrs, children) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v === null || v === undefined || v === false) continue;
        if (k === "text") node.textContent = String(v);
        else node.setAttribute(k, String(v));
      }
    }
    if (children) {
      for (const child of Array.isArray(children) ? children : [children]) {
        if (child) node.appendChild(child);
      }
    }
    return node;
  }

  const TIER_DOT_COLOR = {
    S: "#1B4FD8",
    A: "#0F7A5B",
    B: "#B07B18",
    C: "#7D889B",
  };

  function formatPrice(price) {
    if (price == null || price <= 0) return "Unpriced";
    if (price < 0.1) return `$${price.toFixed(3)}`;
    if (price < 1) return `$${price.toFixed(2)}`;
    if (price < 10) return Number.isInteger(price) ? `$${price}` : `$${price.toFixed(2)}`;
    return Number.isInteger(price) ? `$${price}` : `$${price.toFixed(1)}`;
  }

  function computeParetoPoints(points) {
    const ordered = points
      .slice()
      .sort((a, b) => a.price - b.price || b.c - a.c || a.id.localeCompare(b.id));
    const frontier = [];
    let bestC = -Infinity;
    for (const pt of ordered) {
      if (pt.c > bestC) {
        frontier.push(pt);
        bestC = pt.c;
      }
    }
    return frontier;
  }

  function activeFrontierFiltersExist() {
    const firstMo = allMonths[0] || "";
    const lastMo = allMonths[allMonths.length - 1] || "";
    const dateFiltered = Boolean(
      (state.frontierDateFrom && state.frontierDateFrom > firstMo) ||
        (state.frontierDateTo && state.frontierDateTo < lastMo)
    );
    return Boolean(
      state.frontierVendor ||
        state.frontierProvider ||
        state.frontierWeights ||
        dateFiltered
    );
  }

  function filterCategoryPoints(cat) {
    return (cat.points || []).filter((p) => {
      if (p.price == null || p.price <= 0) return false;
      if (state.frontierVendor && p.vendor !== state.frontierVendor) return false;
      if (state.frontierProvider && !(p.providers || []).includes(state.frontierProvider)) return false;
      if (!matchesWeightsFilter(p.open_weights, p.local_tier, state.frontierWeights)) return false;
      if (!matchesDateWindow(p.release_date, state.frontierDateFrom, state.frontierDateTo)) return false;
      return true;
    });
  }

  function openModelInExplorer(cid) {
    state.view = "models";
    state.search = "";
    state.vendor = "";
    state.provider = "";
    state.weights = "";
    state.axis = "";
    state.minTier = "any";
    state.cost = "";
    state.confidence = "";
    state.scope = "all";
    state.dateFrom = "";
    state.dateTo = "";
    state.expandedId = cid;
    state.visibleLimit = Math.max(PAGE_SIZE, allModels.length);
    syncControlsFromState();
    applyView("models");
    syncUrlState();
    renderModels();
    window.requestAnimationFrame(() => {
      const expanded = document.querySelector(".model-row.is-expanded, .mobile-row.is-expanded");
      if (expanded) expanded.scrollIntoView({ block: "center" });
    });
  }

  function buildPlotScales(points, cutoffs, bounds) {
    const paidPrices = points.filter((p) => p.price > 0).map((p) => p.price);

    const minPaid = paidPrices.length ? Math.min(...paidPrices) : 0.1;
    const maxPaid = paidPrices.length ? Math.max(...paidPrices) : 20;
    const logPaidMin = Math.min(Math.log10(0.1), Math.floor(Math.log10(minPaid) * 4) / 4 - 0.08);
    const logPaidMax = Math.max(Math.log10(24), Math.log10(maxPaid) + 0.16);
    const logMin = logPaidMin - 0.06;
    const logMax = logPaidMax;

    const cVals = points.map((p) => p.c);
    if (cutoffs) {
      for (const v of Object.values(cutoffs)) {
        if (typeof v === "number") cVals.push(v);
      }
    }
    const rawYMin = cVals.length ? Math.min(...cVals) : 120;
    const rawYMax = cVals.length ? Math.max(...cVals) : 160;
    const ySpan = Math.max(10, rawYMax - rawYMin);
    const yPadBottom = Math.max(2.5, ySpan * 0.08);
    const yPadTop = Math.max(6.0, ySpan * 0.16);
    const yMin = Math.floor((rawYMin - yPadBottom) / 5) * 5;
    const yMax = Math.ceil((rawYMax + yPadTop) / 5) * 5;

    const plotW = bounds.right - bounds.left;
    const plotH = bounds.bottom - bounds.top;

    const xOf = (price) => {
      const lx = Math.log10(Math.max(price, 0.001));
      return bounds.left + ((lx - logMin) / (logMax - logMin)) * plotW;
    };
    const yOf = (c) => bounds.bottom - ((c - yMin) / (yMax - yMin)) * plotH;

    return { logPaidMin, logMin, logMax, yMin, yMax, xOf, yOf };
  }

  function placeFrontierLabels(paretoPoints, scales, bounds) {
    // Reserve every Pareto dot's bounding box first so labels never sit on top of dots,
    // then place highest-capability labels first into open space cleanly above or below the curve.
    const candidates = paretoPoints.slice().sort((a, b) => b.c - a.c || b.price - a.price);
    const placedBoxes = paretoPoints.map((pt) => {
      const x = scales.xOf(pt.price);
      const y = scales.yOf(pt.c);
      return { x0: x - 8, y0: y - 8, x1: x + 8, y1: y + 8 };
    });
    const placements = [];

    const overlaps = (box) =>
      placedBoxes.some(
        (b) => !(box.x1 < b.x0 - 3 || box.x0 > b.x1 + 3 || box.y1 < b.y0 - 2 || box.y0 > b.y1 + 2)
      );

    for (const pt of candidates) {
      const px = scales.xOf(pt.price);
      const py = scales.yOf(pt.c);
      const label = pt.name.length > 22 ? pt.name.slice(0, 21) + "…" : pt.name;
      const w = Math.max(46, label.length * 6.7 + 8);
      const h = 15;

      const offsets = [
        { dx: -10, dy: -14, anchor: "end" },
        { dx: 10, dy: -14, anchor: "start" },
        { dx: -12, dy: -28, anchor: "end" },
        { dx: 12, dy: -28, anchor: "start" },
        { dx: 12, dy: 20, anchor: "start" },
        { dx: -12, dy: 20, anchor: "end" },
        { dx: -16, dy: -42, anchor: "end" },
        { dx: 16, dy: -42, anchor: "start" },
        { dx: 14, dy: 34, anchor: "start" },
        { dx: -14, dy: 34, anchor: "end" },
      ];

      let chosen = null;
      for (const off of offsets) {
        const tx = px + off.dx;
        const ty = py + off.dy;
        const x0 = off.anchor === "end" ? tx - w : tx;
        const x1 = off.anchor === "end" ? tx : tx + w;
        const y0 = ty - h + 3;
        const y1 = ty + 3;
        if (x0 < bounds.left + 2 || x1 > bounds.right - 2 || y0 < bounds.top + 2 || y1 > bounds.bottom - 2) {
          continue;
        }
        const box = { x0, y0, x1, y1 };
        if (!overlaps(box)) {
          chosen = { pt, px, py, tx, ty, anchor: off.anchor, label, box, needsLeader: Math.hypot(off.dx, off.dy) > 19 };
          break;
        }
      }

      if (chosen) {
        placedBoxes.push(chosen.box);
        placements.push(chosen);
      }
    }
    return placements;
  }

  function showFrontierTooltip(pt, isPareto, anchorX, anchorY, svgW, svgH) {
    const tip = dom.frontierTooltip;
    if (!tip) return;
    tip.replaceChildren(
      el("div", { class: "tooltip-name", text: pt.name }),
      el("div", { class: "tooltip-id", text: pt.id }),
      el("div", { class: "tooltip-grid" }, [
        el("span", { class: "tooltip-k", text: "Blended price" }),
        el("span", { class: "tooltip-v", text: `${formatPrice(pt.price)} / 1M` }),
        el("span", { class: "tooltip-k", text: "Capability" }),
        el("span", { class: "tooltip-v", text: `${pt.c.toFixed(1)} +/- ${(1.645 * pt.se).toFixed(1)}` }),
        el("span", { class: "tooltip-k", text: "Tier" }),
        el("span", { class: "tooltip-v", text: `${pt.tier}${pt.provisional ? " (provisional)" : ""}` }),
        el("span", { class: "tooltip-k", text: "Graded effort" }),
        el("span", { class: "tooltip-v", text: pt.effort }),
      ]),
      isPareto ? el("div", { class: "tooltip-pareto", text: "Pareto optimal (click to inspect)" }) : null
    );
    tip.hidden = false;

    const wrapRect = dom.frontierPlotWrap.getBoundingClientRect();
    const px = (anchorX / svgW) * wrapRect.width;
    const py = (anchorY / svgH) * wrapRect.height;
    const tipW = tip.offsetWidth || 230;
    const tipH = tip.offsetHeight || 120;
    const left = px + 16 + tipW > wrapRect.width ? Math.max(6, px - tipW - 14) : px + 14;
    const top = Math.max(6, Math.min(wrapRect.height - tipH - 6, py - tipH / 2));
    tip.style.left = `${left}px`;
    tip.style.top = `${top}px`;
  }

  function hideFrontierTooltip() {
    if (dom.frontierTooltip) dom.frontierTooltip.hidden = true;
  }

  function renderFeaturedFrontierChart(cat, points, pareto) {
    const svg = dom.frontierSvg;
    const W = 820;
    const H = 460;
    const bounds = { left: 64, right: W - 36, top: 20, bottom: H - 52 };
    const scales = buildPlotScales(points, cat.cutoffs, bounds);
    const paretoSet = new Set(pareto.map((p) => p.id));
    const nodes = [];

    // 1. S-tier shaded frontier zone
    if (cat.cutoffs && typeof cat.cutoffs.S === "number") {
      const yS = Math.max(bounds.top, Math.min(bounds.bottom, scales.yOf(cat.cutoffs.S)));
      if (yS > bounds.top) {
        nodes.push(
          svgEl("rect", {
            x: bounds.left,
            y: bounds.top,
            width: bounds.right - bounds.left,
            height: yS - bounds.top,
            fill: "#E3ECFF",
            "fill-opacity": "0.38",
          })
        );
      }
    }

    // 2. Vertical price ticks & gridlines
    const priceTicks = [0.05, 0.1, 0.25, 0.5, 1, 2, 4, 8, 16, 32, 64];

    for (const tick of priceTicks) {
      const lx = Math.log10(tick);
      if (lx < scales.logPaidMin - 0.02 || lx > scales.logMax + 0.02) continue;
      const x = scales.xOf(tick);
      nodes.push(svgEl("line", { x1: x, y1: bounds.top, x2: x, y2: bounds.bottom, class: "svg-grid-line" }));
      nodes.push(
        svgEl("text", {
          x,
          y: bounds.bottom + 18,
          "text-anchor": "middle",
          class: "svg-tick-text",
          text: formatPrice(tick),
        })
      );
    }

    // 3. Horizontal capability gridlines
    const yStep = scales.yMax - scales.yMin > 45 ? 10 : 5;
    for (let v = scales.yMin; v <= scales.yMax; v += yStep) {
      const y = scales.yOf(v);
      nodes.push(svgEl("line", { x1: bounds.left, y1: y, x2: bounds.right, y2: y, class: "svg-grid-line" }));
      nodes.push(
        svgEl("text", {
          x: bounds.left - 10,
          y: y + 4,
          "text-anchor": "end",
          class: "svg-tick-text",
          text: String(v),
        })
      );
    }

    // 4. Tier cutoff reference lines (S, A, B)
    for (const tierKey of ["S", "A", "B"]) {
      const val = cat.cutoffs && cat.cutoffs[tierKey];
      if (typeof val !== "number") continue;
      const y = scales.yOf(val);
      if (y < bounds.top || y > bounds.bottom) continue;
      nodes.push(
        svgEl("line", {
          x1: bounds.left,
          y1: y,
          x2: bounds.right,
          y2: y,
          class: tierKey === "S" ? "svg-cutoff-line is-s" : "svg-cutoff-line",
        })
      );
      nodes.push(
        svgEl("text", {
          x: bounds.right + 7,
          y: y + 4,
          class: tierKey === "S" ? "svg-cutoff-label is-s" : "svg-cutoff-label",
          text: tierKey,
        })
      );
    }

    // 5. Axes & titles
    nodes.push(svgEl("line", { x1: bounds.left, y1: bounds.bottom, x2: bounds.right, y2: bounds.bottom, class: "svg-axis-line" }));
    nodes.push(svgEl("line", { x1: bounds.left, y1: bounds.top, x2: bounds.left, y2: bounds.bottom, class: "svg-axis-line" }));
    nodes.push(
      svgEl("text", {
        x: (bounds.left + bounds.right) / 2,
        y: H - 10,
        "text-anchor": "middle",
        class: "svg-axis-title",
        text: "Blended price ($/1M tokens, 3:1 input-to-output, log scale)",
      })
    );
    nodes.push(
      svgEl("text", {
        x: 18,
        y: (bounds.top + bounds.bottom) / 2,
        "text-anchor": "middle",
        transform: `rotate(-90 18 ${(bounds.top + bounds.bottom) / 2})`,
        class: "svg-axis-title",
        text: "Derived capability index (140 +/- 10)",
      })
    );

    // 6. Pareto frontier envelope & polyline
    if (pareto.length >= 2) {
      const polyPts = pareto.map((p) => `${scales.xOf(p.price).toFixed(1)},${scales.yOf(p.c).toFixed(1)}`);
      const firstX = scales.xOf(pareto[0].price).toFixed(1);
      const lastX = scales.xOf(pareto[pareto.length - 1].price).toFixed(1);
      const areaD = `M ${firstX},${bounds.bottom} L ${polyPts.join(" L ")} L ${lastX},${bounds.bottom} Z`;
      nodes.push(svgEl("path", { d: areaD, class: "svg-frontier-area" }));
      nodes.push(svgEl("polyline", { points: polyPts.join(" "), class: "svg-frontier-line" }));
    }

    // 7. Optional 90% CI error bars
    if (state.frontierShowCi) {
      for (const pt of points) {
        const hw = 1.645 * pt.se;
        const x = scales.xOf(pt.price);
        const y1 = Math.max(bounds.top, scales.yOf(pt.c + hw));
        const y2 = Math.min(bounds.bottom, scales.yOf(pt.c - hw));
        nodes.push(
          svgEl("line", {
            x1: x,
            y1,
            x2: x,
            y2,
            class: "svg-ci-bar",
          })
        );
      }
    }

    // 8. Scatter points (dominated first, Pareto frontier on top)
    const drawOrder = points.slice().sort((a, b) => (paretoSet.has(a.id) ? 1 : 0) - (paretoSet.has(b.id) ? 1 : 0));

    for (const pt of drawOrder) {
      const isPareto = paretoSet.has(pt.id);
      const cx = scales.xOf(pt.price);
      const cy = scales.yOf(pt.c);
      const fill = TIER_DOT_COLOR[pt.tier] || "#7D889B";
      const r = isPareto ? 5.5 : 4.2;
      const opacity = isPareto ? 1 : 0.62;

      if (isPareto) {
        nodes.push(
          svgEl("circle", {
            cx,
            cy,
            r: r + 2.4,
            fill: "none",
            stroke: "#1B4FD8",
            "stroke-width": "1.25",
            "stroke-opacity": "0.45",
            "pointer-events": "none",
          })
        );
      }

      const dot = svgEl("circle", {
        cx,
        cy,
        r,
        fill,
        opacity,
        stroke: "#FFFFFF",
        "stroke-width": isPareto ? "1.75" : "0.9",
        class: "svg-point",
        tabindex: "0",
        role: "button",
        "aria-label": `${pt.name}, ${formatPrice(pt.price)} per million, capability ${pt.c.toFixed(1)}, tier ${pt.tier}`,
      });

      dot.addEventListener("mouseenter", () => showFrontierTooltip(pt, isPareto, cx, cy, W, H));
      dot.addEventListener("focus", () => showFrontierTooltip(pt, isPareto, cx, cy, W, H));
      dot.addEventListener("mouseleave", hideFrontierTooltip);
      dot.addEventListener("blur", hideFrontierTooltip);
      dot.addEventListener("click", () => openModelInExplorer(pt.id));
      dot.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          openModelInExplorer(pt.id);
        }
      });
      nodes.push(dot);
    }

    // 9. Collision-free direct labels on Pareto points
    const placements = placeFrontierLabels(pareto, scales, bounds);
    for (const pl of placements) {
      if (pl.needsLeader) {
        nodes.push(
          svgEl("line", {
            x1: pl.px,
            y1: pl.py,
            x2: pl.tx,
            y2: pl.ty - 3,
            class: "svg-label-leader",
            opacity: "0.7",
          })
        );
      }
      nodes.push(
        svgEl("text", {
          x: pl.tx,
          y: pl.ty,
          "text-anchor": pl.anchor,
          class: "svg-point-label",
          text: pl.label,
        })
      );
    }

    svg.replaceChildren(...nodes);
  }

  function renderMiniFrontierSvg(cat) {
    const W = 320;
    const H = 168;
    const bounds = { left: 32, right: W - 16, top: 10, bottom: H - 24 };
    const points = filterCategoryPoints(cat);
    const pareto = computeParetoPoints(points);
    const scales = buildPlotScales(points, cat.cutoffs, bounds);
    const paretoSet = new Set(pareto.map((p) => p.id));
    const nodes = [];

    if (cat.cutoffs && typeof cat.cutoffs.S === "number") {
      const yS = Math.max(bounds.top, Math.min(bounds.bottom, scales.yOf(cat.cutoffs.S)));
      if (yS > bounds.top) {
        nodes.push(
          svgEl("rect", {
            x: bounds.left,
            y: bounds.top,
            width: bounds.right - bounds.left,
            height: yS - bounds.top,
            fill: "#E3ECFF",
            "fill-opacity": "0.42",
          })
        );
        nodes.push(
          svgEl("line", {
            x1: bounds.left,
            y1: yS,
            x2: bounds.right,
            y2: yS,
            stroke: "#98B8FF",
            "stroke-width": "1",
            "stroke-dasharray": "3 3",
          })
        );
      }
    }

    nodes.push(svgEl("line", { x1: bounds.left, y1: bounds.bottom, x2: bounds.right, y2: bounds.bottom, class: "svg-axis-line" }));
    nodes.push(svgEl("line", { x1: bounds.left, y1: bounds.top, x2: bounds.left, y2: bounds.bottom, class: "svg-axis-line" }));

    for (const tick of [0.25, 1, 4, 16]) {
      const lx = Math.log10(tick);
      if (lx < scales.logPaidMin || lx > scales.logMax) continue;
      const x = scales.xOf(tick);
      nodes.push(svgEl("text", { x, y: H - 7, "text-anchor": "middle", class: "svg-tick-text", text: formatPrice(tick) }));
    }

    if (pareto.length >= 2) {
      const polyPts = pareto.map((p) => `${scales.xOf(p.price).toFixed(1)},${scales.yOf(p.c).toFixed(1)}`);
      const firstX = scales.xOf(pareto[0].price).toFixed(1);
      const lastX = scales.xOf(pareto[pareto.length - 1].price).toFixed(1);
      nodes.push(svgEl("path", { d: `M ${firstX},${bounds.bottom} L ${polyPts.join(" L ")} L ${lastX},${bounds.bottom} Z`, class: "svg-frontier-area" }));
      nodes.push(svgEl("polyline", { points: polyPts.join(" "), stroke: "#1B4FD8", fill: "none", "stroke-width": "1.8", "stroke-linejoin": "round" }));
    }

    for (const pt of points) {
      const isPareto = paretoSet.has(pt.id);
      nodes.push(
        svgEl("circle", {
          cx: scales.xOf(pt.price),
          cy: scales.yOf(pt.c),
          r: isPareto ? 3.2 : 2.2,
          fill: TIER_DOT_COLOR[pt.tier] || "#7D889B",
          opacity: isPareto ? 1 : 0.5,
          stroke: isPareto ? "#FFFFFF" : "none",
          "stroke-width": isPareto ? "1" : "0",
        })
      );
    }

    const svg = svgEl("svg", { class: "mini-svg", viewBox: `0 0 ${W} ${H}`, "aria-hidden": "true" }, nodes);
    return { svg, points, pareto };
  }

  function populateFrontierControls() {
    if (!frontierData || !Array.isArray(frontierData.categories)) return;
    providerNamesMap = { ...providerNamesMap, ...(frontierData.provider_names || {}) };
    const cats = frontierData.categories;
    if (!cats.some((c) => c.key === state.frontierCat) && cats.length > 0) {
      state.frontierCat = cats.find((c) => c.key === "software_eng")?.key || cats[0].key;
    }

    dom.frontierCatTabs.replaceChildren(
      ...cats.map((c) =>
        el("button", {
          type: "button",
          role: "tab",
          class: c.key === state.frontierCat ? "seg-option is-active" : "seg-option",
          "aria-selected": c.key === state.frontierCat ? "true" : "false",
          "data-fcat": c.key,
          text: c.short_label,
          onClick: () => {
            state.frontierCat = c.key;
            syncUrlState();
            renderFrontiers();
          },
        })
      )
    );

    dom.frontierCatSelect.replaceChildren(
      ...cats.map((c) => el("option", { value: c.key, text: c.label }))
    );
    dom.frontierCatSelect.value = state.frontierCat;

    const vendorCounts = new Map();
    const providerCounts = new Map();
    const seenIds = new Set();
    for (const c of cats) {
      for (const pt of c.points || []) {
        if (seenIds.has(pt.id)) continue;
        seenIds.add(pt.id);
        vendorCounts.set(pt.vendor, (vendorCounts.get(pt.vendor) || 0) + 1);
        for (const pid of pt.providers || []) {
          providerCounts.set(pid, (providerCounts.get(pid) || 0) + 1);
        }
      }
    }
    const sortedVendors = Array.from(vendorCounts.entries()).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
    dom.frontierVendor.replaceChildren(el("option", { value: "", text: "All labs" }));
    for (const [v, cnt] of sortedVendors) {
      dom.frontierVendor.appendChild(el("option", { value: v, text: `${v} (${cnt})` }));
    }
    dom.frontierVendor.value = state.frontierVendor;

    populateProviderSelect(dom.frontierProvider, providerCounts, providerNamesMap);
    dom.frontierProvider.value = state.frontierProvider;
  }

  function resetFrontierFilters() {
    state.frontierVendor = "";
    state.frontierProvider = "";
    state.frontierWeights = "";
    state.frontierDateFrom = "";
    state.frontierDateTo = "";
    syncUrlState();
    renderFrontiers();
  }

  function renderFrontiers() {
    if (!frontierData || !Array.isArray(frontierData.categories) || frontierData.categories.length === 0) {
      return;
    }
    const cats = frontierData.categories;
    const cat = cats.find((c) => c.key === state.frontierCat) || cats[0];
    state.frontierCat = cat.key;

    for (const btn of dom.frontierCatTabs.querySelectorAll("[data-fcat]")) {
      const active = btn.getAttribute("data-fcat") === cat.key;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    }
    dom.frontierCatSelect.value = cat.key;
    dom.frontierVendor.value = state.frontierVendor;
    dom.frontierProvider.value = state.frontierProvider;
    dom.frontierWeights.value = state.frontierWeights;
    dom.frontierShowCi.checked = state.frontierShowCi;
    dom.frontierReset.hidden = !activeFrontierFiltersExist();

    syncDateSliderUi(
      dom.frontierDateMin,
      dom.frontierDateMax,
      dom.frontierDateFill,
      dom.frontierDateLabel,
      dom.frontierDate6m,
      dom.frontierDateAll,
      state.frontierDateFrom,
      state.frontierDateTo
    );

    const points = filterCategoryPoints(cat);
    const pareto = computeParetoPoints(points);

    dom.frontierTitle.textContent = cat.label;
    dom.frontierScope.textContent = cat.scope;
    const unpricedNote =
      cat.unpriced_count > 0
        ? ` (${cat.unpriced_count} unpriced/local models excluded; see Models tab)`
        : "";
    dom.frontierStatus.textContent = `${points.length} paid API models plotted, ${pareto.length} on frontier${unpricedNote}`;

    hideFrontierTooltip();
    if (points.length === 0) {
      dom.frontierStage.hidden = true;
      dom.frontierEmpty.hidden = false;
    } else {
      dom.frontierStage.hidden = false;
      dom.frontierEmpty.hidden = true;
      renderFeaturedFrontierChart(cat, points, pareto);

      const cut = cat.cutoffs || {};
      const cutBits = ["S", "A", "B"]
        .filter((k) => typeof cut[k] === "number")
        .map((k) => `${k} >= ${cut[k].toFixed(1)}`);
      dom.frontierFootnote.textContent = `Derived Beta-IRT reporting scale (mean 140, SD 10 on rolling 6-month cohort). Cutoffs: ${cutBits.join(", ")}. Click any point to open its model dossier.`;

      // Pareto ladder table (cheapest to strongest)
      dom.ladderCount.textContent = `${pareto.length} models`;
      const ladderRows = pareto.map((pt) =>
        el(
          "tr",
          {
            class: "ladder-row",
            tabindex: "0",
            onClick: () => openModelInExplorer(pt.id),
            onKeydown: (ev) => {
              if (ev.key === "Enter" || ev.key === " ") {
                ev.preventDefault();
                openModelInExplorer(pt.id);
              }
            },
          },
          [
            el("td", null, [
              el("span", { class: "ladder-model-name", text: pt.name }),
              el("span", { class: "ladder-model-sub", text: `${pt.vendor} / ${pt.effort}` }),
            ]),
            el("td", { class: "num", text: formatPrice(pt.price) }),
            el("td", { class: "num", text: pt.c.toFixed(1) }),
            el(
              "td",
              { class: "center" },
              el("span", { class: `tier-cell tier-${pt.tier}`, text: `${pt.tier}${pt.provisional ? "*" : ""}` })
            ),
          ]
        )
      );
      dom.frontierLadderBody.replaceChildren(...ladderRows);

      const notes = [];
      if (cat.unpriced_count > 0) {
        notes.push(`${cat.unpriced_count} rated model${cat.unpriced_count === 1 ? "" : "s"} omitted without published API pricing.`);
      }
      if (activeFrontierFiltersExist()) {
        notes.push("Pareto frontier recomputed strictly over matching models.");
      }
      dom.ladderNote.textContent = notes.join(" ");
    }

    // Small-multiples overview grid across all calibrated categories
    const cards = cats.map((c) => {
      const { svg, points: cPts, pareto: cPareto } = renderMiniFrontierSvg(c);
      const top = cPareto.length ? cPareto[cPareto.length - 1] : null;
      const isSelected = c.key === cat.key;
      return el(
        "button",
        {
          type: "button",
          class: isSelected ? "mini-chart-card is-selected" : "mini-chart-card",
          onClick: () => {
            state.frontierCat = c.key;
            syncUrlState();
            renderFrontiers();
            window.scrollTo(0, 0);
          },
        },
        [
          el("div", { class: "mini-chart-head" }, [
            el("span", { class: "mini-chart-name", text: c.label }),
            el("span", { class: "mini-chart-count", text: `${cPts.length} models` }),
          ]),
          svg,
          el(
            "div",
            { class: "mini-chart-leader" },
            top
              ? ["Peak: ", el("strong", { text: top.name }), ` (${formatPrice(top.price)}/1M)`]
              : "No matching models under active filters"
          ),
        ]
      );
    });
    dom.frontierMultiples.replaceChildren(...cards);
  }

  function openCategoryInFrontiers(catKey) {
    state.frontierCat = catKey;
    state.frontierVendor = "";
    state.frontierProvider = "";
    state.frontierWeights = "";
    state.frontierDateFrom = "";
    state.frontierDateTo = "";
    applyView("frontiers");
    syncUrlState();
    window.scrollTo(0, 0);
  }

  function formatDayHeading(isoDate) {
    if (!isoDate || isoDate.length < 10) return isoDate || "";
    const parts = isoDate.slice(0, 10).split("-").map(Number);
    if (parts.length !== 3 || !parts[0] || !parts[1] || !parts[2]) return isoDate;
    return `${MONTH_NAMES[parts[1] - 1]} ${parts[2]}, ${parts[0]}`;
  }

  function formatOpenWeightsNote(item) {
    if (!item || !item.open_weights) return "";
    const parts = ["Open weights"];
    if (typeof item.params_b === "number") {
      parts.push(item.params_b >= 1000 ? `${(item.params_b / 1000).toFixed(1)}T` : `${item.params_b}B`);
    }
    if (item.local_tier && LOCAL_TIER_LABELS[item.local_tier]) {
      parts.push(LOCAL_TIER_LABELS[item.local_tier]);
    }
    return parts.join(" · ");
  }

  function activeUpdatesFiltersExist() {
    return Boolean(
      state.updatesFilter !== "all" ||
        state.updatesDay ||
        state.updatesCat ||
        state.updatesVendor ||
        state.updatesSearch.trim()
    );
  }

  function populateUpdatesControls() {
    if (!updatesData || !Array.isArray(updatesData.days)) return;
    const days = updatesData.days;

    dom.updatesDay.replaceChildren(el("option", { value: "", text: `All days (${days.length})` }));
    for (const d of days) {
      dom.updatesDay.appendChild(
        el("option", { value: d.date, text: `${formatDayHeading(d.date)} (${d.date})` })
      );
    }
    dom.updatesDay.value = state.updatesDay;

    const catMap = new Map();
    const vendorCounts = new Map();
    const bumpVendor = (v) => {
      if (!v) return;
      vendorCounts.set(v, (vendorCounts.get(v) || 0) + 1);
    };

    for (const d of days) {
      for (const pc of d.pareto_changes || []) {
        catMap.set(pc.key, pc.label);
        for (const row of [...(pc.entered || []), ...(pc.exited || [])]) bumpVendor(row.vendor);
      }
      for (const sc of d.spotlight_charts || []) {
        catMap.set(sc.key, sc.label);
      }
      for (const m of d.added_models || []) bumpVendor(m.vendor);
      for (const m of d.removed_models || []) bumpVendor(m.vendor);
      for (const g of d.gained_axes || []) bumpVendor(g.vendor);
      for (const sp of (d.tier_changes && d.tier_changes.s_promotions) || []) {
        catMap.set(sp.axis, sp.axis_label || sp.axis);
        bumpVendor(sp.vendor);
      }
      for (const pr of d.price_changes || []) bumpVendor(pr.vendor);
    }

    dom.updatesCategory.replaceChildren(el("option", { value: "", text: "All categories" }));
    const catOrder = ["global", ...RUBRIC.domains.map((x) => x.key), ...RUBRIC.execution.map((x) => x.key)];
    const sortedCats = Array.from(catMap.entries()).sort((a, b) => {
      const ia = catOrder.indexOf(a[0]);
      const ib = catOrder.indexOf(b[0]);
      if (ia !== -1 || ib !== -1) return (ia === -1 ? 999 : ia) - (ib === -1 ? 999 : ib);
      return a[1].localeCompare(b[1]);
    });
    for (const [k, label] of sortedCats) {
      dom.updatesCategory.appendChild(el("option", { value: k, text: label }));
    }
    dom.updatesCategory.value = state.updatesCat;

    dom.updatesVendor.replaceChildren(el("option", { value: "", text: "All labs" }));
    const sortedVendors = Array.from(vendorCounts.entries()).sort(
      (a, b) => b[1] - a[1] || a[0].localeCompare(b[0])
    );
    for (const [v, cnt] of sortedVendors) {
      dom.updatesVendor.appendChild(el("option", { value: v, text: `${v} (${cnt})` }));
    }
    dom.updatesVendor.value = state.updatesVendor;
  }

  function resetUpdatesFilters() {
    state.updatesFilter = "all";
    state.updatesDay = "";
    state.updatesCat = "";
    state.updatesVendor = "";
    state.updatesSearch = "";
    syncUrlState();
    renderUpdates();
  }

  function renderUpdateChartSvg(chartSpec, chartId) {
    const W = 720;
    const H = 286;
    const bounds = { left: 54, right: W - 32, top: 20, bottom: H - 44 };
    const curve = chartSpec.frontier_curve || [];
    const addedBelow = chartSpec.added_below || [];
    const allPts = [...curve, ...addedBelow];

    // Focus Y-axis on the active B/A/S frontier + highlighted models so deep C-tier outliers
    // (e.g. 1B tiny models at index ~47) do not compress the active frontier into a thin strip.
    const highlighted = allPts.filter((p) => p.is_new_model || p.is_entered);
    const bCut = chartSpec.cutoffs && typeof chartSpec.cutoffs.B === "number" ? chartSpec.cutoffs.B : 132;
    const minHighlightC = highlighted.length ? Math.min(...highlighted.map((p) => p.c)) : bCut;
    const focusFloor = Math.min(minHighlightC - 8, bCut - 8);
    const focusPts = allPts.filter((p) => p.c >= focusFloor);
    const scalePts = focusPts.length >= 2 ? focusPts : allPts;

    const scales = buildPlotScales(scalePts, chartSpec.cutoffs, bounds);
    const nodes = [];
    const clipId = `upd-clip-${String(chartId || chartSpec.key).replace(/[^a-zA-Z0-9_-]/g, "_")}`;

    nodes.push(
      svgEl(
        "defs",
        null,
        svgEl(
          "clipPath",
          { id: clipId },
          svgEl("rect", {
            x: bounds.left,
            y: bounds.top,
            width: bounds.right - bounds.left,
            height: bounds.bottom - bounds.top,
          })
        )
      )
    );

    // 1. S-tier ceiling shade
    if (chartSpec.cutoffs && typeof chartSpec.cutoffs.S === "number") {
      const yS = Math.max(bounds.top, Math.min(bounds.bottom, scales.yOf(chartSpec.cutoffs.S)));
      if (yS > bounds.top) {
        nodes.push(
          svgEl("rect", {
            x: bounds.left,
            y: bounds.top,
            width: bounds.right - bounds.left,
            height: yS - bounds.top,
            fill: "#E3ECFF",
            "fill-opacity": "0.35",
          })
        );
      }
    }

    // 2. Price ticks & gridlines
    for (const tick of [0.05, 0.1, 0.25, 0.5, 1, 2, 4, 8, 16, 32]) {
      const lx = Math.log10(tick);
      if (lx < scales.logPaidMin - 0.02 || lx > scales.logMax + 0.02) continue;
      const x = scales.xOf(tick);
      nodes.push(svgEl("line", { x1: x, y1: bounds.top, x2: x, y2: bounds.bottom, class: "svg-grid-line" }));
      nodes.push(
        svgEl("text", {
          x,
          y: bounds.bottom + 17,
          "text-anchor": "middle",
          class: "svg-tick-text",
          text: formatPrice(tick),
        })
      );
    }

    // 3. Capability gridlines (clean spacious step)
    const ySpan = scales.yMax - scales.yMin;
    const yStep = ySpan > 90 ? 25 : ySpan > 50 ? 20 : ySpan > 30 ? 10 : 5;
    for (let v = scales.yMin; v <= scales.yMax; v += yStep) {
      const y = scales.yOf(v);
      nodes.push(svgEl("line", { x1: bounds.left, y1: y, x2: bounds.right, y2: y, class: "svg-grid-line" }));
      nodes.push(
        svgEl("text", {
          x: bounds.left - 8,
          y: y + 4,
          "text-anchor": "end",
          class: "svg-tick-text",
          text: String(v),
        })
      );
    }

    // 4. Tier cutoffs (S, A, B)
    for (const tierKey of ["S", "A", "B"]) {
      const val = chartSpec.cutoffs && chartSpec.cutoffs[tierKey];
      if (typeof val !== "number") continue;
      const y = scales.yOf(val);
      if (y < bounds.top + 4 || y > bounds.bottom - 4) continue;
      nodes.push(
        svgEl("line", {
          x1: bounds.left,
          y1: y,
          x2: bounds.right,
          y2: y,
          class: tierKey === "S" ? "svg-cutoff-line is-s" : "svg-cutoff-line",
        })
      );
      nodes.push(
        svgEl("text", {
          x: bounds.right + 6,
          y: y + 4,
          class: tierKey === "S" ? "svg-cutoff-label is-s" : "svg-cutoff-label",
          text: tierKey,
        })
      );
    }

    // 5. Axes
    nodes.push(svgEl("line", { x1: bounds.left, y1: bounds.bottom, x2: bounds.right, y2: bounds.bottom, class: "svg-axis-line" }));
    nodes.push(svgEl("line", { x1: bounds.left, y1: bounds.top, x2: bounds.left, y2: bounds.bottom, class: "svg-axis-line" }));
    nodes.push(
      svgEl("text", {
        x: (bounds.left + bounds.right) / 2,
        y: H - 6,
        "text-anchor": "middle",
        class: "svg-axis-title",
        text: "Blended API price ($/1M tokens, log scale)",
      })
    );

    // 6. Clipped Pareto frontier envelope, polyline, and gap connectors
    const clippedNodes = [];
    if (curve.length >= 2) {
      const polyPts = curve.map((p) => `${scales.xOf(p.price).toFixed(1)},${scales.yOf(p.c).toFixed(1)}`);
      const firstX = scales.xOf(curve[0].price).toFixed(1);
      const lastX = scales.xOf(curve[curve.length - 1].price).toFixed(1);
      clippedNodes.push(
        svgEl("path", {
          d: `M ${firstX},${bounds.bottom} L ${polyPts.join(" L ")} L ${lastX},${bounds.bottom} Z`,
          class: "svg-frontier-area",
        })
      );
      clippedNodes.push(svgEl("polyline", { points: polyPts.join(" "), class: "svg-frontier-line" }));
    }

    for (const pt of addedBelow) {
      const domCandidates = curve.filter((fp) => fp.price <= pt.price + 1e-9);
      const domPt = domCandidates.length
        ? domCandidates.reduce((best, cur) => (cur.c > best.c ? cur : best), domCandidates[0])
        : null;
      if (domPt && domPt.c > pt.c) {
        const x = scales.xOf(pt.price);
        clippedNodes.push(
          svgEl("line", {
            x1: x,
            y1: scales.yOf(pt.c),
            x2: x,
            y2: scales.yOf(domPt.c),
            class: "svg-gap-line",
          })
        );
      }
    }
    nodes.push(svgEl("g", { "clip-path": `url(#${clipId})` }, clippedNodes));

    // 7. Visible points: existing frontier first, then entered frontier, then newly added on top
    const visiblePts = allPts.filter((p) => {
      const x = scales.xOf(p.price);
      const y = scales.yOf(p.c);
      return x >= bounds.left - 2 && x <= bounds.right + 2 && y >= bounds.top - 2 && y <= bounds.bottom + 2;
    });
    const drawPts = visiblePts.slice().sort((a, b) => {
      const ra = a.is_new_model ? 2 : a.is_entered ? 1 : 0;
      const rb = b.is_new_model ? 2 : b.is_entered ? 1 : 0;
      return ra - rb;
    });

    for (const pt of drawPts) {
      const cx = scales.xOf(pt.price);
      const cy = scales.yOf(pt.c);
      const isNew = Boolean(pt.is_new_model);
      const isEntered = Boolean(pt.is_entered);
      const fill = isNew ? "#C2410C" : isEntered ? "#1B4FD8" : "#64748B";
      const r = isNew ? 6.0 : isEntered ? 5.5 : 3.8;

      if (isNew || isEntered) {
        nodes.push(
          svgEl("circle", {
            cx,
            cy,
            r: r + 3.0,
            fill: "none",
            stroke: fill,
            "stroke-width": "1.5",
            "stroke-opacity": "0.45",
            "pointer-events": "none",
          })
        );
      }

      const dot = svgEl("circle", {
        cx,
        cy,
        r,
        fill,
        opacity: isNew || isEntered ? "1" : "0.78",
        stroke: "#FFFFFF",
        "stroke-width": isNew || isEntered ? "1.75" : "1.1",
        class: "svg-point",
        tabindex: "0",
        role: "button",
        "aria-label": `${pt.name}, ${formatPrice(pt.price)} per million, capability ${pt.c.toFixed(1)}, tier ${pt.tier}`,
      });
      dot.addEventListener("click", () => openModelInExplorer(pt.id));
      dot.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          openModelInExplorer(pt.id);
        }
      });
      nodes.push(dot);
    }

    // 8. Collision-free labels over visible points (newly added + newly entered + peak + budget anchor)
    const visibleCurve = curve.filter((p) => visiblePts.some((vp) => vp.id === p.id));
    const labelTargets = [];
    const seenLabel = new Set();
    const pushTarget = (pt) => {
      if (!pt || seenLabel.has(pt.id)) return;
      seenLabel.add(pt.id);
      labelTargets.push(pt);
    };
    for (const pt of addedBelow) {
      if (visiblePts.some((vp) => vp.id === pt.id)) pushTarget(pt);
    }
    for (const pt of visibleCurve) {
      if (pt.is_new_model || pt.is_entered) pushTarget(pt);
    }
    if (visibleCurve.length > 0) {
      pushTarget(visibleCurve[visibleCurve.length - 1]);
      pushTarget(visibleCurve[0]);
      if (visibleCurve.length >= 4) pushTarget(visibleCurve[Math.floor(visibleCurve.length / 2)]);
    }

    const placements = placeFrontierLabels(labelTargets, scales, bounds);
    for (const pl of placements) {
      const isHighlight = Boolean(pl.pt.is_new_model || pl.pt.is_entered);
      if (pl.needsLeader) {
        nodes.push(
          svgEl("line", {
            x1: pl.px,
            y1: pl.py,
            x2: pl.tx,
            y2: pl.ty - 3,
            class: "svg-label-leader",
            opacity: "0.7",
          })
        );
      }
      nodes.push(
        svgEl("text", {
          x: pl.tx,
          y: pl.ty,
          "text-anchor": pl.anchor,
          class: pl.pt.is_new_model
            ? "svg-point-label is-new"
            : isHighlight
              ? "svg-point-label is-entered"
              : "svg-point-label is-muted",
          text: pl.label,
        })
      );
    }

    return svgEl(
      "svg",
      {
        class: "update-chart-svg",
        viewBox: `0 0 ${W} ${H}`,
        role: "img",
        "aria-label": `${chartSpec.label} Pareto frontier placement chart`,
      },
      nodes
    );
  }

  function makeModelLinkBtn(cid, name) {
    return el("button", {
      type: "button",
      class: "inline-model-btn",
      text: name || cid,
      title: `Inspect ${cid} in Models`,
      onClick: () => openModelInExplorer(cid),
    });
  }

  function makeCategoryLinkBtn(catKey, label) {
    return el("button", {
      type: "button",
      class: "inline-cat-btn",
      text: label,
      title: `Open ${label} Pareto frontier`,
      onClick: () => openCategoryInFrontiers(catKey),
    });
  }

  function formatAddedPlacementNode(m) {
    const pos = m.global_position || { status: "unbenchmarked" };
    const pCats = m.pareto_categories || [];
    const nodes = [];

    if (pCats.length > 0) {
      nodes.push(el("strong", { class: "placement-strong", text: "On frontier: " }));
      pCats.forEach((pc, idx) => {
        if (idx > 0) nodes.push(", ");
        nodes.push(makeCategoryLinkBtn(pc.key, pc.short_label || pc.label));
        const rankNote =
          pc.band === "peak"
            ? ` (peak #${pc.frontier_rank}/${pc.frontier_total})`
            : ` (#${pc.frontier_rank}/${pc.frontier_total}, ${pc.band})`;
        nodes.push(el("span", { class: "placement-meta", text: rankNote }));
      });
      if (pos.status === "below_frontier" && typeof pos.gap_to_frontier === "number") {
        nodes.push(
          el("div", {
            class: "placement-sub",
            text: `Overall: ${pos.gap_to_frontier.toFixed(1)} pts below frontier (#${pos.rank}/${pos.total_plotted})`,
          })
        );
      }
      return el("div", { class: "placement-cell" }, nodes);
    }

    if (pos.status === "below_frontier") {
      const dom = pos.dominated_by;
      const gapText =
        typeof pos.gap_to_frontier === "number" ? `${pos.gap_to_frontier.toFixed(1)} pts below ` : "Below ";
      nodes.push(gapText);
      nodes.push(makeCategoryLinkBtn("global", "Overall frontier"));
      if (dom) {
        nodes.push(
          el("span", {
            class: "placement-meta",
            text: ` vs ${dom.name} (${formatPrice(dom.price)}, ${dom.c.toFixed(1)})`,
          })
        );
      }
      nodes.push(
        el("div", {
          class: "placement-sub",
          text: `Rank #${pos.rank} of ${pos.total_plotted} paid API models`,
        })
      );
      return el("div", { class: "placement-cell" }, nodes);
    }

    if (pos.status === "unpriced") {
      return el("div", { class: "placement-cell" }, [
        el("span", { class: "placement-muted", text: "Unpriced / local weights (excluded from cost frontier)" }),
      ]);
    }

    return el("div", { class: "placement-cell" }, [
      el("span", { class: "placement-muted", text: "Catalog entry, awaiting independent benchmarks" }),
    ]);
  }

  function renderUpdates() {
    for (const btn of dom.updatesFilterControl.querySelectorAll("[data-ufilter]")) {
      const active = btn.getAttribute("data-ufilter") === state.updatesFilter;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    }
    dom.updatesSearch.value = state.updatesSearch;
    dom.updatesDay.value = state.updatesDay;
    dom.updatesCategory.value = state.updatesCat;
    dom.updatesVendor.value = state.updatesVendor;
    dom.updatesReset.hidden = !activeUpdatesFiltersExist();

    if (!updatesData || !Array.isArray(updatesData.days)) {
      return;
    }

    const tokens = state.updatesSearch
      .trim()
      .toLowerCase()
      .split(/\s+/)
      .filter(Boolean);
    const matchText = (parts) => {
      if (!tokens.length) return true;
      const hay = parts.filter(Boolean).join(" ").toLowerCase();
      return tokens.every((t) => hay.includes(t));
    };
    const matchVendor = (v) => !state.updatesVendor || v === state.updatesVendor;
    const f = state.updatesFilter;
    const showAdded = f === "all" || f === "added";
    const showPareto = f === "all" || f === "pareto";
    const showTiers = f === "all" || f === "tiers";

    const dayNodes = [];
    for (const day of updatesData.days) {
      if (state.updatesDay && day.date !== state.updatesDay) continue;

      const added = showAdded
        ? (day.added_models || []).filter((m) => {
            if (!matchVendor(m.vendor)) return false;
            if (state.updatesCat) {
              const inP = (m.pareto_categories || []).some((c) => c.key === state.updatesCat);
              const inAxes = Boolean((m.rated_axes || {})[state.updatesCat]);
              const isGlobal = state.updatesCat === "global" && m.global_position && m.global_position.status !== "unbenchmarked";
              if (!inP && !inAxes && !isGlobal) return false;
            }
            return matchText([m.id, m.name, m.vendor]);
          })
        : [];

      const paretoChanges = showPareto
        ? (day.pareto_changes || [])
            .filter((pc) => !state.updatesCat || pc.key === state.updatesCat)
            .map((pc) => ({
              ...pc,
              entered: (pc.entered || []).filter(
                (r) => matchVendor(r.vendor) && matchText([r.id, r.name, r.vendor, pc.label, pc.key])
              ),
              exited: (pc.exited || []).filter(
                (r) => matchVendor(r.vendor) && matchText([r.id, r.name, r.vendor, pc.label, pc.key])
              ),
            }))
            .filter((pc) => pc.entered.length > 0 || pc.exited.length > 0)
        : [];

      const gainedAxes = (f === "all" || f === "added" || f === "tiers")
        ? (day.gained_axes || []).filter((g) => {
            if (!matchVendor(g.vendor)) return false;
            if (state.updatesCat && !((g.new_axes || {})[state.updatesCat])) return false;
            return matchText([g.id, g.name, g.vendor, ...Object.keys(g.new_axes || {})]);
          })
        : [];

      const sPromos = showTiers
        ? ((day.tier_changes && day.tier_changes.s_promotions) || []).filter((sp) => {
            if (!matchVendor(sp.vendor)) return false;
            if (state.updatesCat && sp.axis !== state.updatesCat) return false;
            return matchText([sp.id, sp.name, sp.vendor, sp.axis, sp.axis_label]);
          })
        : [];

      const priceChanges = showTiers
        ? (day.price_changes || []).filter((pr) => {
            if (!matchVendor(pr.vendor)) return false;
            if (state.updatesCat && state.updatesCat !== "global") return false;
            return matchText([pr.id, pr.name, pr.vendor]);
          })
        : [];

      const removed = showAdded
        ? (day.removed_models || []).filter((rm) => {
            if (!matchVendor(rm.vendor)) return false;
            if (state.updatesCat) return false;
            return matchText([rm.id, rm.name, rm.vendor]);
          })
        : [];

      const hasAnyContent =
        added.length > 0 ||
        paretoChanges.length > 0 ||
        gainedAxes.length > 0 ||
        sPromos.length > 0 ||
        priceChanges.length > 0 ||
        removed.length > 0;
      if (!hasAnyContent) continue;

      // Build available inline Pareto charts for this day (added spotlights first, then Pareto mover charts)
      const chartSpecsByKey = new Map();
      if (showAdded) {
        for (const sc of day.spotlight_charts || []) {
          if (state.updatesCat && sc.key !== state.updatesCat) continue;
          chartSpecsByKey.set(sc.key, sc);
        }
      }
      if (showPareto) {
        for (const pc of paretoChanges) {
          if (pc.entered.length > 0 && !chartSpecsByKey.has(pc.key) && (pc.frontier_curve || []).length >= 2) {
            chartSpecsByKey.set(pc.key, {
              key: pc.key,
              label: pc.label,
              short_label: pc.short_label,
              cutoffs: pc.cutoffs,
              frontier_curve: pc.frontier_curve,
              added_below: pc.added_below || [],
            });
          }
        }
      }
      const chartSpecs = Array.from(chartSpecsByKey.values());

      const sum = day.summary || {};
      const statBits = [];
      if (sum.added_count > 0) statBits.push(`+${sum.added_count} added`);
      if (sum.removed_count > 0) statBits.push(`-${sum.removed_count} removed`);
      if (sum.pareto_categories_changed > 0) {
        statBits.push(
          `${sum.pareto_entrants_count} Pareto entrant${sum.pareto_entrants_count === 1 ? "" : "s"} across ${sum.pareto_categories_changed} ${sum.pareto_categories_changed === 1 ? "category" : "categories"}`
        );
      }
      if (sum.s_promotions_count > 0) {
        statBits.push(`${sum.s_promotions_count} S-tier promotion${sum.s_promotions_count === 1 ? "" : "s"}`);
      }
      if (sum.price_changes_count > 0) {
        statBits.push(`${sum.price_changes_count} price change${sum.price_changes_count === 1 ? "" : "s"}`);
      }

      const dayArticle = el("article", { class: "update-day", id: `update-${day.date}` });

      // Day header
      dayArticle.appendChild(
        el("header", { class: "update-day-head" }, [
          el("div", { class: "update-day-title-row" }, [
            el("h2", { class: "update-day-title", text: formatDayHeading(day.date) }),
            el("span", {
              class: "update-day-meta",
              text: `${day.date} vs ${day.prev_date} · ${sum.model_count || 0} models`,
            }),
          ]),
          statBits.length > 0
            ? el("p", { class: "update-day-summary", text: statBits.join(" · ") })
            : null,
        ])
      );

      // Interactive per-day Pareto placement chart
      if (chartSpecs.length > 0 && !state.updatesVendor && !tokens.length) {
        let activeKey = updatesChartTabByDay.get(day.date);
        if (!activeKey || !chartSpecsByKey.has(activeKey)) {
          // Prefer a category with a newly added on-frontier model, else global, else first
          const addedOnFrontier = chartSpecs.find((s) =>
            (s.frontier_curve || []).some((p) => p.is_new_model)
          );
          activeKey = (addedOnFrontier || chartSpecs[0]).key;
          updatesChartTabByDay.set(day.date, activeKey);
        }
        const activeChart = chartSpecsByKey.get(activeKey) || chartSpecs[0];

        const chartTabs =
          chartSpecs.length > 1
            ? el(
                "div",
                { class: "segmented-control update-chart-tabs", role: "tablist", "aria-label": `Pareto charts for ${day.date}` },
                chartSpecs.map((spec) =>
                  el("button", {
                    type: "button",
                    role: "tab",
                    class: spec.key === activeChart.key ? "seg-option is-active" : "seg-option",
                    "aria-selected": spec.key === activeChart.key ? "true" : "false",
                    text: spec.short_label,
                    onClick: () => {
                      updatesChartTabByDay.set(day.date, spec.key);
                      renderUpdates();
                    },
                  })
                )
              )
            : null;

        const chartTitle =
          activeChart.key === "global"
            ? "Where models landed on the overall frontier"
            : `Where models landed: ${activeChart.label} frontier`;

        const curvePts = activeChart.frontier_curve || [];
        const ladderSnapshot = [];
        const seenSnap = new Set();
        // Show the active S/A/B frontier points + any newly added below-frontier point, highest first
        const topFrontier = curvePts
          .filter((p) => p.tier !== "C" || p.is_new_model || p.is_entered)
          .slice(-6)
          .reverse();
        for (const p of [...(activeChart.added_below || []), ...topFrontier]) {
          if (seenSnap.has(p.id)) continue;
          seenSnap.add(p.id);
          const idx = curvePts.findIndex((cp) => cp.id === p.id);
          const role = p.is_new_model
            ? idx >= 0
              ? idx === curvePts.length - 1
                ? "New · peak"
                : `New · #${idx + 1}/${curvePts.length}`
              : "New · below"
            : p.is_entered
              ? idx === curvePts.length - 1
                ? "Entered · peak"
                : `Entered · #${idx + 1}/${curvePts.length}`
              : idx === curvePts.length - 1
                ? "Peak"
                : `#${idx + 1}/${curvePts.length}`;
          ladderSnapshot.push({ pt: p, role });
        }

        const snapshotBody = el(
          "tbody",
          null,
          ladderSnapshot.map(({ pt, role }) =>
            el(
              "tr",
              {
                class: pt.is_new_model
                  ? "snapshot-row is-new"
                  : pt.is_entered
                    ? "snapshot-row is-entered"
                    : "snapshot-row",
              },
              [
                el("td", null, [
                  makeModelLinkBtn(pt.id, pt.name),
                  el("div", { class: "snapshot-role", text: role }),
                ]),
                el("td", { class: "num", text: formatPrice(pt.price) }),
                el("td", { class: "num", text: pt.c.toFixed(1) }),
                el(
                  "td",
                  { class: "center" },
                  el("span", { class: `tier-cell tier-${pt.tier}`, text: pt.tier })
                ),
              ]
            )
          )
        );

        dayArticle.appendChild(
          el("div", { class: "update-section update-chart-block" }, [
            el("div", { class: "update-chart-head" }, [
              el("h3", { class: "update-subhead", text: chartTitle }),
              el("div", { class: "update-chart-controls" }, [
                chartTabs,
                el("button", {
                  type: "button",
                  class: "text-action",
                  text: "Open full chart",
                  onClick: () => openCategoryInFrontiers(activeChart.key),
                }),
              ]),
            ]),
            el("div", { class: "update-chart-stage" }, [
              el("div", { class: "update-chart-wrap" }, renderUpdateChartSvg(activeChart, `${day.date}-${activeChart.key}`)),
              el("div", { class: "update-snapshot-wrap" }, [
                el("table", { class: "ladder-table update-snapshot-table" }, [
                  el(
                    "thead",
                    null,
                    el("tr", null, [
                      el("th", { scope: "col", text: "Frontier snapshot" }),
                      el("th", { scope: "col", class: "num", text: "$/1M" }),
                      el("th", { scope: "col", class: "num", text: "Index" }),
                      el("th", { scope: "col", class: "center", text: "Tier" }),
                    ])
                  ),
                  snapshotBody,
                ]),
              ]),
            ]),
          ])
        );
      }

      // Section A: Newly added models
      if (added.length > 0) {
        const tbody = el(
          "tbody",
          null,
          added.map((m) => {
            const gPos = m.global_position || {};
            const hasGlobal = gPos.status === "on_frontier" || gPos.status === "below_frontier";
            const owNote = formatOpenWeightsNote(m);
            return el("tr", null, [
              el("td", { class: "update-model-col" }, [
                el("div", null, makeModelLinkBtn(m.id, m.name)),
                el("div", { class: "update-model-id", text: m.id }),
                owNote ? el("div", { class: "update-model-note", text: owNote }) : null,
              ]),
              el("td", { class: "eval-num", text: formatPrice(m.price) }),
              el(
                "td",
                { class: "eval-num" },
                hasGlobal
                  ? el("span", { class: "axis-item-right" }, [
                      el("span", {
                        class: `tier-cell tier-${gPos.tier}`,
                        text: `${gPos.tier}${gPos.provisional ? "*" : ""}`,
                      }),
                      el("span", { text: gPos.c.toFixed(1) }),
                    ])
                  : el("span", { class: "muted-dash", text: "-" })
              ),
              el("td", null, formatAddedPlacementNode(m)),
            ]);
          })
        );

        dayArticle.appendChild(
          el("div", { class: "update-section" }, [
            el("h3", {
              class: "update-subhead",
              text: `Models added (${added.length})`,
            }),
            el(
              "div",
              { class: "update-table-wrap" },
              el("table", { class: "update-table" }, [
                el(
                  "thead",
                  null,
                  el("tr", null, [
                    el("th", { scope: "col", text: "Model" }),
                    el("th", { scope: "col", text: "$/1M" }),
                    el("th", { scope: "col", text: "Overall" }),
                    el("th", { scope: "col", text: "Pareto frontier placement" }),
                  ])
                ),
                tbody,
              ])
            ),
          ])
        );
      }

      // Section B: Pareto frontier moves
      if (paretoChanges.length > 0) {
        const pBody = el(
          "tbody",
          null,
          paretoChanges.map((pc) => {
            const enteredCell =
              pc.entered.length > 0
                ? el(
                    "ul",
                    { class: "pareto-move-list" },
                    pc.entered.map((r) => {
                      const deltaBit =
                        r.is_new_model
                          ? "new model"
                          : typeof r.prev_c === "number" && Math.abs(r.c - r.prev_c) >= 0.1
                            ? `${r.c - r.prev_c > 0 ? "+" : ""}${(r.c - r.prev_c).toFixed(1)} pts`
                            : "newly rated";
                      const posBit =
                        r.band === "peak"
                          ? `peak #${r.frontier_rank}/${r.frontier_total}`
                          : `#${r.frontier_rank}/${r.frontier_total}`;
                      return el("li", null, [
                        el("span", { class: "move-sign is-in", text: "+" }),
                        makeModelLinkBtn(r.id, r.name),
                        el("span", {
                          class: "move-meta",
                          text: ` (${formatPrice(r.price)}, ${r.tier} ${r.c.toFixed(1)}, ${posBit}, ${deltaBit})`,
                        }),
                      ]);
                    })
                  )
                : el("span", { class: "muted-dash", text: "-" });

            const exitedCell =
              pc.exited.length > 0
                ? el(
                    "ul",
                    { class: "pareto-move-list" },
                    pc.exited.map((r) => {
                      const reason = r.removed
                        ? "removed from catalog"
                        : r.dominated_by
                          ? `displaced by ${r.dominated_by.name}`
                          : "below frontier";
                      return el("li", null, [
                        el("span", { class: "move-sign is-out", text: "-" }),
                        r.removed
                          ? el("span", { class: "removed-name", text: r.name })
                          : makeModelLinkBtn(r.id, r.name),
                        el("span", { class: "move-meta", text: ` (${reason})` }),
                      ]);
                    })
                  )
                : el("span", { class: "muted-dash", text: "-" });

            return el("tr", null, [
              el("td", { class: "pareto-cat-col" }, makeCategoryLinkBtn(pc.key, pc.label)),
              el("td", null, enteredCell),
              el("td", null, exitedCell),
            ]);
          })
        );

        dayArticle.appendChild(
          el("div", { class: "update-section" }, [
            el("h3", {
              class: "update-subhead",
              text: `Pareto frontier shifts (${paretoChanges.length} ${paretoChanges.length === 1 ? "category" : "categories"})`,
            }),
            el(
              "div",
              { class: "update-table-wrap" },
              el("table", { class: "update-table" }, [
                el(
                  "thead",
                  null,
                  el("tr", null, [
                    el("th", { scope: "col", text: "Category" }),
                    el("th", { scope: "col", text: "Entered frontier" }),
                    el("th", { scope: "col", text: "Displaced from frontier" }),
                  ])
                ),
                pBody,
              ])
            ),
          ])
        );
      }

      // Section C: Compact secondary digest (new benchmark coverage, S-tier promotions, price moves, removals)
      const secondaryBlocks = [];

      if (gainedAxes.length > 0) {
        secondaryBlocks.push(
          el("div", { class: "update-digest-col" }, [
            el("h3", { class: "update-subhead", text: `New benchmark ratings (${gainedAxes.length})` }),
            el(
              "ul",
              { class: "update-compact-list" },
              gainedAxes.map((g) => {
                const axisText = Object.entries(g.new_axes || {})
                  .map(([k, t]) => `${AXIS_META.get(k)?.short_label || k} ${t}`)
                  .join(", ");
                const pNote =
                  g.pareto_entered && g.pareto_entered.length > 0
                    ? ` -> Pareto: ${g.pareto_entered.map((k) => AXIS_META.get(k)?.short_label || (k === "global" ? "Overall" : k)).join(", ")}`
                    : "";
                return el("li", null, [
                  makeModelLinkBtn(g.id, g.name),
                  el("span", { class: "move-meta", text: `: ${axisText}${pNote}` }),
                ]);
              })
            ),
          ])
        );
      }

      if (sPromos.length > 0) {
        secondaryBlocks.push(
          el("div", { class: "update-digest-col" }, [
            el("h3", { class: "update-subhead", text: `S-tier promotions (${sPromos.length})` }),
            el(
              "ul",
              { class: "update-compact-list" },
              sPromos.map((sp) => {
                const trans = sp.old_tier ? `${sp.old_tier} -> S` : "new S";
                return el("li", null, [
                  makeModelLinkBtn(sp.id, sp.name),
                  el("span", { class: "move-meta", text: ` on ${sp.axis_label} (` }),
                  el("code", { text: trans }),
                  el("span", { class: "move-meta", text: ")" }),
                ]);
              })
            ),
          ])
        );
      }

      if (priceChanges.length > 0) {
        secondaryBlocks.push(
          el("div", { class: "update-digest-col" }, [
            el("h3", { class: "update-subhead", text: `API price shifts >= 5% (${priceChanges.length})` }),
            el(
              "ul",
              { class: "update-compact-list" },
              priceChanges.map((pr) => {
                const sign = pr.pct_change > 0 ? "+" : "";
                return el("li", null, [
                  makeModelLinkBtn(pr.id, pr.name),
                  el("span", {
                    class: "move-meta",
                    text: `: ${formatPrice(pr.old_price)} -> ${formatPrice(pr.new_price)} (${sign}${pr.pct_change.toFixed(1)}%)`,
                  }),
                ]);
              })
            ),
          ])
        );
      }

      if (removed.length > 0) {
        secondaryBlocks.push(
          el("div", { class: "update-digest-col" }, [
            el("h3", { class: "update-subhead", text: `Removed from catalog (${removed.length})` }),
            el(
              "ul",
              { class: "update-compact-list" },
              removed.map((rm) =>
                el("li", null, [
                  el("span", { class: "removed-name", text: rm.name }),
                  el("span", { class: "move-meta", text: ` (${rm.id})` }),
                ])
              )
            ),
          ])
        );
      }

      if (secondaryBlocks.length > 0) {
        dayArticle.appendChild(
          el("div", { class: "update-section update-digest-grid" }, secondaryBlocks)
        );
      }

      dayNodes.push(dayArticle);
    }

    const totalDays = updatesData.days.length;
    const sinceText = updatesData.tracking_since ? ` (tracking since ${updatesData.tracking_since})` : "";
    if (totalDays === 0) {
      dom.updatesStatus.textContent = `Tracking started ${updatesData.tracking_since || "today"}; daily diffs will appear after the next refresh.`;
    } else if (dayNodes.length === totalDays) {
      dom.updatesStatus.textContent = `Showing ${dayNodes.length} daily ${dayNodes.length === 1 ? "refresh" : "refreshes"}${sinceText}`;
    } else {
      dom.updatesStatus.textContent = `Showing ${dayNodes.length} of ${totalDays} matching days${sinceText}`;
    }

    dom.updatesEmpty.hidden = dayNodes.length > 0;
    dom.updatesTimeline.replaceChildren(...dayNodes);
  }

  function applyView(viewName) {
    state.view =
      viewName === "rubric"
        ? "rubric"
        : viewName === "frontiers"
          ? "frontiers"
          : viewName === "updates"
            ? "updates"
            : "models";
    const isModels = state.view === "models";
    const isFrontiers = state.view === "frontiers";
    const isUpdates = state.view === "updates";
    const isRubric = state.view === "rubric";

    dom.viewModels.hidden = !isModels;
    dom.viewFrontiers.hidden = !isFrontiers;
    dom.viewUpdates.hidden = !isUpdates;
    dom.viewRubric.hidden = !isRubric;

    dom.tabModels.classList.toggle("is-active", isModels);
    dom.tabModels.setAttribute("aria-selected", isModels ? "true" : "false");
    dom.tabFrontiers.classList.toggle("is-active", isFrontiers);
    dom.tabFrontiers.setAttribute("aria-selected", isFrontiers ? "true" : "false");
    dom.tabUpdates.classList.toggle("is-active", isUpdates);
    dom.tabUpdates.setAttribute("aria-selected", isUpdates ? "true" : "false");
    dom.tabRubric.classList.toggle("is-active", isRubric);
    dom.tabRubric.setAttribute("aria-selected", isRubric ? "true" : "false");

    if (isFrontiers) {
      renderFrontiers();
    } else if (isUpdates) {
      renderUpdates();
    }
  }

  function syncControlsFromState() {
    dom.filterSearch.value = state.search;
    dom.filterVendor.value = state.vendor;
    dom.filterProvider.value = state.provider;
    dom.filterWeights.value = state.weights;
    dom.filterAxis.value = state.axis;
    dom.filterTier.value = state.minTier;
    dom.filterTier.disabled = !state.axis;
    dom.filterCost.value = state.cost;
    dom.filterConfidence.value = state.confidence;

    syncDateSliderUi(
      dom.modelsDateMin,
      dom.modelsDateMax,
      dom.modelsDateFill,
      dom.modelsDateLabel,
      dom.modelsDate6m,
      dom.modelsDateAll,
      state.dateFrom,
      state.dateTo
    );

    for (const btn of dom.scopeControl.querySelectorAll("[data-scope]")) {
      const active = btn.getAttribute("data-scope") === state.scope;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    }

    for (const btn of dom.presetControl.querySelectorAll("[data-preset]")) {
      const active = btn.getAttribute("data-preset") === state.preset;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    }

    syncSortSelect();
  }

  function readUrlState() {
    const params = new URLSearchParams(window.location.search);
    const hash = window.location.hash || "";

    if (params.get("view") === "rubric" || hash.startsWith("#rubric")) {
      state.view = "rubric";
    } else if (params.get("view") === "frontiers" || hash.startsWith("#frontiers")) {
      state.view = "frontiers";
    } else if (params.get("view") === "updates" || hash.startsWith("#updates") || hash.startsWith("#update-")) {
      state.view = "updates";
    }
    if (["all", "added", "pareto", "tiers"].includes(params.get("uf") || "")) {
      state.updatesFilter = params.get("uf");
    }
    if (params.get("uday")) state.updatesDay = params.get("uday");
    if (params.get("ucat")) state.updatesCat = params.get("ucat");
    if (params.get("uvendor")) state.updatesVendor = params.get("uvendor");
    if (params.get("uq")) state.updatesSearch = params.get("uq");
    if (params.get("cat")) state.frontierCat = params.get("cat");
    if (params.get("fvendor")) state.frontierVendor = params.get("fvendor");
    if (params.get("fprovider")) state.frontierProvider = params.get("fprovider");
    if (params.get("fweights")) state.frontierWeights = params.get("fweights");
    if (params.get("ffrom")) state.frontierDateFrom = params.get("ffrom");
    if (params.get("fto")) state.frontierDateTo = params.get("fto");
    if (params.get("fci") === "1") state.frontierShowCi = true;

    if (params.get("q")) state.search = params.get("q");
    if (params.get("vendor")) state.vendor = params.get("vendor");
    if (params.get("provider")) state.provider = params.get("provider");
    if (params.get("weights")) state.weights = params.get("weights");
    if (params.get("from")) state.dateFrom = params.get("from");
    if (params.get("to")) state.dateTo = params.get("to");
    if (params.get("axis") && AXIS_META.has(params.get("axis"))) {
      state.axis = params.get("axis");
    }
    if (["any", "S", "A", "B"].includes(params.get("tier") || "")) {
      state.minTier = params.get("tier");
    }
    if (["$", "$$", "$$$", "$$$$", "budget"].includes(params.get("cost") || "")) {
      state.cost = params.get("cost");
    }
    if (["established", "provisional"].includes(params.get("confidence") || "")) {
      state.confidence = params.get("confidence");
    }
    if (["all", "benchmarked", "profiled"].includes(params.get("scope") || "")) {
      state.scope = params.get("scope");
    }
    if (Object.prototype.hasOwnProperty.call(COLUMN_PRESETS, params.get("cols") || "")) {
      state.preset = params.get("cols");
    }
    const sortParam = params.get("sort");
    if (
      sortParam &&
      (["frontier", "name", "cost", "effort", "coverage", "released", "updated"].includes(sortParam) ||
        AXIS_META.has(sortParam))
    ) {
      state.sortKey = sortParam;
    }
    if (["asc", "desc"].includes(params.get("dir") || "")) {
      state.sortDir = params.get("dir");
    }
    if (hash.startsWith("#model=")) {
      state.expandedId = decodeURIComponent(hash.slice("#model=".length));
    }
  }

  function syncUrlState() {
    const params = new URLSearchParams();
    const firstMo = allMonths[0] || "";
    const lastMo = allMonths[allMonths.length - 1] || "";

    if (state.view === "rubric") {
      params.set("view", "rubric");
    } else if (state.view === "updates") {
      params.set("view", "updates");
      if (state.updatesFilter && state.updatesFilter !== "all") params.set("uf", state.updatesFilter);
      if (state.updatesDay) params.set("uday", state.updatesDay);
      if (state.updatesCat) params.set("ucat", state.updatesCat);
      if (state.updatesVendor) params.set("uvendor", state.updatesVendor);
      if (state.updatesSearch.trim()) params.set("uq", state.updatesSearch.trim());
    } else if (state.view === "frontiers") {
      params.set("view", "frontiers");
      if (state.frontierCat && state.frontierCat !== "software_eng") {
        params.set("cat", state.frontierCat);
      }
      if (state.frontierVendor) params.set("fvendor", state.frontierVendor);
      if (state.frontierProvider) params.set("fprovider", state.frontierProvider);
      if (state.frontierWeights) params.set("fweights", state.frontierWeights);
      if (state.frontierDateFrom && state.frontierDateFrom > firstMo) params.set("ffrom", state.frontierDateFrom);
      if (state.frontierDateTo && state.frontierDateTo < lastMo) params.set("fto", state.frontierDateTo);
      if (state.frontierShowCi) params.set("fci", "1");
    } else {
      if (state.search.trim()) params.set("q", state.search.trim());
      if (state.vendor) params.set("vendor", state.vendor);
      if (state.provider) params.set("provider", state.provider);
      if (state.weights) params.set("weights", state.weights);
      if (state.dateFrom && state.dateFrom > firstMo) params.set("from", state.dateFrom);
      if (state.dateTo && state.dateTo < lastMo) params.set("to", state.dateTo);
      if (state.axis) {
        params.set("axis", state.axis);
        if (state.minTier !== "any") params.set("tier", state.minTier);
      }
      if (state.cost) params.set("cost", state.cost);
      if (state.confidence) params.set("confidence", state.confidence);
      if (state.scope !== "all") params.set("scope", state.scope);
      if (state.preset !== "core") params.set("cols", state.preset);
      if (state.sortKey !== "frontier" || state.sortDir !== "desc") {
        params.set("sort", state.sortKey);
        params.set("dir", state.sortDir);
      }
    }

    const qs = params.toString();
    const hash =
      state.view === "models" && state.expandedId
        ? `#model=${encodeURIComponent(state.expandedId)}`
        : state.view === "rubric"
          ? "#rubric"
          : state.view === "frontiers"
            ? "#frontiers"
            : state.view === "updates"
              ? "#updates"
              : "";
    const nextUrl = `${window.location.pathname}${qs ? "?" + qs : ""}${hash}`;
    window.history.replaceState(null, "", nextUrl);
  }

  function resetAllFilters() {
    state.search = "";
    state.vendor = "";
    state.provider = "";
    state.weights = "";
    state.axis = "";
    state.minTier = "any";
    state.cost = "";
    state.confidence = "";
    state.scope = "all";
    state.dateFrom = "";
    state.dateTo = "";
    state.visibleLimit = PAGE_SIZE;
    syncControlsFromState();
    syncUrlState();
    renderModels();
  }

  function bindEvents() {
    dom.tabModels.addEventListener("click", () => {
      applyView("models");
      syncUrlState();
    });
    dom.tabFrontiers.addEventListener("click", () => {
      applyView("frontiers");
      syncUrlState();
    });
    dom.tabUpdates.addEventListener("click", () => {
      applyView("updates");
      syncUrlState();
    });
    dom.tabRubric.addEventListener("click", () => {
      applyView("rubric");
      syncUrlState();
    });

    dom.updatesFilterControl.addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-ufilter]");
      if (!btn) return;
      state.updatesFilter = btn.getAttribute("data-ufilter") || "all";
      syncUrlState();
      renderUpdates();
    });
    dom.updatesSearch.addEventListener("input", (ev) => {
      state.updatesSearch = ev.target.value;
      syncUrlState();
      renderUpdates();
    });
    dom.updatesDay.addEventListener("change", (ev) => {
      state.updatesDay = ev.target.value;
      syncUrlState();
      renderUpdates();
      window.scrollTo(0, 0);
    });
    dom.updatesCategory.addEventListener("change", (ev) => {
      state.updatesCat = ev.target.value;
      syncUrlState();
      renderUpdates();
    });
    dom.updatesVendor.addEventListener("change", (ev) => {
      state.updatesVendor = ev.target.value;
      syncUrlState();
      renderUpdates();
    });
    dom.updatesReset.addEventListener("click", resetUpdatesFilters);
    dom.updatesEmptyReset.addEventListener("click", resetUpdatesFilters);

    dom.frontierCatSelect.addEventListener("change", (ev) => {
      state.frontierCat = ev.target.value;
      syncUrlState();
      renderFrontiers();
    });
    dom.frontierVendor.addEventListener("change", (ev) => {
      state.frontierVendor = ev.target.value;
      syncUrlState();
      renderFrontiers();
    });
    dom.frontierProvider.addEventListener("change", (ev) => {
      state.frontierProvider = ev.target.value;
      syncUrlState();
      renderFrontiers();
    });
    dom.frontierWeights.addEventListener("change", (ev) => {
      state.frontierWeights = ev.target.value;
      syncUrlState();
      renderFrontiers();
    });
    dom.frontierShowCi.addEventListener("change", (ev) => {
      state.frontierShowCi = Boolean(ev.target.checked);
      syncUrlState();
      renderFrontiers();
    });
    dom.frontierReset.addEventListener("click", resetFrontierFilters);
    dom.frontierEmptyReset.addEventListener("click", resetFrontierFilters);

    const onFrontierDateInput = (which) => {
      if (!allMonths.length) return;
      let lo = parseInt(dom.frontierDateMin.value, 10);
      let hi = parseInt(dom.frontierDateMax.value, 10);
      if (lo > hi) {
        if (which === "min") hi = lo;
        else lo = hi;
      }
      state.frontierDateFrom = lo > 0 ? allMonths[lo] : "";
      state.frontierDateTo = hi < allMonths.length - 1 ? allMonths[hi] : "";
      syncUrlState();
      renderFrontiers();
    };
    dom.frontierDateMin.addEventListener("input", () => onFrontierDateInput("min"));
    dom.frontierDateMax.addEventListener("input", () => onFrontierDateInput("max"));
    dom.frontierDate6m.addEventListener("click", () => {
      state.frontierDateFrom = sixMonthsAgoMonth();
      state.frontierDateTo = "";
      syncUrlState();
      renderFrontiers();
    });
    dom.frontierDateAll.addEventListener("click", () => {
      state.frontierDateFrom = "";
      state.frontierDateTo = "";
      syncUrlState();
      renderFrontiers();
    });

    for (const link of document.querySelectorAll("[data-nav-view]")) {
      link.addEventListener("click", (ev) => {
        ev.preventDefault();
        const targetView = link.getAttribute("data-nav-view");
        applyView(targetView);
        syncUrlState();
        window.scrollTo(0, 0);
      });
    }

    dom.filterSearch.addEventListener("input", (ev) => {
      state.search = ev.target.value;
      state.visibleLimit = PAGE_SIZE;
      syncUrlState();
      renderModels();
    });

    dom.filterVendor.addEventListener("change", (ev) => {
      state.vendor = ev.target.value;
      state.visibleLimit = PAGE_SIZE;
      syncUrlState();
      renderModels();
    });

    dom.filterProvider.addEventListener("change", (ev) => {
      state.provider = ev.target.value;
      state.visibleLimit = PAGE_SIZE;
      syncUrlState();
      renderModels();
    });

    dom.filterWeights.addEventListener("change", (ev) => {
      state.weights = ev.target.value;
      state.visibleLimit = PAGE_SIZE;
      syncUrlState();
      renderModels();
    });

    const onModelsDateInput = (which) => {
      if (!allMonths.length) return;
      let lo = parseInt(dom.modelsDateMin.value, 10);
      let hi = parseInt(dom.modelsDateMax.value, 10);
      if (lo > hi) {
        if (which === "min") hi = lo;
        else lo = hi;
      }
      state.dateFrom = lo > 0 ? allMonths[lo] : "";
      state.dateTo = hi < allMonths.length - 1 ? allMonths[hi] : "";
      state.visibleLimit = PAGE_SIZE;
      syncControlsFromState();
      syncUrlState();
      renderModels();
    };
    dom.modelsDateMin.addEventListener("input", () => onModelsDateInput("min"));
    dom.modelsDateMax.addEventListener("input", () => onModelsDateInput("max"));
    dom.modelsDate6m.addEventListener("click", () => {
      state.dateFrom = sixMonthsAgoMonth();
      state.dateTo = "";
      state.visibleLimit = PAGE_SIZE;
      syncControlsFromState();
      syncUrlState();
      renderModels();
    });
    dom.modelsDateAll.addEventListener("click", () => {
      state.dateFrom = "";
      state.dateTo = "";
      state.visibleLimit = PAGE_SIZE;
      syncControlsFromState();
      syncUrlState();
      renderModels();
    });

    dom.filterAxis.addEventListener("change", (ev) => {
      state.axis = ev.target.value;
      if (!state.axis) state.minTier = "any";
      state.visibleLimit = PAGE_SIZE;
      syncUrlState();
      renderModels();
    });

    dom.filterTier.addEventListener("change", (ev) => {
      state.minTier = ev.target.value;
      state.visibleLimit = PAGE_SIZE;
      syncUrlState();
      renderModels();
    });

    dom.filterCost.addEventListener("change", (ev) => {
      state.cost = ev.target.value;
      state.visibleLimit = PAGE_SIZE;
      syncUrlState();
      renderModels();
    });

    dom.filterConfidence.addEventListener("change", (ev) => {
      state.confidence = ev.target.value;
      state.visibleLimit = PAGE_SIZE;
      syncUrlState();
      renderModels();
    });

    dom.scopeControl.addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-scope]");
      if (!btn) return;
      state.scope = btn.getAttribute("data-scope");
      state.visibleLimit = PAGE_SIZE;
      syncControlsFromState();
      syncUrlState();
      renderModels();
    });

    dom.presetControl.addEventListener("click", (ev) => {
      const btn = ev.target.closest("[data-preset]");
      if (!btn) return;
      state.preset = btn.getAttribute("data-preset");
      syncControlsFromState();
      syncUrlState();
      renderModels();
    });

    dom.sortSelect.addEventListener("change", (ev) => {
      const raw = ev.target.value;
      if (raw.startsWith("axis:")) {
        const parts = raw.split(":");
        state.sortKey = parts[1];
        state.sortDir = parts[2] || "desc";
      } else {
        const [k, d] = raw.split(":");
        state.sortKey = k;
        state.sortDir = d || "desc";
      }
      syncUrlState();
      renderModels();
    });

    dom.resetFilters.addEventListener("click", resetAllFilters);
    dom.emptyReset.addEventListener("click", resetAllFilters);

    dom.showMoreBtn.addEventListener("click", () => {
      state.visibleLimit += PAGE_SIZE;
      renderModels();
    });

    document.addEventListener("keydown", (ev) => {
      if (
        ev.key === "/" &&
        (state.view === "models" || state.view === "updates") &&
        !(document.activeElement && ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName))
      ) {
        ev.preventDefault();
        if (state.view === "updates") dom.updatesSearch.focus();
        else dom.filterSearch.focus();
      } else if (ev.key === "Escape") {
        if (document.activeElement === dom.filterSearch) {
          dom.filterSearch.blur();
        } else if (document.activeElement === dom.updatesSearch) {
          dom.updatesSearch.blur();
        } else if (state.expandedId) {
          state.expandedId = null;
          syncUrlState();
          renderModels();
        }
      }
    });
  }

  async function init() {
    readUrlState();
    bindEvents();
    applyView(state.view);
    renderRubric();

    try {
      const [capRes, expRes, frRes, updRes] = await Promise.allSettled([
        fetch("./capabilities.json", { cache: "no-cache" }),
        fetch("./explorer.json", { cache: "no-cache" }),
        fetch("./frontier.json", { cache: "no-cache" }),
        fetch("./updates.json", { cache: "no-cache" }),
      ]);

      if (capRes.status !== "fulfilled" || !capRes.value.ok) {
        const status = capRes.status === "fulfilled" ? capRes.value.status : capRes.reason;
        throw new Error(`HTTP ${status} while loading capabilities.json`);
      }
      rawDoc = await capRes.value.json();

      if (expRes.status === "fulfilled" && expRes.value.ok) {
        explorerData = await expRes.value.json();
      }
      if (frRes.status === "fulfilled" && frRes.value.ok) {
        frontierData = await frRes.value.json();
      } else {
        dom.frontierError.hidden = false;
        dom.frontierError.textContent = "Could not load ./frontier.json.";
      }
      if (updRes.status === "fulfilled" && updRes.value.ok) {
        updatesData = await updRes.value.json();
      } else {
        dom.updatesError.hidden = false;
        dom.updatesError.textContent = "Could not load ./updates.json.";
      }

      allModels = normalizeModels(rawDoc, explorerData);
      allMonths = buildMonthTimeline(allModels.map((m) => m.releaseDate));

      dom.navModelCount.textContent = String(allModels.length);
      dom.countScopeAll.textContent = String(allModels.length);
      dom.countScopeBench.textContent = String(allModels.filter((m) => m.isBenchmarked).length);
      dom.countScopeProf.textContent = String(allModels.filter((m) => m.isProfiled).length);
      if (rawDoc.generated_at) {
        dom.footerCompiled.textContent = `Compiled ${formatDateShort(rawDoc.generated_at)}`;
      }

      populateSelectOptions();
      populateFrontierControls();
      populateUpdatesControls();
      syncControlsFromState();
      renderModels();
      renderRubric();
      if (state.view === "frontiers") {
        renderFrontiers();
      } else if (state.view === "updates") {
        renderUpdates();
      }

      // Handle hash anchor inside rubric after render
      const hash = window.location.hash;
      if (state.view === "rubric" && hash && hash.length > 1) {
        const target = document.getElementById(hash.slice(1));
        if (target) target.scrollIntoView({ block: "start" });
      }
    } catch (err) {
      dom.loadError.hidden = false;
      dom.loadError.textContent = `Could not load ./capabilities.json (${err.message}). Serve dist/ over HTTP to browse live model data; the Rubric tab remains available offline.`;
      dom.resultSummary.textContent = "Dataset unavailable";
    }
  }

  init();
})();
