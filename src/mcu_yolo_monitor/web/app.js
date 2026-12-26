(function () {
  "use strict";

  const I18N_API = window.MTM_I18N;
  const CHARTS = window.MTM_CHARTS;

  const THEME_KEY = "mtm_theme";
  const LANG_KEY = "mtm_lang";
  const COLLAPSE_KEY = "mtm_collapsed";
  const ONBOARD_KEY = "mtm_onboard_seen";
  const POLL_MS = 1000;
  const FETCH_TIMEOUT_MS = 8000;

  const state = {
    lang: "en",
    theme: "light",
    paused: false,
    lossDetail: false,
    sortAsc: false,
    tableLimit: "10",
    activeTelMetric: null,
    telTipIdx: null,
    compareRunId: "",
    baselineEpochs: [],
    collapsed: {},
    lastData: null,
    lastRunsSig: "",
    lastCompareSig: "",
    lastTargetsSig: "",
    lastMatrixSig: "",
    lastLossSig: "",
    lastMetricsSig: "",
    lastTableSig: "",
    lastArtifactsSig: "",
    runsCache: [],
    timerId: null,
    inFlight: false,
    pillowMissing: false,
    lastFocusBeforeModal: null,
  };

  function byId(id) {
    return document.getElementById(id);
  }

  const els = {
    statusBadge: byId("statusBadge"),
    statusSubtitle: byId("statusSubtitle"),
    statusLive: byId("statusLive"),
    selRun: byId("selRun"),
    selTarget: byId("selTarget"),
    selCompareRun: byId("selCompareRun"),
    btnGuide: byId("btnGuide"),
    btnPause: byId("btnPause"),
    lblPause: byId("lblPause"),
    btnRefresh: byId("btnRefresh"),
    btnExportCsv: byId("btnExportCsv"),
    btnExportReport: byId("btnExportReport"),
    btnDownloadPng: byId("btnDownloadPng"),
    btnToggleAll: byId("btnToggleAll"),
    lblToggleAll: byId("lblToggleAll"),
    btnLangEn: byId("btnLangEn"),
    btnLangId: byId("btnLangId"),
    btnTheme: byId("btnTheme"),
    lblTheme: byId("lblTheme"),
    icoThemeMoon: byId("icoThemeMoon"),
    icoThemeSun: byId("icoThemeSun"),
    envModelVal: byId("envModelVal"),
    envModelSub: byId("envModelSub"),
    envDeviceVal: byId("envDeviceVal"),
    envDeviceSub: byId("envDeviceSub"),
    envOsVal: byId("envOsVal"),
    envOsSub: byId("envOsSub"),
    envHwVal: byId("envHwVal"),
    envHwSub: byId("envHwSub"),
    errorBanner: byId("errorBanner"),
    errorDetail: byId("errorDetail"),
    noticeBanner: byId("noticeBanner"),
    noticeDetail: byId("noticeDetail"),
    btnCloseNotice: byId("btnCloseNotice"),
    demoBanner: byId("demoBanner"),
    demoBannerDesc: byId("demoBannerDesc"),
    btnDemoRestart: byId("btnDemoRestart"),
    btnDemoSpeed1x: byId("btnDemoSpeed1x"),
    btnDemoSpeed3x: byId("btnDemoSpeed3x"),
    btnDemoFinish: byId("btnDemoFinish"),
    lanBanner: byId("lanBanner"),
    progressPctBadge: byId("progressPctBadge"),
    progressLabel: byId("progressLabel"),
    progressStateText: byId("progressStateText"),
    progressTiming: byId("progressTiming"),
    progressBar: byId("progressBar"),
    progressFill: byId("progressFill"),
    emptyState: byId("emptyState"),
    kpiMap50: byId("kpiMap50"),
    kpiMap50Sub: byId("kpiMap50Sub"),
    kpiMap95: byId("kpiMap95"),
    kpiMap95Sub: byId("kpiMap95Sub"),
    kpiF1: byId("kpiF1"),
    kpiF1Sub: byId("kpiF1Sub"),
    kpiLoss: byId("kpiLoss"),
    kpiLossSub: byId("kpiLossSub"),
    btnLossDetail: byId("btnLossDetail"),
    lossSub: byId("lossSub"),
    lossLegend: byId("lossLegend"),
    metricsLegend: byId("metricsLegend"),
    chartLoss: byId("chartLoss"),
    chartMetrics: byId("chartMetrics"),
    tooltipLoss: byId("tooltipLoss"),
    tooltipMetrics: byId("tooltipMetrics"),
    runtimeHintPsutil: byId("runtimeHintPsutil"),
    sysCpuVal: byId("sysCpuVal"),
    sysCpuFill: byId("sysCpuFill"),
    sysCpuSub: byId("sysCpuSub"),
    sysGpuVal: byId("sysGpuVal"),
    sysGpuFill: byId("sysGpuFill"),
    sysGpuSub: byId("sysGpuSub"),
    sysRamVal: byId("sysRamVal"),
    sysRamFill: byId("sysRamFill"),
    sysRamSub: byId("sysRamSub"),
    sysDiskVal: byId("sysDiskVal"),
    sysDiskFill: byId("sysDiskFill"),
    sysDiskSub: byId("sysDiskSub"),
    telemetryChartDrawer: byId("telemetryChartDrawer"),
    telChartTitle: byId("telChartTitle"),
    telChartSub: byId("telChartSub"),
    telChartLegend: byId("telChartLegend"),
    telCanvasWrap: byId("telCanvasWrap"),
    canvasTelemetry: byId("canvasTelemetry"),
    tooltipTelemetry: byId("tooltipTelemetry"),
    btnCloseTelChart: byId("btnCloseTelChart"),
    mcuSourceBadge: byId("mcuSourceBadge"),
    mcuSub: byId("mcuSub"),
    mcuAnalyticalNote: byId("mcuAnalyticalNote"),
    mcuInt8Verdict: byId("mcuInt8Verdict"),
    mcuInt8Latency: byId("mcuInt8Latency"),
    mcuInt8LatencyBreak: byId("mcuInt8LatencyBreak"),
    mcuInt8Ram: byId("mcuInt8Ram"),
    mcuInt8RamFill: byId("mcuInt8RamFill"),
    mcuInt8RamSub: byId("mcuInt8RamSub"),
    mcuInt8Rom: byId("mcuInt8Rom"),
    mcuInt8RomFill: byId("mcuInt8RomFill"),
    mcuInt8RomSub: byId("mcuInt8RomSub"),
    mcuFp32Verdict: byId("mcuFp32Verdict"),
    mcuFp32Latency: byId("mcuFp32Latency"),
    mcuFp32LatencyBreak: byId("mcuFp32LatencyBreak"),
    mcuFp32Ram: byId("mcuFp32Ram"),
    mcuFp32RamFill: byId("mcuFp32RamFill"),
    mcuFp32RamSub: byId("mcuFp32RamSub"),
    mcuFp32Rom: byId("mcuFp32Rom"),
    mcuFp32RomFill: byId("mcuFp32RomFill"),
    mcuFp32RomSub: byId("mcuFp32RomSub"),
    mcuMatrixBody: byId("mcuMatrixBody"),
    mcuModelStats: byId("mcuModelStats"),
    mcuSourceNote: byId("mcuSourceNote"),
    tableSub: byId("tableSub"),
    selTableLimit: byId("selTableLimit"),
    btnSortOrder: byId("btnSortOrder"),
    epochTableBody: byId("epochTableBody"),
    artifactsSub: byId("artifactsSub"),
    runtimeHintPillow: byId("runtimeHintPillow"),
    artifactsEmpty: byId("artifactsEmpty"),
    artifactGrid: byId("artifactGrid"),
    onboardModal: byId("onboardModal"),
    btnOnboardClose: byId("btnOnboardClose"),
    btnOnboardStart: byId("btnOnboardStart"),
    chkOnboardHide: byId("chkOnboardHide"),
  };

  function t(key, vars) {
    return I18N_API ? I18N_API.t(state.lang, key, vars) : key;
  }

  function storageGet(key) {
    try { return localStorage.getItem(key); } catch (_) { return null; }
  }

  function storageSet(key, val) {
    try { localStorage.setItem(key, val); } catch (_) {}
  }

  function isNum(v) {
    return typeof v === "number" && Number.isFinite(v);
  }

  function fmtPct(v) {
    return isNum(v) ? (v * 100).toFixed(1) + "%" : "-";
  }

  function fmtNum(v, dec) {
    return isNum(v) ? v.toFixed(dec) : "-";
  }

  function fmtSizeKb(kb) {
    if (!isNum(kb)) return "-";
    return kb >= 1024 ? (kb / 1024).toFixed(2) + " MB" : kb.toFixed(1) + " KB";
  }

  function fmtArch(arch) {
    if (arch === "yolov8_v11") return "YOLOv8/v11";
    if (arch === "yolov5") return "YOLOv5";
    return arch || "unknown";
  }

  function showNotice(msg) {
    els.noticeDetail.textContent = msg;
    els.noticeBanner.classList.remove("hidden");
    els.statusLive.textContent = msg;
  }

  function hideNotice() {
    els.noticeBanner.classList.add("hidden");
    els.noticeDetail.textContent = "";
  }

  function setBar(el, pct, verdict) {
    const val = isNum(pct) ? Math.max(0, Math.min(100, pct)) : 0;
    el.style.width = val.toFixed(1) + "%";
    el.classList.remove("is-pass", "is-warn", "is-exceeds");
    const v = String(verdict || "").toUpperCase();
    if (v === "PASS") el.classList.add("is-pass");
    else if (v === "WARN") el.classList.add("is-warn");
    else if (v === "EXCEEDS") el.classList.add("is-exceeds");
  }

  function verdictClass(verdict) {
    const v = String(verdict || "").toUpperCase();
    if (v === "PASS") return "is-pass";
    if (v === "WARN") return "is-warn";
    if (v === "EXCEEDS") return "is-exceeds";
    return "";
  }

  function rowsOf(data) {
    return (data && (data.epochs || data.rows)) || [];
  }

  function activeRunKeyFromData(data) {
    const run = (data && data.run) || {};
    if ((data && data.demo_mode) || run.demo_mode) {
      const arch = String(run.arch || "").toLowerCase();
      const name = String(run.name || "").toLowerCase();
      return arch === "yolov8_v11" || name.indexOf("v8") >= 0 ? "demo:yolov8n" : "demo:yolov5n";
    }
    return run.id ? "run:" + run.id : "";
  }

  function activeCompareIdFromData(data) {
    const key = activeRunKeyFromData(data);
    if (key === "demo:yolov5n") return "demo-yolov5n";
    if (key === "demo:yolov8n") return "demo-yolov8n";
    if (key.indexOf("run:") === 0) return key.slice(4);
    return "";
  }

  /* Theme, Language, Help, Collapse, Onboarding */
  function applyTheme(themeName) {
    state.theme = themeName === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", state.theme);
    const isDark = state.theme === "dark";
    els.btnTheme.setAttribute("aria-pressed", isDark ? "true" : "false");
    els.lblTheme.textContent = isDark ? t("btn_theme_light") : t("btn_theme_dark");
    // SVGElement lacks .hidden IDL setter; always toggle the HTML attribute
    els.icoThemeMoon.toggleAttribute("hidden", isDark);
    els.icoThemeSun.toggleAttribute("hidden", !isDark);
    storageSet(THEME_KEY, state.theme);
    if (state.lastData) {
      state.lastLossSig = "";
      state.lastMetricsSig = "";
      renderCharts(state.lastData);
      renderTelemetryChart(state.lastData);
    }
  }

  function updateHelpAriaLabels() {
    document.querySelectorAll(".btn-help").forEach(function (btn) {
      const sec = btn.getAttribute("data-help") || "";
      const titleKey = "sec_" + sec;
      btn.setAttribute("aria-label", t("help_btn_aria", { section: t(titleKey) }));
    });
  }

  function applyLang(lang) {
    state.lang = lang === "id" ? "id" : "en";
    document.documentElement.setAttribute("lang", state.lang);
    els.btnLangEn.setAttribute("aria-pressed", state.lang === "en" ? "true" : "false");
    els.btnLangId.setAttribute("aria-pressed", state.lang === "id" ? "true" : "false");
    storageSet(LANG_KEY, state.lang);

    document.querySelectorAll("[data-i18n]").forEach(function (node) {
      const key = node.getAttribute("data-i18n");
      if (key) node.textContent = t(key);
    });

    els.lblPause.textContent = state.paused ? t("btn_resume") : t("btn_pause");
    els.lblTheme.textContent = state.theme === "dark" ? t("btn_theme_light") : t("btn_theme_dark");
    els.btnLossDetail.textContent = state.lossDetail ? t("btn_loss_total") : t("btn_loss_components");
    els.btnSortOrder.textContent = state.sortAsc ? t("btn_sort_desc") : t("btn_sort_asc");
    els.btnOnboardClose.setAttribute("aria-label", t("onb_close"));
    updateHelpAriaLabels();

    Array.from(els.selTableLimit.options).forEach(function (opt) {
      opt.textContent = opt.value === "all" ? t("table_all") : t("table_rows_fmt", { n: opt.value });
    });

    applyCollapsedState();
    state.lastRunsSig = "";
    state.lastCompareSig = "";
    state.lastTargetsSig = "";
    state.lastMatrixSig = "";
    state.lastLossSig = "";
    state.lastMetricsSig = "";
    state.lastTableSig = "";
    state.lastArtifactsSig = "";
    if (state.lastData) renderAll(state.lastData);
    else {
      renderRunOptions("");
      renderCompareOptions("");
    }
  }

  function applyCollapsedState() {
    const btns = document.querySelectorAll(".btn-collapse");
    let collapsedCount = 0;
    btns.forEach(function (btn) {
      const sec = btn.getAttribute("data-sec");
      const targetId = btn.getAttribute("aria-controls");
      const bodyEl = targetId ? byId(targetId) : null;
      const cardEl = btn.closest("section");
      const isCol = Boolean(state.collapsed[sec]);
      if (isCol) collapsedCount += 1;
      btn.setAttribute("aria-expanded", isCol ? "false" : "true");
      const lbl = btn.querySelector(".collapse-label");
      if (lbl) lbl.textContent = isCol ? t("btn_expand") : t("btn_collapse");
      if (bodyEl) bodyEl.classList.toggle("hidden", isCol);
      if (cardEl) cardEl.classList.toggle("is-collapsed", isCol);
    });
    const allCollapsed = btns.length > 0 && collapsedCount === btns.length;
    els.btnToggleAll.setAttribute("aria-pressed", allCollapsed ? "true" : "false");
    els.lblToggleAll.textContent = allCollapsed ? t("btn_expand_all") : t("btn_collapse_all");
    storageSet(COLLAPSE_KEY, JSON.stringify(state.collapsed));
  }

  function closeAllHelpBoxes() {
    document.querySelectorAll(".btn-help").forEach(function (btn) {
      const boxId = btn.getAttribute("aria-controls");
      const box = boxId ? byId(boxId) : null;
      btn.setAttribute("aria-expanded", "false");
      if (box) box.toggleAttribute("hidden", true);
    });
  }

  function openOnboardingModal() {
    state.lastFocusBeforeModal = document.activeElement;
    els.onboardModal.toggleAttribute("hidden", false);
    document.body.style.overflow = "hidden";
    els.btnOnboardStart.focus();
  }

  function closeOnboardingModal() {
    if (els.chkOnboardHide.checked) {
      storageSet(ONBOARD_KEY, "1");
    }
    els.onboardModal.toggleAttribute("hidden", true);
    document.body.style.overflow = "";
    const focusTarget = els.btnGuide || state.lastFocusBeforeModal;
    if (focusTarget && typeof focusTarget.focus === "function") focusTarget.focus();
  }

  function initPreferences() {
    const savedTheme = storageGet(THEME_KEY);
    if (savedTheme === "dark" || savedTheme === "light") state.theme = savedTheme;
    else if (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) state.theme = "dark";
    else state.theme = "light";

    state.lang = storageGet(LANG_KEY) === "id" ? "id" : "en";
    const savedCol = storageGet(COLLAPSE_KEY);
    if (savedCol) {
      try {
        const parsed = JSON.parse(savedCol);
        if (parsed && typeof parsed === "object") state.collapsed = parsed;
      } catch (_) {}
    }
    applyTheme(state.theme);
    applyLang(state.lang);
    if (storageGet(ONBOARD_KEY) !== "1") {
      openOnboardingModal();
    }
  }

  /* Rendering: Charts, Environment, Telemetry, MCU, Matrix, Table, Artifacts */
  function renderCharts(data) {
    if (!CHARTS) return;
    const rows = rowsOf(data);
    const bestEpoch = data.best ? data.best.epoch : null;
    const baseRows = state.baselineEpochs || [];
    const hasDfl = rows.some(function (r) {
      return (isNum(r.train_dfl) && r.train_dfl > 0) || (isNum(r.val_dfl) && r.val_dfl > 0);
    });
    const hasObj = rows.some(function (r) {
      return (isNum(r.train_obj) && r.train_obj > 0) || (isNum(r.val_obj) && r.val_obj > 0);
    });

    const lossSeries = state.lossDetail
      ? [
          { key: "train_box", label: "Train Box", short: "T-Box", varName: "--c-blue" },
          hasObj ? { key: "train_obj", label: "Train Obj", short: "T-Obj", varName: "--c-green" } : null,
          { key: "train_cls", label: "Train Cls", short: "T-Cls", varName: "--c-purple" },
          hasDfl ? { key: "train_dfl", label: "Train DFL", short: "T-DFL", varName: "--c-teal" } : null,
          { key: "val_box", label: "Val Box", short: "V-Box", varName: "--c-amber" },
          hasObj ? { key: "val_obj", label: "Val Obj", short: "V-Obj", varName: "--c-rose" } : null,
          { key: "val_cls", label: "Val Cls", short: "V-Cls", varName: "--c-teal" },
          hasDfl ? { key: "val_dfl", label: "Val DFL", short: "V-DFL", varName: "--c-rose" } : null,
        ].filter(Boolean)
      : [
          { key: "train_loss", label: "Train Total Loss", short: "Train", varName: "--c-blue" },
          { key: "val_loss", label: "Val Total Loss", short: "Val", varName: "--c-amber" },
        ];

    const lossBaseSeries = baseRows.length
      ? [{ key: "val_loss", label: t("legend_val_base"), short: t("compare_short_val"), varName: "--muted", dashed: true }]
      : [];

    const lastEp = rows.length ? rows[rows.length - 1] : null;
    const baseSig = state.compareRunId + ":" + baseRows.length;
    const lossSig = [
      state.lang, state.theme, state.lossDetail ? "d" : "t",
      rows.length, bestEpoch, hasDfl ? "dfl" : "", baseSig,
      lastEp ? lastEp.epoch + ":" + lastEp.train_loss + ":" + lastEp.val_loss : "0",
    ].join("|");

    if (lossSig !== state.lastLossSig) {
      state.lastLossSig = lossSig;
      els.lossSub.textContent = state.lossDetail ? t("loss_sub_detail") : t("loss_sub_total");
      CHARTS.renderLegend(els.lossLegend, lossSeries.concat(lossBaseSeries));
      CHARTS.drawLineChart(els.chartLoss, els.tooltipLoss, rows, lossSeries, {
        pct: false,
        bestEpoch: bestEpoch,
        baselineEpochs: baseRows,
        baselineSeries: lossBaseSeries,
        waitingText: t("chart_waiting"),
      });
    }

    const metricSeries = [
      { key: "map50", label: "mAP@0.5", short: "mAP50", varName: "--c-green" },
      { key: "map5095", label: "mAP@0.5:0.95", short: "mAP95", varName: "--c-blue" },
      { key: "f1", label: "F1", short: "F1", varName: "--c-purple" },
      { key: "precision", label: "Precision", short: "P", varName: "--c-teal" },
      { key: "recall", label: "Recall", short: "R", varName: "--c-amber" },
    ];
    const metricsBaseSeries = baseRows.length
      ? [{ key: "map50", label: t("legend_map50_base"), short: t("compare_short_map50"), varName: "--muted", dashed: true }]
      : [];

    const metricsSig = [
      state.lang, state.theme, rows.length, bestEpoch, baseSig,
      lastEp ? lastEp.epoch + ":" + lastEp.map50 + ":" + lastEp.f1 : "0",
    ].join("|");

    if (metricsSig !== state.lastMetricsSig) {
      state.lastMetricsSig = metricsSig;
      CHARTS.renderLegend(els.metricsLegend, metricSeries.concat(metricsBaseSeries));
      CHARTS.drawLineChart(els.chartMetrics, els.tooltipMetrics, rows, metricSeries, {
        pct: true,
        fixedMax: 1.0,
        bestEpoch: bestEpoch,
        baselineEpochs: baseRows,
        baselineSeries: metricsBaseSeries,
        waitingText: t("chart_waiting"),
      });
    }
  }

  function renderEnvironment(data) {
    const env = data.environment || {};
    const run = data.run || {};
    const model = env.model || {};
    const device = env.device || {};
    const os = env.os || {};
    const hw = env.hardware || {};
    const est = data.mcu_estimate || {};

    const mName = model.name || run.name || "-";
    els.envModelVal.textContent = mName + ((model.demo_mode || data.demo_mode) ? " [" + t("badge_demo") + "]" : "");
    const sz = model.imgsz || run.imgsz;
    const epDone = isNum(model.epochs_done) ? model.epochs_done : rowsOf(data).length;
    const epTgt = isNum(model.target_epochs) ? model.target_epochs : (run.target_epochs || 0);
    els.envModelSub.textContent = fmtArch(model.arch || run.arch) + " | " + (isNum(sz) ? sz + "x" + sz : "-") + " | " + epDone + "/" + epTgt + " ep";

    els.envDeviceVal.textContent = device.name || (est.target && est.target.name) || est.target_id || "-";
    const fam = device.family || (est.target && est.target.family) || "";
    const clk = device.clock_mhz || (est.target && est.target.clock_mhz);
    els.envDeviceSub.textContent = [fam, isNum(clk) ? clk + " MHz" : "", device.budget_status || est.budget_status || ""].filter(Boolean).join(" | ") || "-";

    els.envOsVal.textContent = [os.name, os.release].filter(Boolean).join(" ") || "-";
    els.envOsSub.textContent = [os.machine, os.python_version ? "Python " + os.python_version : ""].filter(Boolean).join(" | ") || "-";

    const cpuName = hw.cpu_name || (hw.cpu_cores_logical ? hw.cpu_cores_logical + " cores" : "-");
    const ramTot = isNum(hw.ram_total_gb) ? hw.ram_total_gb.toFixed(1) + " GB RAM" : "";
    els.envHwVal.textContent = [cpuName, ramTot].filter(Boolean).join(" | ") || "-";
    const accel = hw.accelerator || (Array.isArray(hw.accelerators) && hw.accelerators[0]) || "CPU";
    const gpuName = hw.gpu_name && hw.gpu_name !== accel ? hw.gpu_name : "";
    const temp = isNum(hw.gpu_temp_c) ? hw.gpu_temp_c + " C" : "";
    const vram = isNum(hw.vram_used_mb) && isNum(hw.vram_total_mb) && hw.vram_total_mb > 0
      ? Math.round(hw.vram_used_mb) + "/" + Math.round(hw.vram_total_mb) + " MB" : "";
    els.envHwSub.textContent = [accel.toUpperCase(), gpuName, temp, vram].filter(Boolean).join(" | ");
  }

  function renderSystemTelemetry(data) {
    const sys = data.system || {};
    const cpu = sys.cpu || {};
    const ram = sys.ram || {};
    els.runtimeHintPsutil.toggleAttribute("hidden", Boolean(cpu.available && ram.available));

    if (cpu.available) {
      els.sysCpuVal.textContent = fmtNum(cpu.util_pct, 1) + "%";
      setBar(els.sysCpuFill, cpu.util_pct);
      els.sysCpuSub.textContent = t("cpu_detail_fmt", {
        cores: isNum(cpu.cores_logical) ? cpu.cores_logical : "-",
        freq: isNum(cpu.freq_mhz) && cpu.freq_mhz > 0 ? Math.round(cpu.freq_mhz) + " MHz" : "-",
      });
    } else {
      els.sysCpuVal.textContent = "-";
      setBar(els.sysCpuFill, 0);
      els.sysCpuSub.textContent = t("tel_unavail");
    }

    const gpu = data.gpu || {};
    const backendLabel = gpu.backend ? String(gpu.backend).toUpperCase() : "CPU";
    if (gpu.available && (isNum(gpu.util_pct) || isNum(gpu.vram_total_mb))) {
      const u = isNum(gpu.util_pct) ? Math.round(gpu.util_pct) + "%" : backendLabel;
      const temp = isNum(gpu.temp_c) ? gpu.temp_c + " C" : "";
      els.sysGpuVal.textContent = [u, temp].filter(Boolean).join(" | ");
      const vramPct = isNum(gpu.vram_used_mb) && isNum(gpu.vram_total_mb) && gpu.vram_total_mb > 0
        ? (gpu.vram_used_mb / gpu.vram_total_mb) * 100 : 0;
      setBar(els.sysGpuFill, Math.max(isNum(gpu.util_pct) ? gpu.util_pct : 0, vramPct));
      els.sysGpuSub.textContent = t("gpu_detail_fmt", {
        vu: isNum(gpu.vram_used_mb) ? Math.round(gpu.vram_used_mb) + " MB" : "-",
        vt: isNum(gpu.vram_total_mb) && gpu.vram_total_mb > 0 ? Math.round(gpu.vram_total_mb) + " MB" : "-",
        pw: isNum(gpu.power_w) ? gpu.power_w.toFixed(1) + " W" : "-",
      });
    } else {
      els.sysGpuVal.textContent = backendLabel;
      setBar(els.sysGpuFill, 0);
      els.sysGpuSub.textContent = gpu.name || t("tel_unavail");
    }

    if (ram.available) {
      els.sysRamVal.textContent = fmtNum(ram.util_pct, 1) + "%";
      setBar(els.sysRamFill, ram.util_pct);
      els.sysRamSub.textContent = t("ram_detail_fmt", { used: fmtNum(ram.used_gb, 2), total: fmtNum(ram.total_gb, 2) });
    } else {
      els.sysRamVal.textContent = "-";
      setBar(els.sysRamFill, 0);
      els.sysRamSub.textContent = t("tel_unavail");
    }

    const disk = sys.storage || {};
    if (disk.available) {
      els.sysDiskVal.textContent = fmtNum(disk.used_gb, 1) + " GB";
      setBar(els.sysDiskFill, disk.util_pct);
      els.sysDiskSub.textContent = t("disk_detail_fmt", {
        free: fmtNum(disk.free_gb, 1),
        runs: fmtNum(isNum(sys.runs_mb) ? sys.runs_mb : disk.runs_mb, 1),
        out: fmtNum(isNum(sys.outputs_mb) ? sys.outputs_mb : disk.outputs_mb, 1),
      });
    } else {
      els.sysDiskVal.textContent = "-";
      setBar(els.sysDiskFill, 0);
      els.sysDiskSub.textContent = t("tel_unavail");
    }
  }

  function telConfigFor(metric) {
    if (metric === "cpu") return { title: t("tel_title_cpu"), yMax: 100, series: [{ key: "cpu_pct", label: "CPU (%)", short: "CPU", varName: "--c-blue" }] };
    if (metric === "gpu") return {
      title: t("tel_title_gpu"), yMax: 100,
      series: [
        { key: "gpu_pct", label: "Util (%)", short: "Util%", varName: "--c-green" },
        { key: "gpu_temp_c", label: "Temp (C)", short: "Temp", varName: "--c-amber" },
        { key: "gpu_vram_pct", label: "VRAM (%)", short: "VRAM%", varName: "--c-purple" },
      ],
    };
    if (metric === "ram") return { title: t("tel_title_ram"), yMax: 100, series: [{ key: "ram_pct", label: "RAM (%)", short: "RAM", varName: "--c-teal" }] };
    if (metric === "disk") return { title: t("tel_title_disk"), yMax: 100, series: [{ key: "disk_pct", label: t("tel_disk") + " (%)", short: "Disk", varName: "--c-rose" }] };
    return null;
  }

  function updateTelDrawerButtons() {
    const active = state.activeTelMetric;
    document.querySelectorAll("[data-tel-metric]").forEach(function (card) {
      card.setAttribute("aria-expanded", card.getAttribute("data-tel-metric") === active ? "true" : "false");
    });
    document.querySelectorAll("[data-tel-tab]").forEach(function (tab) {
      tab.setAttribute("aria-pressed", tab.getAttribute("data-tel-tab") === active ? "true" : "false");
    });
    els.telemetryChartDrawer.classList.toggle("hidden", !active);
  }

  function renderTelemetryChart(data) {
    updateTelDrawerButtons();
    if (!CHARTS) return;
    const cfg = telConfigFor(state.activeTelMetric);
    if (!cfg) return;
    const hist = (data && data.telemetry_history) || [];
    els.telChartTitle.textContent = cfg.title;
    els.telChartSub.textContent = t("tel_samples", { n: hist.length });
    CHARTS.renderLegend(els.telChartLegend, cfg.series);
    CHARTS.renderTelemetryCanvas(
      els.canvasTelemetry, els.telCanvasWrap, els.tooltipTelemetry,
      hist, cfg, state.telTipIdx, t("tel_waiting")
    );
  }

  function renderMcuCard(prefix, prof, budget, target) {
    const verdictEl = els["mcu" + prefix + "Verdict"];
    const latEl = els["mcu" + prefix + "Latency"];
    const latBreakEl = els["mcu" + prefix + "LatencyBreak"];
    const ramEl = els["mcu" + prefix + "Ram"];
    const ramFill = els["mcu" + prefix + "RamFill"];
    const ramSub = els["mcu" + prefix + "RamSub"];
    const romEl = els["mcu" + prefix + "Rom"];
    const romFill = els["mcu" + prefix + "RomFill"];
    const romSub = els["mcu" + prefix + "RomSub"];

    if (!prof) {
      verdictEl.className = "status-badge";
      verdictEl.textContent = "-";
      latEl.textContent = "-";
      latBreakEl.textContent = "-";
      ramEl.textContent = "-";
      setBar(ramFill, 0);
      ramSub.textContent = "-";
      romEl.textContent = "-";
      setBar(romFill, 0);
      romSub.textContent = "-";
      return;
    }

    const totalMs = isNum(prof.total_latency_ms) ? prof.total_latency_ms : prof.total_ms;
    const nnMs = isNum(prof.nn_latency_ms) ? prof.nn_latency_ms : prof.nn_ms;
    const dspMs = isNum(prof.dsp_latency_ms) ? prof.dsp_latency_ms : prof.dsp_ms;
    const status = String(prof.budget_status || prof.status || "").toUpperCase();
    verdictEl.className = "status-badge " + verdictClass(status);
    verdictEl.textContent = status || "-";

    latEl.textContent = isNum(totalMs) ? Math.round(totalMs) + " ms" : "-";
    latBreakEl.textContent = t("nn_dsp_fmt", {
      nn: isNum(nnMs) ? Math.round(nnMs) : "-",
      dsp: isNum(dspMs) ? Math.round(dspMs) : "-",
    });

    const ramBudgetKb = isNum(budget.ram_kb) ? budget.ram_kb : (target && target.ram_budget_kb);
    const romBudgetKb = isNum(budget.rom_kb) ? budget.rom_kb : (target && target.rom_budget_kb);
    const psramKb = isNum(budget.psram_kb) ? budget.psram_kb : (target && target.psram_kb);

    ramEl.textContent = fmtSizeKb(prof.peak_ram_kb) + (isNum(ramBudgetKb) ? " / " + fmtSizeKb(ramBudgetKb) : "");
    const ramPct = isNum(prof.ram_budget_pct) ? prof.ram_budget_pct : (isNum(ramBudgetKb) && ramBudgetKb > 0 ? (prof.peak_ram_kb / ramBudgetKb) * 100 : 0);
    setBar(ramFill, ramPct, ramPct > 100 ? "EXCEEDS" : (ramPct > 80 ? "WARN" : "PASS"));
    let ramNote = "";
    if (prof.fits_ram_budget === false) ramNote = t("exceeds_ram");
    else if (prof.needs_psram) ramNote = t("needs_psram", { kb: fmtSizeKb(psramKb) });
    else if (prof.fits_internal_sram) ramNote = t("fits_sram");
    ramSub.textContent = [t("budget_pct", { budget: fmtSizeKb(ramBudgetKb), pct: fmtNum(ramPct, 1) }), ramNote].filter(Boolean).join(" | ");

    romEl.textContent = fmtSizeKb(prof.flash_kb) + (isNum(romBudgetKb) ? " / " + fmtSizeKb(romBudgetKb) : "");
    const romPct = isNum(prof.rom_budget_pct) ? prof.rom_budget_pct : (isNum(romBudgetKb) && romBudgetKb > 0 ? (prof.flash_kb / romBudgetKb) * 100 : 0);
    setBar(romFill, romPct, romPct > 100 ? "EXCEEDS" : (romPct > 80 ? "WARN" : "PASS"));
    const romNote = prof.fits_rom_budget === false ? t("exceeds_rom") : (prof.fits_rom_budget === true ? t("fits_rom") : "");
    romSub.textContent = [t("budget_pct", { budget: fmtSizeKb(romBudgetKb), pct: fmtNum(romPct, 1) }), romNote].filter(Boolean).join(" | ");
  }

  function renderMcuMatrix(data, activeTargetId) {
    const items = Array.isArray(data.mcu_comparison) ? data.mcu_comparison : [];
    const sig = state.lang + "|" + activeTargetId + "|" + items.map(function (it) {
      const i8 = it.int8 || {};
      return [it.target_id, i8.total_latency_ms, i8.peak_ram_kb, i8.flash_kb, i8.budget_status || it.budget_status].join(":");
    }).join("|");
    if (sig === state.lastMatrixSig) return;
    state.lastMatrixSig = sig;
    els.mcuMatrixBody.textContent = "";

    if (!items.length) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 6;
      td.className = "table-empty";
      td.textContent = t("mcu_matrix_empty");
      tr.appendChild(td);
      els.mcuMatrixBody.appendChild(tr);
      return;
    }

    items.forEach(function (it) {
      const i8 = it.int8 || {};
      const isActive = it.target_id === activeTargetId;
      const tr = document.createElement("tr");
      tr.className = isActive ? "is-active" : "";
      tr.setAttribute("data-target-id", it.target_id || "");

      function selectThis() {
        if (!it.target_id || it.target_id === activeTargetId) return;
        postSelection("/api/target/select", { target_id: it.target_id }, "switch_ok_target", it.name || it.target_id);
      }

      tr.addEventListener("click", selectThis);

      // Col 1: Target button (keyboard accessible)
      const tdName = document.createElement("td");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "mcu-row-btn";
      btn.setAttribute("aria-pressed", isActive ? "true" : "false");
      btn.textContent = it.name || it.target_id || "-";
      if (isActive) {
        const tag = document.createElement("span");
        tag.className = "inline-pill";
        tag.textContent = t("mcu_active_tag");
        btn.appendChild(tag);
      }
      btn.addEventListener("click", function (ev) {
        ev.stopPropagation();
        selectThis();
      });
      tdName.appendChild(btn);
      tr.appendChild(tdName);

      // Col 2: Family + clock
      const tdFam = document.createElement("td");
      tdFam.textContent = (it.family || "-") + (isNum(it.clock_mhz) ? " (" + it.clock_mhz + " MHz)" : "");
      tr.appendChild(tdFam);

      // Col 3: int8 Latency
      const tdLat = document.createElement("td");
      tdLat.className = "mono";
      tdLat.textContent = isNum(i8.total_latency_ms) ? Math.round(i8.total_latency_ms) + " ms" : "-";
      tr.appendChild(tdLat);

      // Col 4: Peak RAM + mem tag
      const tdRam = document.createElement("td");
      tdRam.className = "mono";
      const memTag = i8.needs_psram ? " " + t("mcu_psram_tag") : (i8.fits_internal_sram ? " " + t("mcu_sram_tag") : "");
      tdRam.textContent = fmtSizeKb(i8.peak_ram_kb) + (isNum(i8.ram_budget_pct) ? " (" + i8.ram_budget_pct.toFixed(0) + "%)" : "") + memTag;
      tr.appendChild(tdRam);

      // Col 5: Flash
      const tdFlash = document.createElement("td");
      tdFlash.className = "mono";
      tdFlash.textContent = fmtSizeKb(i8.flash_kb) + (isNum(i8.rom_budget_pct) ? " (" + i8.rom_budget_pct.toFixed(0) + "%)" : "");
      tr.appendChild(tdFlash);

      // Col 6: Status badge
      const tdSt = document.createElement("td");
      const status = String(i8.budget_status || it.budget_status || "-").toUpperCase();
      const badge = document.createElement("span");
      badge.className = "status-badge " + verdictClass(status);
      badge.textContent = status;
      tdSt.appendChild(badge);
      tr.appendChild(tdSt);

      els.mcuMatrixBody.appendChild(tr);
    });
  }

  function renderMcuEstimator(data) {
    const est = data.mcu_estimate;
    if (!est) return;
    const target = est.target || {};
    const budget = est.budget || {};
    const stats = est.model_stats || {};
    const src = String(est.source || "analytical");

    els.mcuSourceBadge.className = "status-badge";
    if (src === "ei_profile") {
      els.mcuSourceBadge.classList.add("is-pass");
      els.mcuSourceBadge.textContent = t("src_ei");
      els.mcuSourceNote.textContent = t("src_note_ei");
    } else if (src === "onnx_profile") {
      els.mcuSourceBadge.classList.add("is-info");
      els.mcuSourceBadge.textContent = t("src_onnx");
      els.mcuSourceNote.textContent = t("src_note_onnx");
    } else {
      els.mcuSourceBadge.classList.add("is-warn");
      els.mcuSourceBadge.textContent = t("src_analytical");
      els.mcuSourceNote.textContent = t("src_note_analytical");
    }
    els.mcuAnalyticalNote.toggleAttribute("hidden", src !== "analytical");

    els.mcuSub.textContent = [
      target.name || est.target_id || "-",
      target.family || "",
      isNum(target.clock_mhz) ? target.clock_mhz + " MHz" : "",
      target.simd_note || "",
    ].filter(Boolean).join(" | ");

    renderMcuCard("Int8", est.int8, budget, target);
    renderMcuCard("Fp32", est.float32, budget, target);
    renderMcuMatrix(data, est.target_id || "");

    const sz = stats.imgsz || (data.run && data.run.imgsz);
    els.mcuModelStats.textContent = t("model_stats_fmt", {
      size: isNum(sz) ? sz + "x" + sz : "-",
      params: isNum(stats.params) ? (stats.params / 1e6).toFixed(2) + "M" : "-",
      macs: isNum(stats.macs_m) ? stats.macs_m.toFixed(2) + "M" : "-",
      onnx: isNum(stats.onnx_mb) ? stats.onnx_mb.toFixed(2) + " MB" : "-",
    });
  }

  function renderTable(data) {
    const rows = rowsOf(data);
    const bestEpoch = data.best ? data.best.epoch : -1;
    const lastEp = rows.length ? rows[rows.length - 1] : null;
    const sig = [
      state.lang, state.sortAsc ? "a" : "d", state.tableLimit, rows.length, bestEpoch,
      lastEp ? lastEp.epoch + ":" + lastEp.train_loss + ":" + lastEp.map50 : "0",
    ].join("|");
    if (sig === state.lastTableSig) return;
    state.lastTableSig = sig;
    els.epochTableBody.textContent = "";

    if (!rows.length) {
      els.tableSub.textContent = t("table_sub_fmt", { shown: 0, total: 0 });
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 8;
      td.className = "table-empty";
      td.textContent = t("table_empty");
      tr.appendChild(td);
      els.epochTableBody.appendChild(tr);
      return;
    }

    let selected = rows.slice();
    if (state.tableLimit !== "all") {
      const cap = Math.max(1, parseInt(state.tableLimit, 10) || 10);
      if (selected.length > cap) selected = selected.slice(selected.length - cap);
    }
    const ordered = state.sortAsc ? selected : selected.slice().reverse();
    els.tableSub.textContent = t("table_sub_fmt", { shown: ordered.length, total: rows.length });

    ordered.forEach(function (r) {
      const tr = document.createElement("tr");
      if (r.epoch === bestEpoch) tr.className = "is-best";
      [
        r.epoch === bestEpoch ? t("best_tag", { ep: r.epoch }) : String(r.epoch),
        fmtNum(r.train_loss, 4), fmtNum(r.val_loss, 4),
        fmtPct(r.precision), fmtPct(r.recall), fmtPct(r.f1),
        fmtPct(r.map50), fmtPct(r.map5095),
      ].forEach(function (txt, idx) {
        const td = document.createElement("td");
        if (idx > 0) td.className = "mono";
        td.textContent = txt;
        tr.appendChild(td);
      });
      els.epochTableBody.appendChild(tr);
    });
  }

  function renderArtifacts(data) {
    const list = data.artifacts || [];
    els.runtimeHintPillow.toggleAttribute("hidden", !state.pillowMissing);
    const sig = state.lang + "|" + String(data.artifacts_sig || "") + "|" + list.join(",");
    if (sig === state.lastArtifactsSig) return;
    state.lastArtifactsSig = sig;

    if (!list.length) {
      els.artifactsSub.textContent = t("artifacts_count", { n: 0 });
      els.artifactsEmpty.classList.remove("hidden");
      els.artifactGrid.classList.add("hidden");
      els.artifactGrid.textContent = "";
      return;
    }

    els.artifactsSub.textContent = t("artifacts_count", { n: list.length });
    els.artifactsEmpty.classList.add("hidden");
    els.artifactGrid.classList.remove("hidden");
    els.artifactGrid.textContent = "";

    const vParam = encodeURIComponent(String(data.artifacts_sig || list.length));
    list.forEach(function (name) {
      const fig = document.createElement("figure");
      fig.className = "artifact-card";
      const cap = document.createElement("figcaption");
      cap.className = "mono";
      cap.textContent = name;
      const img = document.createElement("img");
      img.src = "/artifacts/" + encodeURIComponent(name) + "?v=" + vParam;
      img.alt = name;
      img.loading = "lazy";
      fig.appendChild(cap);
      fig.appendChild(img);
      els.artifactGrid.appendChild(fig);
    });
  }

  function renderTargetOptions(data) {
    const profiles = data.mcu_profiles || [];
    const activeId = (data.mcu_estimate && data.mcu_estimate.target_id) ||
      (data.environment && data.environment.device && data.environment.device.id) || "";
    const sig = state.lang + "|" + profiles.map(function (p) { return p.id + ":" + p.name; }).join("|");
    if (sig !== state.lastTargetsSig) {
      state.lastTargetsSig = sig;
      els.selTarget.textContent = "";
      profiles.forEach(function (p) {
        const opt = document.createElement("option");
        opt.value = p.id;
        opt.textContent = p.name + (isNum(p.clock_mhz) ? " (" + p.clock_mhz + " MHz)" : "");
        els.selTarget.appendChild(opt);
      });
    }
    if (activeId && els.selTarget.value !== activeId) els.selTarget.value = activeId;
  }

  function renderRunOptions(activeRunValue) {
    const runs = state.runsCache || [];
    const sig = state.lang + "|" + runs.map(function (r) { return r.run_id + ":" + r.name + ":" + (r.epochs_done || 0); }).join("|");
    if (sig !== state.lastRunsSig) {
      state.lastRunsSig = sig;
      els.selRun.textContent = "";
      const demoGroup = document.createElement("optgroup");
      demoGroup.label = t("group_demo");
      [["demo:yolov5n", t("demo_v5")], ["demo:yolov8n", t("demo_v8")]].forEach(function (pair) {
        const opt = document.createElement("option");
        opt.value = pair[0];
        opt.textContent = pair[1];
        demoGroup.appendChild(opt);
      });
      els.selRun.appendChild(demoGroup);

      if (runs.length) {
        const runGroup = document.createElement("optgroup");
        runGroup.label = t("group_runs");
        runs.forEach(function (r) {
          const opt = document.createElement("option");
          opt.value = "run:" + r.run_id;
          opt.textContent = r.name + " (" + (isNum(r.epochs_done) ? r.epochs_done : (isNum(r.epochs) ? r.epochs : 0)) + " ep)";
          runGroup.appendChild(opt);
        });
        els.selRun.appendChild(runGroup);
      }
    }
    if (activeRunValue && Array.from(els.selRun.options).some(function (o) { return o.value === activeRunValue; })) {
      els.selRun.value = activeRunValue;
    }
  }

  function renderCompareOptions(activeCompareId) {
    const runs = state.runsCache || [];
    const sig = state.lang + "|" + activeCompareId + "|" + runs.map(function (r) { return r.run_id + ":" + r.name; }).join("|");
    if (sig !== state.lastCompareSig) {
      state.lastCompareSig = sig;
      els.selCompareRun.textContent = "";
      const noneOpt = document.createElement("option");
      noneOpt.value = "";
      noneOpt.textContent = t("compare_none");
      els.selCompareRun.appendChild(noneOpt);

      const candidates = [
        { id: "demo-yolov5n", label: t("demo_v5") },
        { id: "demo-yolov8n", label: t("demo_v8") },
      ];
      runs.forEach(function (r) {
        candidates.push({ id: r.run_id, label: r.name });
      });

      candidates.forEach(function (c) {
        if (c.id === activeCompareId) return;
        const opt = document.createElement("option");
        opt.value = c.id;
        opt.textContent = c.label;
        els.selCompareRun.appendChild(opt);
      });
    }

    if (state.compareRunId === activeCompareId) {
      state.compareRunId = "";
      state.baselineEpochs = [];
    }
    const valid = Array.from(els.selCompareRun.options).some(function (o) { return o.value === state.compareRunId; });
    els.selCompareRun.value = valid ? state.compareRunId : "";
    if (!valid && state.compareRunId) {
      state.compareRunId = "";
      state.baselineEpochs = [];
    }
  }

  function renderBanners(data) {
    const isDemo = Boolean(data.demo_mode || (data.run && data.run.demo_mode));
    els.demoBanner.toggleAttribute("hidden", !isDemo);
    if (isDemo) {
      const spd = isNum(data.demo_speed) ? data.demo_speed : 1.0;
      const spdText = Number.isInteger(spd) ? String(spd) : spd.toFixed(2).replace(/\.?0+$/, "");
      els.demoBannerDesc.textContent = t("demo_banner_desc", { speed: spdText });
      els.btnDemoSpeed1x.setAttribute("aria-pressed", Math.abs(spd - 1.0) < 0.05 ? "true" : "false");
      els.btnDemoSpeed3x.setAttribute("aria-pressed", Math.abs(spd - 3.0) < 0.05 ? "true" : "false");
    }
    els.lanBanner.toggleAttribute("hidden", data.allow_lan !== true);
  }

  function renderAll(data) {
    state.lastData = data;
    const status = data.status || {};
    const run = data.run || {};
    const st = String(status.state || data.state || "waiting").toLowerCase();

    els.statusBadge.className = "status-badge";
    if (st === "running") {
      els.statusBadge.classList.add("is-running");
      els.statusBadge.textContent = t("state_running");
    } else if (st === "completed") {
      els.statusBadge.classList.add("is-completed");
      els.statusBadge.textContent = t("state_completed");
    } else if (st === "failed" || st === "error") {
      els.statusBadge.classList.add("is-failed");
      els.statusBadge.textContent = t("state_failed");
    } else {
      els.statusBadge.classList.add("is-waiting");
      els.statusBadge.textContent = t("state_waiting");
    }

    const rows = rowsOf(data);
    const done = isNum(data.epochs_done) ? data.epochs_done : rows.length;
    const tgt = isNum(run.target_epochs) ? run.target_epochs : (isNum(data.target_epochs) ? data.target_epochs : 70);
    const pct = isNum(status.progress_pct)
      ? Math.max(0, Math.min(100, status.progress_pct))
      : (tgt > 0 ? Math.min(100, (done / tgt) * 100) : 0);

    els.progressLabel.textContent = t("progress_fmt", { done: done, tgt: tgt, pct: pct.toFixed(1) });
    els.progressPctBadge.textContent = pct.toFixed(1) + "%";
    els.progressBar.setAttribute("aria-valuemax", String(Math.max(1, tgt)));
    els.progressBar.setAttribute("aria-valuenow", String(done));
    els.progressFill.style.width = pct.toFixed(1) + "%";

    const timeStr = new Date().toLocaleTimeString(state.lang === "id" ? "id-ID" : "en-US", { hour12: false });
    const elapsedS = isNum(status.elapsed_s) ? status.elapsed_s : data.elapsed_s;
    const timingParts = [t("updated_fmt", { time: timeStr })];
    if (isNum(elapsedS)) timingParts.push(t("elapsed_fmt", { s: elapsedS.toFixed(1) }));
    els.progressTiming.textContent = timingParts.join(" | ");

    const runLabel = run.name || (data.environment && data.environment.model && data.environment.model.name) || "active run";
    const msg = status.message || (done > 0 ? t("no_runs_msg", { name: runLabel, done: done }) : t("waiting_run_msg", { name: runLabel }));
    els.statusSubtitle.textContent = msg;
    els.progressStateText.textContent = msg;

    els.errorBanner.classList.toggle("hidden", st !== "failed" && st !== "error");
    if (st === "failed" || st === "error") els.errorDetail.textContent = msg;
    els.emptyState.classList.toggle("hidden", done > 0 || st === "failed" || st === "error");

    const latest = data.latest;
    const best = data.best;
    if (latest && best) {
      els.kpiMap50.textContent = fmtPct(latest.map50);
      els.kpiMap50Sub.textContent = t("best_prefix", { ep: best.epoch, val: fmtPct(best.map50) });
      els.kpiMap95.textContent = fmtPct(latest.map5095);
      els.kpiMap95Sub.textContent = t("best_prefix", { ep: best.epoch, val: fmtPct(best.map5095) });
      els.kpiF1.textContent = fmtPct(latest.f1);
      els.kpiF1Sub.textContent = "P: " + fmtPct(latest.precision) + " | R: " + fmtPct(latest.recall);
      els.kpiLoss.textContent = fmtNum(latest.train_loss, 4) + " / " + fmtNum(latest.val_loss, 4);
      const gap = (isNum(latest.val_loss) && isNum(latest.train_loss)) ? latest.val_loss - latest.train_loss : null;
      els.kpiLossSub.textContent = t("gap_prefix") + (isNum(gap) ? (gap >= 0 ? "+" : "") + gap.toFixed(4) : "-");
    } else {
      els.kpiMap50.textContent = "-";
      els.kpiMap50Sub.textContent = t("best_empty");
      els.kpiMap95.textContent = "-";
      els.kpiMap95Sub.textContent = t("best_empty");
      els.kpiF1.textContent = "-";
      els.kpiF1Sub.textContent = "P: - | R: -";
      els.kpiLoss.textContent = "-";
      els.kpiLossSub.textContent = t("gap_prefix") + "-";
    }

    renderBanners(data);
    renderEnvironment(data);
    renderTargetOptions(data);
    renderRunOptions(activeRunKeyFromData(data));
    renderCompareOptions(activeCompareIdFromData(data));
    renderSystemTelemetry(data);
    renderTelemetryChart(data);
    renderMcuEstimator(data);
    renderCharts(data);
    renderTable(data);
    renderArtifacts(data);
  }

  /* Network & Exports */
  async function fetchJsonWithTimeout(url, options) {
    const ctrl = new AbortController();
    const timer = setTimeout(function () { ctrl.abort(); }, FETCH_TIMEOUT_MS);
    try {
      const opts = Object.assign({ cache: "no-store", signal: ctrl.signal }, options || {});
      const resp = await fetch(url, opts);
      let body = null;
      try { body = await resp.json(); } catch (_) {}
      if (!resp.ok) {
        const err = new Error((body && (body.error || body.message)) || ("HTTP " + resp.status));
        err.status = resp.status;
        throw err;
      }
      return body;
    } finally {
      clearTimeout(timer);
    }
  }

  function errReason(err) {
    return err && err.name === "AbortError" ? t("err_timeout") : ((err && err.message) || t("err_network"));
  }

  async function refreshRunsList() {
    try {
      const res = await fetchJsonWithTimeout("/api/runs");
      if (res && Array.isArray(res.runs)) {
        state.runsCache = res.runs;
        renderRunOptions(state.lastData ? activeRunKeyFromData(state.lastData) : "");
        renderCompareOptions(state.lastData ? activeCompareIdFromData(state.lastData) : "");
      }
    } catch (_) {}
  }

  async function pollOnce() {
    if (state.inFlight) return;
    state.inFlight = true;
    try {
      const data = await fetchJsonWithTimeout("/api/metrics");
      if (data) {
        els.errorBanner.classList.add("hidden");
        renderAll(data);
      }
    } catch (err) {
      els.errorBanner.classList.remove("hidden");
      els.errorDetail.textContent = t("err_fetch", { reason: errReason(err) });
    } finally {
      state.inFlight = false;
    }
  }

  async function postSelection(url, payload, okMsgKey, okLabel) {
    try {
      await fetchJsonWithTimeout(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      showNotice(t(okMsgKey, { name: okLabel }));
      await pollOnce();
    } catch (err) {
      els.errorBanner.classList.remove("hidden");
      els.errorDetail.textContent = t("err_switch", { reason: errReason(err) });
    }
  }

  async function postDemoControl(payload, label) {
    try {
      await fetchJsonWithTimeout("/api/demo/control", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      showNotice(t("demo_ctrl_ok", { action: label }));
      await pollOnce();
    } catch (err) {
      showNotice(t("demo_ctrl_err", { reason: errReason(err) }));
    }
  }

  async function loadCompareRun(runId) {
    state.compareRunId = runId;
    if (!runId) {
      state.baselineEpochs = [];
      state.lastLossSig = "";
      state.lastMetricsSig = "";
      if (state.lastData) renderCharts(state.lastData);
      return;
    }
    try {
      const res = await fetchJsonWithTimeout("/api/compare?run_id=" + encodeURIComponent(runId));
      state.baselineEpochs = (res && Array.isArray(res.epochs)) ? res.epochs : [];
      state.lastLossSig = "";
      state.lastMetricsSig = "";
      if (state.lastData) renderCharts(state.lastData);
    } catch (err) {
      state.compareRunId = "";
      state.baselineEpochs = [];
      els.selCompareRun.value = "";
      showNotice(t("compare_err", { reason: errReason(err) }));
      state.lastLossSig = "";
      state.lastMetricsSig = "";
      if (state.lastData) renderCharts(state.lastData);
    }
  }

  async function downloadBlob(url, filename, okKey, failKey, unavail501Key) {
    const ctrl = new AbortController();
    const timer = setTimeout(function () { ctrl.abort(); }, FETCH_TIMEOUT_MS);
    try {
      const resp = await fetch(url, { cache: "no-store", signal: ctrl.signal });
      if (resp.status === 501 && unavail501Key) {
        state.pillowMissing = true;
        els.runtimeHintPillow.toggleAttribute("hidden", false);
        showNotice(t(unavail501Key));
        return;
      }
      if (!resp.ok) throw new Error("HTTP " + resp.status);
      const blob = await resp.blob();
      const objUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = objUrl;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(function () { URL.revokeObjectURL(objUrl); }, 1500);
      showNotice(t(okKey));
    } catch (err) {
      showNotice(t(failKey, { reason: errReason(err) }));
    } finally {
      clearTimeout(timer);
    }
  }

  function bindTelemetryCanvasEvents() {
    const canvas = els.canvasTelemetry;
    function pickClientX(clientX) {
      const hist = (state.lastData && state.lastData.telemetry_history) || [];
      if (!hist.length) return;
      const rect = canvas.getBoundingClientRect();
      if (!rect.width) return;
      const padL = 42;
      const pw = Math.max(1, rect.width - padL - 16);
      const ratio = Math.max(0, Math.min(1, (clientX - rect.left - padL) / pw));
      state.telTipIdx = Math.round(ratio * Math.max(0, hist.length - 1));
      renderTelemetryChart(state.lastData);
    }
    canvas.addEventListener("pointermove", function (ev) { pickClientX(ev.clientX); });
    canvas.addEventListener("click", function (ev) { pickClientX(ev.clientX); });
    canvas.addEventListener("pointerleave", function (ev) {
      if (ev.pointerType === "mouse") {
        state.telTipIdx = null;
        if (state.lastData) renderTelemetryChart(state.lastData);
      }
    });
    canvas.addEventListener("keydown", function (ev) {
      const hist = (state.lastData && state.lastData.telemetry_history) || [];
      if (!hist.length) return;
      if (ev.key === "ArrowLeft") {
        ev.preventDefault();
        state.telTipIdx = Math.max(0, (isNum(state.telTipIdx) ? state.telTipIdx : hist.length - 1) - 1);
        renderTelemetryChart(state.lastData);
      } else if (ev.key === "ArrowRight") {
        ev.preventDefault();
        state.telTipIdx = Math.min(hist.length - 1, (isNum(state.telTipIdx) ? state.telTipIdx : hist.length - 1) + 1);
        renderTelemetryChart(state.lastData);
      } else if (ev.key === "Escape") {
        state.telTipIdx = null;
        renderTelemetryChart(state.lastData);
      }
    });
    if (typeof ResizeObserver === "function") {
      new ResizeObserver(function () {
        if (state.activeTelMetric && state.lastData) renderTelemetryChart(state.lastData);
      }).observe(els.telCanvasWrap);
    }
  }

  function startPolling() {
    if (state.timerId !== null) clearInterval(state.timerId);
    state.timerId = setInterval(function () {
      if (!state.paused && !document.hidden) pollOnce();
    }, POLL_MS);
  }

  /* Event Bindings */
  els.btnGuide.addEventListener("click", openOnboardingModal);
  els.btnOnboardClose.addEventListener("click", closeOnboardingModal);
  els.btnOnboardStart.addEventListener("click", closeOnboardingModal);
  els.onboardModal.addEventListener("click", function (ev) {
    if (ev.target === els.onboardModal) closeOnboardingModal();
  });

  els.btnPause.addEventListener("click", function () {
    state.paused = !state.paused;
    els.btnPause.setAttribute("aria-pressed", state.paused ? "true" : "false");
    els.lblPause.textContent = state.paused ? t("btn_resume") : t("btn_pause");
  });

  els.btnRefresh.addEventListener("click", function () {
    refreshRunsList();
    pollOnce();
  });

  els.btnExportCsv.addEventListener("click", function () {
    downloadBlob("/api/export.csv", "epochs.csv", "csv_saved", "csv_failed", null);
  });

  els.btnExportReport.addEventListener("click", function () {
    downloadBlob("/api/report.md", "training_report.md", "report_saved", "report_failed", null);
  });

  els.btnDownloadPng.addEventListener("click", function () {
    downloadBlob("/api/chart.png", "mcu_yolo_training_chart.png", "png_saved", "png_failed", "png_unavailable");
  });

  els.btnToggleAll.addEventListener("click", function () {
    const nextCollapse = els.btnToggleAll.getAttribute("aria-pressed") !== "true";
    document.querySelectorAll(".btn-collapse").forEach(function (btn) {
      const sec = btn.getAttribute("data-sec");
      if (sec) state.collapsed[sec] = nextCollapse;
    });
    applyCollapsedState();
  });

  document.querySelectorAll(".btn-collapse").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const sec = btn.getAttribute("data-sec");
      if (!sec) return;
      state.collapsed[sec] = !state.collapsed[sec];
      applyCollapsedState();
    });
  });

  document.querySelectorAll(".btn-help").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const boxId = btn.getAttribute("aria-controls");
      const box = boxId ? byId(boxId) : null;
      if (!box) return;
      const expanded = btn.getAttribute("aria-expanded") === "true";
      btn.setAttribute("aria-expanded", expanded ? "false" : "true");
      box.toggleAttribute("hidden", expanded);
    });
  });

  els.btnLangEn.addEventListener("click", function () { applyLang("en"); });
  els.btnLangId.addEventListener("click", function () { applyLang("id"); });
  els.btnTheme.addEventListener("click", function () { applyTheme(state.theme === "dark" ? "light" : "dark"); });
  els.btnCloseNotice.addEventListener("click", hideNotice);

  els.btnDemoRestart.addEventListener("click", function () { postDemoControl({ action: "restart" }, t("btn_demo_restart")); });
  els.btnDemoSpeed1x.addEventListener("click", function () { postDemoControl({ action: "speed", speed: 1 }, "1x"); });
  els.btnDemoSpeed3x.addEventListener("click", function () { postDemoControl({ action: "speed", speed: 3 }, "3x"); });
  els.btnDemoFinish.addEventListener("click", function () { postDemoControl({ action: "finish" }, t("btn_demo_finish")); });

  els.selRun.addEventListener("change", function () {
    const val = els.selRun.value || "";
    const optText = els.selRun.options[els.selRun.selectedIndex] ? els.selRun.options[els.selRun.selectedIndex].textContent : val;
    if (val.indexOf("demo:") === 0) postSelection("/api/run/select", { demo: true, profile: val.slice(5) }, "switch_ok_run", optText);
    else if (val.indexOf("run:") === 0) postSelection("/api/run/select", { run_id: val.slice(4) }, "switch_ok_run", optText);
  });

  els.selTarget.addEventListener("change", function () {
    const targetId = els.selTarget.value || "";
    if (!targetId) return;
    const optText = els.selTarget.options[els.selTarget.selectedIndex] ? els.selTarget.options[els.selTarget.selectedIndex].textContent : targetId;
    postSelection("/api/target/select", { target_id: targetId }, "switch_ok_target", optText);
  });

  els.selCompareRun.addEventListener("change", function () {
    loadCompareRun(els.selCompareRun.value || "");
  });

  els.btnLossDetail.addEventListener("click", function () {
    state.lossDetail = !state.lossDetail;
    els.btnLossDetail.setAttribute("aria-pressed", state.lossDetail ? "true" : "false");
    els.btnLossDetail.textContent = state.lossDetail ? t("btn_loss_total") : t("btn_loss_components");
    state.lastLossSig = "";
    if (state.lastData) renderCharts(state.lastData);
  });

  document.querySelectorAll("[data-tel-metric]").forEach(function (card) {
    card.addEventListener("click", function () {
      const m = card.getAttribute("data-tel-metric");
      if (!m) return;
      state.activeTelMetric = state.activeTelMetric === m ? null : m;
      state.telTipIdx = null;
      if (state.lastData) renderTelemetryChart(state.lastData);
    });
  });

  document.querySelectorAll("[data-tel-tab]").forEach(function (tab) {
    tab.addEventListener("click", function () {
      const m = tab.getAttribute("data-tel-tab");
      if (!m) return;
      state.activeTelMetric = m;
      state.telTipIdx = null;
      if (state.lastData) renderTelemetryChart(state.lastData);
    });
  });

  els.btnCloseTelChart.addEventListener("click", function () {
    state.activeTelMetric = null;
    state.telTipIdx = null;
    updateTelDrawerButtons();
  });

  els.selTableLimit.addEventListener("change", function () {
    state.tableLimit = els.selTableLimit.value || "10";
    state.lastTableSig = "";
    if (state.lastData) renderTable(state.lastData);
  });

  els.btnSortOrder.addEventListener("click", function () {
    state.sortAsc = !state.sortAsc;
    els.btnSortOrder.setAttribute("aria-pressed", state.sortAsc ? "true" : "false");
    els.btnSortOrder.textContent = state.sortAsc ? t("btn_sort_desc") : t("btn_sort_asc");
    state.lastTableSig = "";
    if (state.lastData) renderTable(state.lastData);
  });

  document.addEventListener("visibilitychange", function () {
    if (!document.hidden && !state.paused) pollOnce();
  });

  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "Escape") return;
    if (!els.onboardModal.hasAttribute("hidden")) {
      closeOnboardingModal();
      return;
    }
    closeAllHelpBoxes();
    if (CHARTS) {
      CHARTS.clearChartHover(els.chartLoss, els.tooltipLoss);
      CHARTS.clearChartHover(els.chartMetrics, els.tooltipMetrics);
    }
    if (state.telTipIdx !== null) {
      state.telTipIdx = null;
      if (state.lastData) renderTelemetryChart(state.lastData);
    }
  });

  bindTelemetryCanvasEvents();
  initPreferences();
  refreshRunsList();
  pollOnce();
  startPolling();
})();
