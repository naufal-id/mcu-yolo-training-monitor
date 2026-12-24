(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";
  const THEME_KEY = "mtm_theme";
  const LANG_KEY = "mtm_lang";
  const COLLAPSE_KEY = "mtm_collapsed";
  const POLL_MS = 1000;
  const FETCH_TIMEOUT_MS = 8000;

  const I18N = {
    en: {
      skip_main: "Skip to dashboard",
      app_title: "MCU YOLO Training Monitor",
      status_connecting: "Connecting to local monitor server...",
      label_run: "Run",
      label_target: "MCU Target",
      btn_pause: "Pause Polling",
      btn_resume: "Resume Polling",
      btn_refresh: "Refresh",
      btn_png: "Export PNG",
      btn_collapse_all: "Collapse All",
      btn_expand_all: "Expand All",
      btn_collapse: "Collapse",
      btn_expand: "Expand",
      btn_theme_dark: "Dark Mode",
      btn_theme_light: "Light Mode",
      btn_dismiss: "Dismiss",
      btn_close: "Close",
      btn_loss_components: "Show Components",
      btn_loss_total: "Show Total Loss",
      btn_sort_asc: "Sort Ascending",
      btn_sort_desc: "Newest First",
      env_model: "Model",
      env_device: "Device",
      env_os: "OS",
      env_hardware: "Hardware",
      err_prefix: "Error:",
      sec_status: "Training Status",
      sec_kpis: "Model KPIs",
      sec_kpis_sub: "Latest epoch validation metrics and train/validation generalization gap.",
      kpi_f1_label: "Val F1",
      kpi_loss_label: "Total Loss (Train / Val)",
      sec_charts: "Training Curves",
      sec_charts_sub: "Hover, tap, or focus a chart and press ArrowLeft / ArrowRight / Escape to inspect epochs.",
      chart_loss_title: "Are train and validation losses converging?",
      chart_metrics_title: "How are validation detection metrics progressing?",
      chart_metrics_sub: "mAP@0.5, mAP@0.5:0.95, F1, Precision, Recall (0% to 100%)",
      loss_sub_total: "Total Loss: Train vs Validation",
      loss_sub_detail: "Components: Box / Obj / Cls (plus DFL when present)",
      sec_telemetry: "Host Telemetry",
      sec_telemetry_sub: "Select any card to inspect the 120-sample historical line chart.",
      tel_cpu: "CPU",
      tel_gpu: "GPU / Accelerator",
      tel_ram: "RAM",
      tel_disk: "Storage",
      tel_history_tag: "History",
      tel_title_cpu: "Host CPU Utilization (%)",
      tel_title_gpu: "Accelerator Telemetry (Util %, Temp C, VRAM %)",
      tel_title_ram: "Host RAM Utilization (%)",
      tel_title_disk: "Storage Utilization (%)",
      tel_samples: "{n} samples stored (max 120)",
      tel_waiting: "Collecting first telemetry samples...",
      tel_unavail: "Unavailable on this host",
      sec_mcu: "Multi-MCU Target Estimator",
      mcu_int8_title: "Quantized (int8)",
      mcu_int8_sub: "Primary deployment target estimate",
      mcu_fp32_title: "Unoptimized (float32)",
      mcu_fp32_sub: "Reference unquantized footprint",
      mcu_latency: "Inferencing Time (NN + DSP)",
      mcu_ram: "Peak RAM vs Budget",
      mcu_rom: "Flash / ROM vs Budget",
      sec_table: "Epoch History",
      table_rows_label: "Rows shown",
      table_all: "All",
      table_rows_fmt: "{n} rows",
      table_empty: "No epoch rows available.",
      table_sub_fmt: "Showing {shown} of {total} epochs",
      col_epoch: "Epoch",
      col_train_loss: "Train Loss",
      col_val_loss: "Val Loss",
      col_precision: "Precision",
      col_recall: "Recall",
      sec_artifacts: "Artifacts Preview",
      artifacts_empty: "No whitelisted evaluation images found in the active run folder yet. Demo profiles run without disk image artifacts.",
      artifacts_count: "{n} image artifacts in active run",
      empty_title: "No epoch metrics recorded yet",
      empty_desc: "Start a training run writing results.csv into the active run folder, or select a built-in Demo profile from the Run selector above.",
      state_waiting: "Waiting",
      state_running: "Running",
      state_completed: "Completed",
      state_failed: "Failed",
      badge_demo: "Demo",
      best_prefix: "Best Ep {ep}: {val}",
      best_empty: "Best: -",
      gap_prefix: "Gap (Val - Train): ",
      progress_fmt: "Epoch {done} / {tgt} ({pct}%)",
      updated_fmt: "Updated: {time}",
      elapsed_fmt: "Elapsed: {s}s",
      chart_waiting: "Waiting for first epoch data...",
      demo_v5: "Demo YOLOv5n (96x96)",
      demo_v8: "Demo YOLOv8n (160x160)",
      group_demo: "Demo Profiles",
      group_runs: "Discovered Runs",
      src_ei: "ei_profile (measured)",
      src_onnx: "onnx_profile (structural)",
      src_analytical: "analytical (baseline scaling)",
      err_fetch: "Failed to fetch metrics ({reason})",
      err_switch: "Switch request failed ({reason})",
      err_timeout: "request timed out",
      err_network: "network error",
      png_unavailable: "PNG export unavailable: install Pillow (pip install -e \".[charts]\").",
      png_failed: "PNG export failed ({reason}).",
      png_saved: "Saved chart PNG snapshot.",
      fits_sram: "Fits internal SRAM",
      needs_psram: "Requires PSRAM ({kb} available)",
      exceeds_ram: "Exceeds RAM budget",
      fits_rom: "Fits Flash/ROM budget",
      exceeds_rom: "Exceeds Flash/ROM budget",
      verdict_pass: "PASS",
      verdict_warn: "WARN",
      verdict_exceeds: "EXCEEDS",
      budget_pct: "Budget {budget}: {pct}%",
      nn_dsp_fmt: "NN: {nn} ms + DSP: {dsp} ms",
      disk_detail_fmt: "Free: {free} GB | Runs: {runs} MB | Out: {out} MB",
      cpu_detail_fmt: "{cores} threads | {freq}",
      ram_detail_fmt: "Used: {used} / {total} GB",
      gpu_detail_fmt: "VRAM: {vu}/{vt} | Power: {pw}",
      model_stats_fmt: "Input: {size} | Params: {params} | Conv MACs: {macs} | ONNX: {onnx}",
      src_note_ei: "Source: measured ei_profile.json in run folder.",
      src_note_onnx: "Source: onnx_profile.json structural counts scaled to target throughput.",
      src_note_analytical: "Source: analytical scaling from baseline YOLOv5n MAC/activation model.",
      best_tag: "{ep} (Best)",
      no_runs_msg: "Monitoring {name} ({done} epochs)",
      waiting_run_msg: "Waiting for first epoch in {name}",
      switch_ok_run: "Switched active run to {name}.",
      switch_ok_target: "Switched MCU target to {name}.",
    },
    id: {
      skip_main: "Lompat ke dasbor",
      app_title: "Monitor Pelatihan YOLO MCU",
      status_connecting: "Menghubungkan ke server monitor lokal...",
      label_run: "Run",
      label_target: "Target MCU",
      btn_pause: "Jeda Polling",
      btn_resume: "Lanjut Polling",
      btn_refresh: "Segarkan",
      btn_png: "Unduh PNG",
      btn_collapse_all: "Ringkas Semua",
      btn_expand_all: "Buka Semua",
      btn_collapse: "Ringkas",
      btn_expand: "Buka",
      btn_theme_dark: "Mode Gelap",
      btn_theme_light: "Mode Terang",
      btn_dismiss: "Tutup",
      btn_close: "Tutup",
      btn_loss_components: "Tampilkan Komponen",
      btn_loss_total: "Tampilkan Total Loss",
      btn_sort_asc: "Urutkan Naik",
      btn_sort_desc: "Terbaru Dulu",
      env_model: "Model",
      env_device: "Perangkat",
      env_os: "OS",
      env_hardware: "Perangkat Keras",
      err_prefix: "Galat:",
      sec_status: "Status Pelatihan",
      sec_kpis: "KPI Model",
      sec_kpis_sub: "Metrik validasi epoch terbaru dan selisih generalisasi train/validasi.",
      kpi_f1_label: "Val F1",
      kpi_loss_label: "Total Loss (Train / Val)",
      sec_charts: "Kurva Pelatihan",
      sec_charts_sub: "Arahkan kursor, ketuk, atau fokus grafik lalu tekan ArrowLeft / ArrowRight / Escape.",
      chart_loss_title: "Apakah loss train dan validasi konvergen?",
      chart_metrics_title: "Bagaimana perkembangan metrik deteksi validasi?",
      chart_metrics_sub: "mAP@0.5, mAP@0.5:0.95, F1, Precision, Recall (0% hingga 100%)",
      loss_sub_total: "Total Loss: Train vs Validasi",
      loss_sub_detail: "Komponen: Box / Obj / Cls (serta DFL jika tersedia)",
      sec_telemetry: "Telemetri Host",
      sec_telemetry_sub: "Pilih kartu mana saja untuk membuka grafik riwayat 120 sampel.",
      tel_cpu: "CPU",
      tel_gpu: "GPU / Akselerator",
      tel_ram: "RAM",
      tel_disk: "Penyimpanan",
      tel_history_tag: "Riwayat",
      tel_title_cpu: "Utilisasi CPU Host (%)",
      tel_title_gpu: "Telemetri Akselerator (Util %, Suhu C, VRAM %)",
      tel_title_ram: "Pemakaian RAM Host (%)",
      tel_title_disk: "Pemakaian Penyimpanan (%)",
      tel_samples: "{n} sampel tersimpan (maks. 120)",
      tel_waiting: "Mengumpulkan sampel telemetri pertama...",
      tel_unavail: "Tidak tersedia pada host ini",
      sec_mcu: "Estimator Multi-MCU Target",
      mcu_int8_title: "Quantized (int8)",
      mcu_int8_sub: "Estimasi target deployment utama",
      mcu_fp32_title: "Unoptimized (float32)",
      mcu_fp32_sub: "Referensi tanpa kuantisasi",
      mcu_latency: "Waktu Inferensi (NN + DSP)",
      mcu_ram: "Puncak RAM vs Anggaran",
      mcu_rom: "Flash / ROM vs Anggaran",
      sec_table: "Riwayat Epoch",
      table_rows_label: "Baris ditampilkan",
      table_all: "Semua",
      table_rows_fmt: "{n} baris",
      table_empty: "Belum ada baris epoch.",
      table_sub_fmt: "Menampilkan {shown} dari {total} epoch",
      col_epoch: "Epoch",
      col_train_loss: "Train Loss",
      col_val_loss: "Val Loss",
      col_precision: "Precision",
      col_recall: "Recall",
      sec_artifacts: "Pratinjau Artefak",
      artifacts_empty: "Belum ada gambar evaluasi yang diizinkan di folder run aktif. Profil demo berjalan tanpa artefak gambar di disk.",
      artifacts_count: "{n} artefak gambar di run aktif",
      empty_title: "Belum ada metrik epoch tercatat",
      empty_desc: "Mulai pelatihan yang menulis results.csv ke folder run aktif, atau pilih profil Demo bawaan di pemilih Run di atas.",
      state_waiting: "Menunggu",
      state_running: "Berjalan",
      state_completed: "Selesai",
      state_failed: "Gagal",
      badge_demo: "Demo",
      best_prefix: "Terbaik Ep {ep}: {val}",
      best_empty: "Terbaik: -",
      gap_prefix: "Gap (Val - Train): ",
      progress_fmt: "Epoch {done} / {tgt} ({pct}%)",
      updated_fmt: "Pembaruan: {time}",
      elapsed_fmt: "Durasi: {s}s",
      chart_waiting: "Menunggu data epoch pertama...",
      demo_v5: "Demo YOLOv5n (96x96)",
      demo_v8: "Demo YOLOv8n (160x160)",
      group_demo: "Profil Demo",
      group_runs: "Run Terdeteksi",
      src_ei: "ei_profile (terukur)",
      src_onnx: "onnx_profile (struktural)",
      src_analytical: "analytical (skala dasar)",
      err_fetch: "Gagal mengambil metrik ({reason})",
      err_switch: "Gagal mengganti pilihan ({reason})",
      err_timeout: "waktu tunggu habis",
      err_network: "gangguan jaringan",
      png_unavailable: "Ekspor PNG tidak tersedia: pasang Pillow (pip install -e \".[charts]\").",
      png_failed: "Ekspor PNG gagal ({reason}).",
      png_saved: "Tangkapan grafik PNG tersimpan.",
      fits_sram: "Muat SRAM internal",
      needs_psram: "Butuh PSRAM ({kb} tersedia)",
      exceeds_ram: "Melebihi anggaran RAM",
      fits_rom: "Muat anggaran Flash/ROM",
      exceeds_rom: "Melebihi anggaran Flash/ROM",
      verdict_pass: "PASS",
      verdict_warn: "WARN",
      verdict_exceeds: "EXCEEDS",
      budget_pct: "Anggaran {budget}: {pct}%",
      nn_dsp_fmt: "NN: {nn} ms + DSP: {dsp} ms",
      disk_detail_fmt: "Kosong: {free} GB | Runs: {runs} MB | Out: {out} MB",
      cpu_detail_fmt: "{cores} thread | {freq}",
      ram_detail_fmt: "Terpakai: {used} / {total} GB",
      gpu_detail_fmt: "VRAM: {vu}/{vt} | Daya: {pw}",
      model_stats_fmt: "Input: {size} | Params: {params} | Conv MACs: {macs} | ONNX: {onnx}",
      src_note_ei: "Sumber: ei_profile.json terukur pada folder run.",
      src_note_onnx: "Sumber: hitungan struktural onnx_profile.json diskalakan ke target.",
      src_note_analytical: "Sumber: estimasi analitik dasar dari model MAC/aktivasi YOLOv5n.",
      best_tag: "{ep} (Terbaik)",
      no_runs_msg: "Memantau {name} ({done} epoch)",
      waiting_run_msg: "Menunggu epoch pertama di {name}",
      switch_ok_run: "Run aktif diganti ke {name}.",
      switch_ok_target: "Target MCU diganti ke {name}.",
    },
  };

  const state = {
    lang: "en",
    theme: "light",
    paused: false,
    lossDetail: false,
    sortAsc: false,
    tableLimit: "10",
    activeTelMetric: null,
    telTipIdx: null,
    collapsed: {},
    lastData: null,
    lastRunsSig: "",
    lastTargetsSig: "",
    lastLossSig: "",
    lastMetricsSig: "",
    lastTableSig: "",
    lastArtifactsSig: "",
    runsCache: [],
    timerId: null,
    inFlight: false,
  };

  const els = {
    statusBadge: document.getElementById("statusBadge"),
    statusSubtitle: document.getElementById("statusSubtitle"),
    statusLive: document.getElementById("statusLive"),
    selRun: document.getElementById("selRun"),
    selTarget: document.getElementById("selTarget"),
    btnPause: document.getElementById("btnPause"),
    btnRefresh: document.getElementById("btnRefresh"),
    btnDownloadPng: document.getElementById("btnDownloadPng"),
    btnToggleAll: document.getElementById("btnToggleAll"),
    btnLangEn: document.getElementById("btnLangEn"),
    btnLangId: document.getElementById("btnLangId"),
    btnTheme: document.getElementById("btnTheme"),
    envModelVal: document.getElementById("envModelVal"),
    envModelSub: document.getElementById("envModelSub"),
    envDeviceVal: document.getElementById("envDeviceVal"),
    envDeviceSub: document.getElementById("envDeviceSub"),
    envOsVal: document.getElementById("envOsVal"),
    envOsSub: document.getElementById("envOsSub"),
    envHwVal: document.getElementById("envHwVal"),
    envHwSub: document.getElementById("envHwSub"),
    errorBanner: document.getElementById("errorBanner"),
    errorDetail: document.getElementById("errorDetail"),
    noticeBanner: document.getElementById("noticeBanner"),
    noticeDetail: document.getElementById("noticeDetail"),
    btnCloseNotice: document.getElementById("btnCloseNotice"),
    progressPctBadge: document.getElementById("progressPctBadge"),
    progressLabel: document.getElementById("progressLabel"),
    progressStateText: document.getElementById("progressStateText"),
    progressTiming: document.getElementById("progressTiming"),
    progressBar: document.getElementById("progressBar"),
    progressFill: document.getElementById("progressFill"),
    emptyState: document.getElementById("emptyState"),
    kpiMap50: document.getElementById("kpiMap50"),
    kpiMap50Sub: document.getElementById("kpiMap50Sub"),
    kpiMap95: document.getElementById("kpiMap95"),
    kpiMap95Sub: document.getElementById("kpiMap95Sub"),
    kpiF1: document.getElementById("kpiF1"),
    kpiF1Sub: document.getElementById("kpiF1Sub"),
    kpiLoss: document.getElementById("kpiLoss"),
    kpiLossSub: document.getElementById("kpiLossSub"),
    btnLossDetail: document.getElementById("btnLossDetail"),
    lossSub: document.getElementById("lossSub"),
    lossLegend: document.getElementById("lossLegend"),
    metricsLegend: document.getElementById("metricsLegend"),
    chartLoss: document.getElementById("chartLoss"),
    chartMetrics: document.getElementById("chartMetrics"),
    tooltipLoss: document.getElementById("tooltipLoss"),
    tooltipMetrics: document.getElementById("tooltipMetrics"),
    sysCpuVal: document.getElementById("sysCpuVal"),
    sysCpuFill: document.getElementById("sysCpuFill"),
    sysCpuSub: document.getElementById("sysCpuSub"),
    sysGpuVal: document.getElementById("sysGpuVal"),
    sysGpuFill: document.getElementById("sysGpuFill"),
    sysGpuSub: document.getElementById("sysGpuSub"),
    sysRamVal: document.getElementById("sysRamVal"),
    sysRamFill: document.getElementById("sysRamFill"),
    sysRamSub: document.getElementById("sysRamSub"),
    sysDiskVal: document.getElementById("sysDiskVal"),
    sysDiskFill: document.getElementById("sysDiskFill"),
    sysDiskSub: document.getElementById("sysDiskSub"),
    telemetryChartDrawer: document.getElementById("telemetryChartDrawer"),
    telChartTitle: document.getElementById("telChartTitle"),
    telChartSub: document.getElementById("telChartSub"),
    telChartLegend: document.getElementById("telChartLegend"),
    telCanvasWrap: document.getElementById("telCanvasWrap"),
    canvasTelemetry: document.getElementById("canvasTelemetry"),
    tooltipTelemetry: document.getElementById("tooltipTelemetry"),
    btnCloseTelChart: document.getElementById("btnCloseTelChart"),
    mcuSourceBadge: document.getElementById("mcuSourceBadge"),
    mcuSub: document.getElementById("mcuSub"),
    mcuInt8Verdict: document.getElementById("mcuInt8Verdict"),
    mcuInt8Latency: document.getElementById("mcuInt8Latency"),
    mcuInt8LatencyBreak: document.getElementById("mcuInt8LatencyBreak"),
    mcuInt8Ram: document.getElementById("mcuInt8Ram"),
    mcuInt8RamFill: document.getElementById("mcuInt8RamFill"),
    mcuInt8RamSub: document.getElementById("mcuInt8RamSub"),
    mcuInt8Rom: document.getElementById("mcuInt8Rom"),
    mcuInt8RomFill: document.getElementById("mcuInt8RomFill"),
    mcuInt8RomSub: document.getElementById("mcuInt8RomSub"),
    mcuFp32Verdict: document.getElementById("mcuFp32Verdict"),
    mcuFp32Latency: document.getElementById("mcuFp32Latency"),
    mcuFp32LatencyBreak: document.getElementById("mcuFp32LatencyBreak"),
    mcuFp32Ram: document.getElementById("mcuFp32Ram"),
    mcuFp32RamFill: document.getElementById("mcuFp32RamFill"),
    mcuFp32RamSub: document.getElementById("mcuFp32RamSub"),
    mcuFp32Rom: document.getElementById("mcuFp32Rom"),
    mcuFp32RomFill: document.getElementById("mcuFp32RomFill"),
    mcuFp32RomSub: document.getElementById("mcuFp32RomSub"),
    mcuModelStats: document.getElementById("mcuModelStats"),
    mcuSourceNote: document.getElementById("mcuSourceNote"),
    tableSub: document.getElementById("tableSub"),
    selTableLimit: document.getElementById("selTableLimit"),
    btnSortOrder: document.getElementById("btnSortOrder"),
    epochTableBody: document.getElementById("epochTableBody"),
    artifactsSub: document.getElementById("artifactsSub"),
    artifactsEmpty: document.getElementById("artifactsEmpty"),
    artifactGrid: document.getElementById("artifactGrid"),
  };

  function t(key, vars) {
    const dict = I18N[state.lang] || I18N.en;
    let s = dict[key];
    if (s === undefined) s = I18N.en[key] !== undefined ? I18N.en[key] : key;
    if (vars) {
      Object.keys(vars).forEach(function (k) {
        s = s.split("{" + k + "}").join(String(vars[k]));
      });
    }
    return s;
  }

  function storageGet(key) {
    try {
      return localStorage.getItem(key);
    } catch (_) {
      return null;
    }
  }

  function storageSet(key, val) {
    try {
      localStorage.setItem(key, val);
    } catch (_) {}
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
    if (kb >= 1024) return (kb / 1024).toFixed(2) + " MB";
    return kb.toFixed(1) + " KB";
  }

  function fmtArch(arch) {
    if (arch === "yolov8_v11") return "YOLOv8/v11";
    if (arch === "yolov5") return "YOLOv5";
    return arch || "unknown";
  }

  function cssVar(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#1d4ed8";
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
    if (verdict) {
      const v = String(verdict).toUpperCase();
      if (v === "PASS") el.classList.add("is-pass");
      else if (v === "WARN") el.classList.add("is-warn");
      else if (v === "EXCEEDS") el.classList.add("is-exceeds");
    }
  }

  function verdictClass(verdict) {
    const v = String(verdict || "").toUpperCase();
    if (v === "PASS") return "is-pass";
    if (v === "WARN") return "is-warn";
    if (v === "EXCEEDS") return "is-exceeds";
    return "";
  }

  function applyTheme(themeName) {
    state.theme = themeName === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", state.theme);
    const isDark = state.theme === "dark";
    els.btnTheme.setAttribute("aria-pressed", isDark ? "true" : "false");
    els.btnTheme.textContent = isDark ? t("btn_theme_light") : t("btn_theme_dark");
    storageSet(THEME_KEY, state.theme);
    if (state.lastData) {
      state.lastLossSig = "";
      state.lastMetricsSig = "";
      renderCharts(state.lastData);
      renderTelemetryCanvas(state.lastData);
    }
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

    els.btnPause.textContent = state.paused ? t("btn_resume") : t("btn_pause");
    els.btnTheme.textContent = state.theme === "dark" ? t("btn_theme_light") : t("btn_theme_dark");
    els.btnLossDetail.textContent = state.lossDetail ? t("btn_loss_total") : t("btn_loss_components");
    els.btnSortOrder.textContent = state.sortAsc ? t("btn_sort_desc") : t("btn_sort_asc");

    Array.from(els.selTableLimit.options).forEach(function (opt) {
      opt.textContent = opt.value === "all" ? t("table_all") : t("table_rows_fmt", { n: opt.value });
    });

    applyCollapsedState();
    state.lastRunsSig = "";
    state.lastTargetsSig = "";
    state.lastLossSig = "";
    state.lastMetricsSig = "";
    state.lastTableSig = "";
    state.lastArtifactsSig = "";
    if (state.lastData) {
      renderAll(state.lastData);
    } else {
      renderRunOptions();
    }
  }

  function initPreferences() {
    const savedTheme = storageGet(THEME_KEY);
    if (savedTheme === "dark" || savedTheme === "light") {
      state.theme = savedTheme;
    } else if (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) {
      state.theme = "dark";
    } else {
      state.theme = "light";
    }

    const savedLang = storageGet(LANG_KEY);
    state.lang = savedLang === "id" ? "id" : "en";

    const savedCol = storageGet(COLLAPSE_KEY);
    if (savedCol) {
      try {
        const parsed = JSON.parse(savedCol);
        if (parsed && typeof parsed === "object") state.collapsed = parsed;
      } catch (_) {}
    }

    applyTheme(state.theme);
    applyLang(state.lang);
  }

  function applyCollapsedState() {
    const btns = document.querySelectorAll(".btn-collapse");
    let collapsedCount = 0;
    btns.forEach(function (btn) {
      const sec = btn.getAttribute("data-sec");
      const targetId = btn.getAttribute("aria-controls");
      const bodyEl = targetId ? document.getElementById(targetId) : null;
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
    els.btnToggleAll.textContent = allCollapsed ? t("btn_expand_all") : t("btn_collapse_all");
    storageSet(COLLAPSE_KEY, JSON.stringify(state.collapsed));
  }

  function svgEl(tag, attrs) {
    const node = document.createElementNS(SVG_NS, tag);
    Object.keys(attrs).forEach(function (k) {
      node.setAttribute(k, String(attrs[k]));
    });
    return node;
  }

  function renderLegend(container, series) {
    container.textContent = "";
    series.forEach(function (s) {
      const item = document.createElement("span");
      item.className = "legend-item";
      const sw = document.createElement("span");
      sw.className = "legend-swatch";
      sw.style.background = cssVar(s.varName);
      const lbl = document.createElement("span");
      lbl.textContent = s.label;
      item.appendChild(sw);
      item.appendChild(lbl);
      container.appendChild(item);
    });
  }

  function drawLineChart(svg, tooltipEl, rows, series, opts) {
    const prevEpoch = svg.getAttribute("data-tip-epoch");
    const wasTipOpen = !tooltipEl.classList.contains("hidden") && prevEpoch !== null && prevEpoch !== "";
    svg.textContent = "";

    const W = 640;
    const H = 320;
    const padL = 56;
    const padR = 18;
    const padT = 20;
    const padB = 38;
    const pw = W - padL - padR;
    const ph = H - padT - padB;
    const gridCol = cssVar("--grid-line");
    const axisCol = cssVar("--axis-line");
    const textCol = cssVar("--muted");

    if (!rows.length) {
      tooltipEl.classList.add("hidden");
      tooltipEl.textContent = "";
      const msg = svgEl("text", {
        x: W / 2,
        y: H / 2,
        "text-anchor": "middle",
        fill: textCol,
        "font-size": 14,
      });
      msg.textContent = t("chart_waiting");
      svg.appendChild(msg);
      svg.onpointermove = null;
      svg.onclick = null;
      svg.onpointerleave = null;
      svg.onkeydown = null;
      return;
    }

    const ordered = rows.slice().sort(function (a, b) {
      return a.epoch - b.epoch;
    });

    let yMax = opts.fixedMax || 0.1;
    if (!opts.fixedMax) {
      ordered.forEach(function (r) {
        series.forEach(function (s) {
          const val = r[s.key];
          if (isNum(val) && val > yMax) yMax = val;
        });
      });
      yMax = Math.max(yMax * 1.12, 0.05);
    }

    const minEp = ordered[0].epoch;
    const maxEp = Math.max(minEp + 1, ordered[ordered.length - 1].epoch);
    const epSpan = Math.max(1, maxEp - minEp);

    for (let i = 0; i <= 4; i++) {
      const frac = i / 4;
      const yy = padT + ph - frac * ph;
      svg.appendChild(svgEl("line", {
        x1: padL,
        y1: yy.toFixed(1),
        x2: W - padR,
        y2: yy.toFixed(1),
        stroke: i === 0 ? axisCol : gridCol,
        "stroke-width": i === 0 ? 1.5 : 1,
      }));
      const lbl = svgEl("text", {
        x: padL - 8,
        y: (yy + 4).toFixed(1),
        "text-anchor": "end",
        fill: textCol,
        "font-size": 12,
      });
      lbl.textContent = opts.pct ? Math.round(frac * yMax * 100) + "%" : (frac * yMax).toFixed(3);
      svg.appendChild(lbl);
    }

    const midEp = Math.floor((minEp + ordered[ordered.length - 1].epoch) / 2);
    const ticks = Array.from(new Set([minEp, midEp, ordered[ordered.length - 1].epoch]));
    ticks.forEach(function (ep) {
      const xx = padL + ((ep - minEp) / epSpan) * pw;
      const tLbl = svgEl("text", {
        x: xx.toFixed(1),
        y: H - 10,
        "text-anchor": "middle",
        fill: textCol,
        "font-size": 12,
      });
      tLbl.textContent = "Ep " + ep;
      svg.appendChild(tLbl);
    });

    if (isNum(opts.bestEpoch) && opts.bestEpoch >= minEp && opts.bestEpoch <= maxEp) {
      const bx = padL + ((opts.bestEpoch - minEp) / epSpan) * pw;
      svg.appendChild(svgEl("line", {
        x1: bx.toFixed(1),
        y1: padT,
        x2: bx.toFixed(1),
        y2: padT + ph,
        stroke: cssVar("--c-teal"),
        "stroke-width": 1.5,
        "stroke-dasharray": "5 4",
      }));
    }

    series.forEach(function (s) {
      const col = cssVar(s.varName);
      const pts = [];
      let lastPt = null;
      ordered.forEach(function (r) {
        const val = r[s.key];
        if (!isNum(val)) return;
        const xx = padL + ((r.epoch - minEp) / epSpan) * pw;
        const frac = Math.max(0, Math.min(1, val / yMax));
        const yy = padT + ph - frac * ph;
        pts.push(xx.toFixed(1) + "," + yy.toFixed(1));
        lastPt = { x: xx, y: yy };
      });
      if (pts.length > 1) {
        svg.appendChild(svgEl("polyline", {
          fill: "none",
          stroke: col,
          "stroke-width": 2.4,
          points: pts.join(" "),
        }));
      }
      if (lastPt) {
        svg.appendChild(svgEl("circle", {
          cx: lastPt.x.toFixed(1),
          cy: lastPt.y.toFixed(1),
          r: 4,
          fill: col,
        }));
      }
    });

    const guide = svgEl("line", {
      class: "hover-guide",
      x1: 0,
      y1: padT,
      x2: 0,
      y2: padT + ph,
      stroke: axisCol,
      "stroke-width": 1.2,
      "stroke-dasharray": "3 3",
      visibility: "hidden",
    });
    svg.appendChild(guide);

    let activeIdx = ordered.length - 1;

    function hideTooltip() {
      svg.removeAttribute("data-tip-epoch");
      guide.setAttribute("visibility", "hidden");
      tooltipEl.classList.add("hidden");
      tooltipEl.textContent = "";
    }

    function showRowAtIndex(idx) {
      activeIdx = Math.max(0, Math.min(ordered.length - 1, idx));
      const nearest = ordered[activeIdx];
      svg.setAttribute("data-tip-epoch", String(nearest.epoch));
      const gx = padL + ((nearest.epoch - minEp) / epSpan) * pw;
      guide.setAttribute("x1", gx.toFixed(1));
      guide.setAttribute("x2", gx.toFixed(1));
      guide.setAttribute("visibility", "visible");
      const summary = series.map(function (s) {
        const v = nearest[s.key];
        return s.short + ": " + (opts.pct ? fmtPct(v) : fmtNum(v, 4));
      }).join(" | ");
      tooltipEl.textContent = "Ep " + nearest.epoch + " | " + summary;
      tooltipEl.classList.remove("hidden");
    }

    if (wasTipOpen) {
      const targetEpNum = Number(prevEpoch);
      const matchIdx = ordered.findIndex(function (r) {
        return r.epoch === targetEpNum;
      });
      if (matchIdx >= 0) showRowAtIndex(matchIdx);
      else hideTooltip();
    }

    function pickClientX(clientX) {
      const rect = svg.getBoundingClientRect();
      if (!rect.width) return;
      const svgX = ((clientX - rect.left) / rect.width) * W;
      const ratio = Math.max(0, Math.min(1, (svgX - padL) / pw));
      const targetEp = minEp + ratio * epSpan;
      let bestIdx = 0;
      let bestDist = Infinity;
      ordered.forEach(function (r, idx) {
        const d = Math.abs(r.epoch - targetEp);
        if (d < bestDist) {
          bestDist = d;
          bestIdx = idx;
        }
      });
      showRowAtIndex(bestIdx);
    }

    svg.onpointermove = function (ev) {
      pickClientX(ev.clientX);
    };
    svg.onclick = function (ev) {
      pickClientX(ev.clientX);
    };
    svg.onpointerleave = function (ev) {
      if (ev.pointerType === "mouse") hideTooltip();
    };
    svg.onkeydown = function (ev) {
      if (ev.key === "ArrowLeft") {
        ev.preventDefault();
        showRowAtIndex(activeIdx - 1);
      } else if (ev.key === "ArrowRight") {
        ev.preventDefault();
        showRowAtIndex(activeIdx + 1);
      } else if (ev.key === "Escape") {
        hideTooltip();
      }
    };
  }

  function rowsOf(data) {
    return (data && (data.epochs || data.rows)) || [];
  }

  function renderCharts(data) {
    const rows = rowsOf(data);
    const bestEpoch = data.best ? data.best.epoch : null;
    const hasDfl = rows.some(function (r) {
      return (isNum(r.train_dfl) && r.train_dfl > 0) || (isNum(r.val_dfl) && r.val_dfl > 0);
    });
    const hasObj = rows.some(function (r) {
      return (isNum(r.train_obj) && r.train_obj > 0) || (isNum(r.val_obj) && r.val_obj > 0);
    });

    const lossSeries = state.lossDetail
      ? [
          { key: "train_box", label: "Train Box", short: "T-Box", varName: "--c-blue" },
          hasObj
            ? { key: "train_obj", label: "Train Obj", short: "T-Obj", varName: "--c-green" }
            : null,
          { key: "train_cls", label: "Train Cls", short: "T-Cls", varName: "--c-purple" },
          hasDfl
            ? { key: "train_dfl", label: "Train DFL", short: "T-DFL", varName: "--c-teal" }
            : null,
          { key: "val_box", label: "Val Box", short: "V-Box", varName: "--c-amber" },
          hasObj
            ? { key: "val_obj", label: "Val Obj", short: "V-Obj", varName: "--c-rose" }
            : null,
          { key: "val_cls", label: "Val Cls", short: "V-Cls", varName: "--c-teal" },
          hasDfl
            ? { key: "val_dfl", label: "Val DFL", short: "V-DFL", varName: "--c-rose" }
            : null,
        ].filter(Boolean)
      : [
          { key: "train_loss", label: "Train Total Loss", short: "Train", varName: "--c-blue" },
          { key: "val_loss", label: "Val Total Loss", short: "Val", varName: "--c-amber" },
        ];

    const lastEp = rows.length ? rows[rows.length - 1] : null;
    const lossSig = [
      state.lang,
      state.theme,
      state.lossDetail ? "d" : "t",
      rows.length,
      bestEpoch,
      hasDfl ? "dfl" : "",
      lastEp ? lastEp.epoch + ":" + lastEp.train_loss + ":" + lastEp.val_loss : "0",
    ].join("|");

    if (lossSig !== state.lastLossSig) {
      state.lastLossSig = lossSig;
      els.lossSub.textContent = state.lossDetail ? t("loss_sub_detail") : t("loss_sub_total");
      renderLegend(els.lossLegend, lossSeries);
      drawLineChart(els.chartLoss, els.tooltipLoss, rows, lossSeries, {
        pct: false,
        bestEpoch: bestEpoch,
      });
    }

    const metricSeries = [
      { key: "map50", label: "mAP@0.5", short: "mAP50", varName: "--c-green" },
      { key: "map5095", label: "mAP@0.5:0.95", short: "mAP95", varName: "--c-blue" },
      { key: "f1", label: "F1", short: "F1", varName: "--c-purple" },
      { key: "precision", label: "Precision", short: "P", varName: "--c-teal" },
      { key: "recall", label: "Recall", short: "R", varName: "--c-amber" },
    ];
    const metricsSig = [
      state.lang,
      state.theme,
      rows.length,
      bestEpoch,
      lastEp ? lastEp.epoch + ":" + lastEp.map50 + ":" + lastEp.f1 : "0",
    ].join("|");

    if (metricsSig !== state.lastMetricsSig) {
      state.lastMetricsSig = metricsSig;
      renderLegend(els.metricsLegend, metricSeries);
      drawLineChart(els.chartMetrics, els.tooltipMetrics, rows, metricSeries, {
        pct: true,
        fixedMax: 1.0,
        bestEpoch: bestEpoch,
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
    const demoSuffix = (model.demo_mode || data.demo_mode) ? " [" + t("badge_demo") + "]" : "";
    els.envModelVal.textContent = mName + demoSuffix;
    const arch = fmtArch(model.arch || run.arch);
    const sz = model.imgsz || run.imgsz;
    const dim = isNum(sz) ? sz + "x" + sz : "-";
    const epDone = isNum(model.epochs_done) ? model.epochs_done : rowsOf(data).length;
    const epTgt = isNum(model.target_epochs) ? model.target_epochs : (run.target_epochs || 0);
    els.envModelSub.textContent = arch + " | " + dim + " | " + epDone + "/" + epTgt + " ep";

    const dName = device.name || (est.target && est.target.name) || est.target_id || "-";
    els.envDeviceVal.textContent = dName;
    const fam = device.family || (est.target && est.target.family) || "";
    const clk = device.clock_mhz || (est.target && est.target.clock_mhz);
    const verdict = device.budget_status || est.budget_status || "";
    const dParts = [fam, isNum(clk) ? clk + " MHz" : "", verdict].filter(Boolean);
    els.envDeviceSub.textContent = dParts.join(" | ") || "-";

    const osName = [os.name, os.release].filter(Boolean).join(" ") || "-";
    els.envOsVal.textContent = osName;
    const osParts = [os.machine, os.python_version ? "Python " + os.python_version : ""].filter(Boolean);
    els.envOsSub.textContent = osParts.join(" | ") || "-";

    const cpuName = hw.cpu_name || (hw.cpu_cores_logical ? hw.cpu_cores_logical + " cores" : "-");
    const ramTot = isNum(hw.ram_total_gb) ? hw.ram_total_gb.toFixed(1) + " GB RAM" : "";
    els.envHwVal.textContent = [cpuName, ramTot].filter(Boolean).join(" | ") || "-";

    const accel = hw.accelerator || (Array.isArray(hw.accelerators) && hw.accelerators[0]) || "CPU";
    const gpuName = hw.gpu_name && hw.gpu_name !== accel ? hw.gpu_name : "";
    const temp = isNum(hw.gpu_temp_c) ? hw.gpu_temp_c + " C" : "";
    const vram = isNum(hw.vram_used_mb) && isNum(hw.vram_total_mb) && hw.vram_total_mb > 0
      ? Math.round(hw.vram_used_mb) + "/" + Math.round(hw.vram_total_mb) + " MB"
      : "";
    els.envHwSub.textContent = [accel.toUpperCase(), gpuName, temp, vram].filter(Boolean).join(" | ");
  }

  function renderSystemTelemetry(data) {
    const sys = data.system || {};
    const cpu = sys.cpu || {};
    if (cpu.available) {
      els.sysCpuVal.textContent = fmtNum(cpu.util_pct, 1) + "%";
      setBar(els.sysCpuFill, cpu.util_pct);
      const cores = isNum(cpu.cores_logical) ? cpu.cores_logical : "-";
      const freq = isNum(cpu.freq_mhz) && cpu.freq_mhz > 0 ? Math.round(cpu.freq_mhz) + " MHz" : "-";
      els.sysCpuSub.textContent = t("cpu_detail_fmt", { cores: cores, freq: freq });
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
        ? (gpu.vram_used_mb / gpu.vram_total_mb) * 100
        : 0;
      setBar(els.sysGpuFill, Math.max(isNum(gpu.util_pct) ? gpu.util_pct : 0, vramPct));
      const vu = isNum(gpu.vram_used_mb) ? Math.round(gpu.vram_used_mb) + " MB" : "-";
      const vt = isNum(gpu.vram_total_mb) && gpu.vram_total_mb > 0 ? Math.round(gpu.vram_total_mb) + " MB" : "-";
      const pw = isNum(gpu.power_w) ? gpu.power_w.toFixed(1) + " W" : "-";
      els.sysGpuSub.textContent = t("gpu_detail_fmt", { vu: vu, vt: vt, pw: pw });
    } else {
      els.sysGpuVal.textContent = backendLabel;
      setBar(els.sysGpuFill, 0);
      els.sysGpuSub.textContent = gpu.name || t("tel_unavail");
    }

    const ram = sys.ram || {};
    if (ram.available) {
      els.sysRamVal.textContent = fmtNum(ram.util_pct, 1) + "%";
      setBar(els.sysRamFill, ram.util_pct);
      els.sysRamSub.textContent = t("ram_detail_fmt", {
        used: fmtNum(ram.used_gb, 2),
        total: fmtNum(ram.total_gb, 2),
      });
    } else {
      els.sysRamVal.textContent = "-";
      setBar(els.sysRamFill, 0);
      els.sysRamSub.textContent = t("tel_unavail");
    }

    const disk = sys.storage || {};
    if (disk.available) {
      els.sysDiskVal.textContent = fmtNum(disk.used_gb, 1) + " GB";
      setBar(els.sysDiskFill, disk.util_pct);
      const runsMb = isNum(sys.runs_mb) ? sys.runs_mb : disk.runs_mb;
      const outMb = isNum(sys.outputs_mb) ? sys.outputs_mb : disk.outputs_mb;
      els.sysDiskSub.textContent = t("disk_detail_fmt", {
        free: fmtNum(disk.free_gb, 1),
        runs: fmtNum(runsMb, 1),
        out: fmtNum(outMb, 1),
      });
    } else {
      els.sysDiskVal.textContent = "-";
      setBar(els.sysDiskFill, 0);
      els.sysDiskSub.textContent = t("tel_unavail");
    }
  }

  function telConfigFor(metric) {
    if (metric === "cpu") {
      return {
        title: t("tel_title_cpu"),
        yMax: 100,
        series: [{ key: "cpu_pct", label: "CPU (%)", short: "CPU", varName: "--c-blue" }],
      };
    }
    if (metric === "gpu") {
      return {
        title: t("tel_title_gpu"),
        yMax: 100,
        series: [
          { key: "gpu_pct", label: "Util (%)", short: "Util%", varName: "--c-green" },
          { key: "gpu_temp_c", label: "Temp (C)", short: "Temp", varName: "--c-amber" },
          { key: "gpu_vram_pct", label: "VRAM (%)", short: "VRAM%", varName: "--c-purple" },
        ],
      };
    }
    if (metric === "ram") {
      return {
        title: t("tel_title_ram"),
        yMax: 100,
        series: [{ key: "ram_pct", label: "RAM (%)", short: "RAM", varName: "--c-teal" }],
      };
    }
    if (metric === "disk") {
      return {
        title: t("tel_title_disk"),
        yMax: 100,
        series: [{ key: "disk_pct", label: t("tel_disk") + " (%)", short: "Disk", varName: "--c-rose" }],
      };
    }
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

  function setTelMetric(metric) {
    state.activeTelMetric = state.activeTelMetric === metric ? null : metric;
    state.telTipIdx = null;
    updateTelDrawerButtons();
    if (state.lastData) renderTelemetryCanvas(state.lastData);
  }

  function renderTelemetryCanvas(data) {
    updateTelDrawerButtons();
    const metric = state.activeTelMetric;
    const cfg = telConfigFor(metric);
    if (!cfg) return;

    const hist = (data && data.telemetry_history) || [];
    els.telChartTitle.textContent = cfg.title;
    els.telChartSub.textContent = t("tel_samples", { n: hist.length });
    renderLegend(els.telChartLegend, cfg.series);

    const canvas = els.canvasTelemetry;
    const rect = canvas.getBoundingClientRect();
    const width = Math.max(240, Math.floor(rect.width || els.telCanvasWrap.clientWidth || 640));
    const height = 220;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    if (canvas.width !== Math.round(width * dpr) || canvas.height !== Math.round(height * dpr)) {
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
    }

    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, height);

    const surfaceCol = cssVar("--surface");
    const gridCol = cssVar("--grid-line");
    const axisCol = cssVar("--axis-line");
    const mutedCol = cssVar("--muted");

    ctx.fillStyle = surfaceCol;
    ctx.fillRect(0, 0, width, height);

    const padL = 42;
    const padR = 16;
    const padT = 16;
    const padB = 28;
    const pw = width - padL - padR;
    const ph = height - padT - padB;

    ctx.font = "12px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace";
    ctx.textBaseline = "middle";

    if (!hist.length) {
      ctx.fillStyle = mutedCol;
      ctx.textAlign = "center";
      ctx.fillText(t("tel_waiting"), width / 2, height / 2);
      els.tooltipTelemetry.classList.add("hidden");
      return;
    }

    for (let i = 0; i <= 4; i++) {
      const frac = i / 4;
      const yy = padT + ph - frac * ph;
      ctx.strokeStyle = i === 0 ? axisCol : gridCol;
      ctx.lineWidth = i === 0 ? 1.5 : 1;
      ctx.beginPath();
      ctx.moveTo(padL, yy);
      ctx.lineTo(width - padR, yy);
      ctx.stroke();

      ctx.fillStyle = mutedCol;
      ctx.textAlign = "right";
      ctx.fillText(String(Math.round(frac * cfg.yMax)), padL - 6, yy);
    }

    const n = hist.length;
    const denom = Math.max(1, n - 1);
    const ticks = Array.from(new Set([0, Math.floor((n - 1) / 2), n - 1]));
    ctx.fillStyle = mutedCol;
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    ticks.forEach(function (idx) {
      const xx = n === 1 ? padL : padL + (idx / denom) * pw;
      const label = hist[idx].ts ? String(hist[idx].ts).slice(-8) : "#" + idx;
      ctx.fillText(label, xx, height - padB + 8);
    });

    cfg.series.forEach(function (s) {
      const col = cssVar(s.varName);
      ctx.strokeStyle = col;
      ctx.fillStyle = col;
      ctx.lineWidth = 2.2;
      ctx.beginPath();
      let started = false;
      let lastPt = null;
      hist.forEach(function (item, idx) {
        const val = item[s.key];
        if (!isNum(val)) return;
        const xx = n === 1 ? padL : padL + (idx / denom) * pw;
        const clamped = Math.max(0, Math.min(1, val / cfg.yMax));
        const yy = padT + ph - clamped * ph;
        if (!started) {
          ctx.moveTo(xx, yy);
          started = true;
        } else {
          ctx.lineTo(xx, yy);
        }
        lastPt = { x: xx, y: yy };
      });
      if (started) ctx.stroke();
      if (lastPt) {
        ctx.beginPath();
        ctx.arc(lastPt.x, lastPt.y, 4, 0, Math.PI * 2);
        ctx.fill();
      }
    });

    if (isNum(state.telTipIdx) && state.telTipIdx >= 0 && state.telTipIdx < n) {
      const idx = state.telTipIdx;
      const item = hist[idx];
      const gx = n === 1 ? padL : padL + (idx / denom) * pw;
      ctx.strokeStyle = axisCol;
      ctx.lineWidth = 1.2;
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      ctx.moveTo(gx, padT);
      ctx.lineTo(gx, padT + ph);
      ctx.stroke();
      ctx.setLineDash([]);

      const parts = cfg.series.map(function (s) {
        const v = item[s.key];
        return s.short + ": " + (isNum(v) ? v.toFixed(1) : "-");
      });
      els.tooltipTelemetry.textContent = (item.ts || "-") + " | " + parts.join(" | ");
      els.tooltipTelemetry.classList.remove("hidden");
    } else {
      els.tooltipTelemetry.classList.add("hidden");
    }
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
    const ramBarState = ramPct > 100 ? "EXCEEDS" : (ramPct > 80 ? "WARN" : "PASS");
    setBar(ramFill, ramPct, ramBarState);

    let ramNote = "";
    if (prof.fits_ram_budget === false) ramNote = t("exceeds_ram");
    else if (prof.needs_psram) ramNote = t("needs_psram", { kb: fmtSizeKb(psramKb) });
    else if (prof.fits_internal_sram) ramNote = t("fits_sram");
    ramSub.textContent = [t("budget_pct", { budget: fmtSizeKb(ramBudgetKb), pct: fmtNum(ramPct, 1) }), ramNote].filter(Boolean).join(" | ");

    romEl.textContent = fmtSizeKb(prof.flash_kb) + (isNum(romBudgetKb) ? " / " + fmtSizeKb(romBudgetKb) : "");
    const romPct = isNum(prof.rom_budget_pct) ? prof.rom_budget_pct : (isNum(romBudgetKb) && romBudgetKb > 0 ? (prof.flash_kb / romBudgetKb) * 100 : 0);
    const romBarState = romPct > 100 ? "EXCEEDS" : (romPct > 80 ? "WARN" : "PASS");
    setBar(romFill, romPct, romBarState);
    const romNote = prof.fits_rom_budget === false ? t("exceeds_rom") : (prof.fits_rom_budget === true ? t("fits_rom") : "");
    romSub.textContent = [t("budget_pct", { budget: fmtSizeKb(romBudgetKb), pct: fmtNum(romPct, 1) }), romNote].filter(Boolean).join(" | ");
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

    const headerParts = [
      target.name || est.target_id || "-",
      target.family || "",
      isNum(target.clock_mhz) ? target.clock_mhz + " MHz" : "",
      target.simd_note || "",
    ].filter(Boolean);
    els.mcuSub.textContent = headerParts.join(" | ");

    renderMcuCard("Int8", est.int8, budget, target);
    renderMcuCard("Fp32", est.float32, budget, target);

    const sz = stats.imgsz || (data.run && data.run.imgsz);
    const sizeTxt = isNum(sz) ? sz + "x" + sz : "-";
    const paramsTxt = isNum(stats.params) ? (stats.params / 1e6).toFixed(2) + "M" : "-";
    const macsTxt = isNum(stats.macs_m) ? stats.macs_m.toFixed(2) + "M" : "-";
    const onnxTxt = isNum(stats.onnx_mb) ? stats.onnx_mb.toFixed(2) + " MB" : "-";
    els.mcuModelStats.textContent = t("model_stats_fmt", {
      size: sizeTxt,
      params: paramsTxt,
      macs: macsTxt,
      onnx: onnxTxt,
    });
  }

  function renderTable(data) {
    const rows = rowsOf(data);
    const bestEpoch = data.best ? data.best.epoch : -1;
    const lastEp = rows.length ? rows[rows.length - 1] : null;
    const sig = [
      state.lang,
      state.sortAsc ? "a" : "d",
      state.tableLimit,
      rows.length,
      bestEpoch,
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
      const cells = [
        r.epoch === bestEpoch ? t("best_tag", { ep: r.epoch }) : String(r.epoch),
        fmtNum(r.train_loss, 4),
        fmtNum(r.val_loss, 4),
        fmtPct(r.precision),
        fmtPct(r.recall),
        fmtPct(r.f1),
        fmtPct(r.map50),
        fmtPct(r.map5095),
      ];
      cells.forEach(function (txt, idx) {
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
        const clk = isNum(p.clock_mhz) ? " (" + p.clock_mhz + " MHz)" : "";
        opt.textContent = p.name + clk;
        els.selTarget.appendChild(opt);
      });
    }
    if (activeId && els.selTarget.value !== activeId) {
      els.selTarget.value = activeId;
    }
  }

  function renderRunOptions(activeRunValue) {
    const runs = state.runsCache || [];
    const sig = state.lang + "|" + runs.map(function (r) { return r.run_id + ":" + r.name + ":" + (r.epochs_done || 0); }).join("|");
    if (sig !== state.lastRunsSig) {
      state.lastRunsSig = sig;
      els.selRun.textContent = "";

      const demoGroup = document.createElement("optgroup");
      demoGroup.label = t("group_demo");
      const o5 = document.createElement("option");
      o5.value = "demo:yolov5n";
      o5.textContent = t("demo_v5");
      demoGroup.appendChild(o5);
      const o8 = document.createElement("option");
      o8.value = "demo:yolov8n";
      o8.textContent = t("demo_v8");
      demoGroup.appendChild(o8);
      els.selRun.appendChild(demoGroup);

      if (runs.length) {
        const runGroup = document.createElement("optgroup");
        runGroup.label = t("group_runs");
        runs.forEach(function (r) {
          const opt = document.createElement("option");
          opt.value = "run:" + r.run_id;
          const ep = isNum(r.epochs_done) ? r.epochs_done : (isNum(r.epochs) ? r.epochs : 0);
          opt.textContent = r.name + " (" + ep + " ep)";
          runGroup.appendChild(opt);
        });
        els.selRun.appendChild(runGroup);
      }
    }
    if (activeRunValue && Array.from(els.selRun.options).some(function (o) { return o.value === activeRunValue; })) {
      els.selRun.value = activeRunValue;
    }
  }

  function activeRunKeyFromData(data) {
    const run = data.run || {};
    if (data.demo_mode || run.demo_mode) {
      const arch = String(run.arch || "").toLowerCase();
      const name = String(run.name || "").toLowerCase();
      if (arch === "yolov8_v11" || name.indexOf("v8") >= 0) return "demo:yolov8n";
      return "demo:yolov5n";
    }
    if (run.id) return "run:" + run.id;
    return "";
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

    const locale = state.lang === "id" ? "id-ID" : "en-US";
    const timeStr = new Date().toLocaleTimeString(locale, { hour12: false });
    const elapsedS = isNum(status.elapsed_s) ? status.elapsed_s : data.elapsed_s;
    const timingParts = [t("updated_fmt", { time: timeStr })];
    if (isNum(elapsedS)) timingParts.push(t("elapsed_fmt", { s: elapsedS.toFixed(1) }));
    els.progressTiming.textContent = timingParts.join(" | ");

    const runLabel = run.name || (data.environment && data.environment.model && data.environment.model.name) || "active run";
    const msg = status.message || (done > 0 ? t("no_runs_msg", { name: runLabel, done: done }) : t("waiting_run_msg", { name: runLabel }));
    els.statusSubtitle.textContent = msg;
    els.progressStateText.textContent = msg;

    if (st === "failed" || st === "error") {
      els.errorBanner.classList.remove("hidden");
      els.errorDetail.textContent = msg;
    } else {
      els.errorBanner.classList.add("hidden");
    }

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

    renderEnvironment(data);
    renderTargetOptions(data);
    renderRunOptions(activeRunKeyFromData(data));
    renderSystemTelemetry(data);
    renderTelemetryCanvas(data);
    renderMcuEstimator(data);
    renderCharts(data);
    renderTable(data);
    renderArtifacts(data);
  }

  async function fetchJsonWithTimeout(url, options) {
    const ctrl = new AbortController();
    const timer = setTimeout(function () {
      ctrl.abort();
    }, FETCH_TIMEOUT_MS);
    try {
      const opts = Object.assign({ cache: "no-store", signal: ctrl.signal }, options || {});
      const resp = await fetch(url, opts);
      let body = null;
      try {
        body = await resp.json();
      } catch (_) {}
      if (!resp.ok) {
        const msg = (body && (body.error || body.message)) || ("HTTP " + resp.status);
        const err = new Error(msg);
        err.status = resp.status;
        throw err;
      }
      return body;
    } finally {
      clearTimeout(timer);
    }
  }

  async function refreshRunsList() {
    try {
      const res = await fetchJsonWithTimeout("/api/runs");
      if (res && Array.isArray(res.runs)) {
        state.runsCache = res.runs;
        renderRunOptions(state.lastData ? activeRunKeyFromData(state.lastData) : "");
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
      const reason = err && err.name === "AbortError" ? t("err_timeout") : ((err && err.message) || t("err_network"));
      els.errorDetail.textContent = t("err_fetch", { reason: reason });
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
      const reason = err && err.name === "AbortError" ? t("err_timeout") : ((err && err.message) || t("err_network"));
      els.errorDetail.textContent = t("err_switch", { reason: reason });
    }
  }

  async function downloadChartPng() {
    const ctrl = new AbortController();
    const timer = setTimeout(function () {
      ctrl.abort();
    }, FETCH_TIMEOUT_MS);
    try {
      const resp = await fetch("/api/chart.png", { cache: "no-store", signal: ctrl.signal });
      if (resp.status === 501) {
        showNotice(t("png_unavailable"));
        return;
      }
      if (!resp.ok) {
        throw new Error("HTTP " + resp.status);
      }
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "mcu_yolo_training_chart.png";
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(function () {
        URL.revokeObjectURL(url);
      }, 1500);
      showNotice(t("png_saved"));
    } catch (err) {
      const reason = err && err.name === "AbortError" ? t("err_timeout") : ((err && err.message) || t("err_network"));
      showNotice(t("png_failed", { reason: reason }));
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
      const padR = 16;
      const pw = Math.max(1, rect.width - padL - padR);
      const ratio = Math.max(0, Math.min(1, (clientX - rect.left - padL) / pw));
      state.telTipIdx = Math.round(ratio * Math.max(0, hist.length - 1));
      renderTelemetryCanvas(state.lastData);
    }

    canvas.addEventListener("pointermove", function (ev) {
      pickClientX(ev.clientX);
    });
    canvas.addEventListener("click", function (ev) {
      pickClientX(ev.clientX);
    });
    canvas.addEventListener("pointerleave", function (ev) {
      if (ev.pointerType === "mouse") {
        state.telTipIdx = null;
        if (state.lastData) renderTelemetryCanvas(state.lastData);
      }
    });
    canvas.addEventListener("keydown", function (ev) {
      const hist = (state.lastData && state.lastData.telemetry_history) || [];
      if (!hist.length) return;
      if (ev.key === "ArrowLeft") {
        ev.preventDefault();
        const cur = isNum(state.telTipIdx) ? state.telTipIdx : hist.length - 1;
        state.telTipIdx = Math.max(0, cur - 1);
        renderTelemetryCanvas(state.lastData);
      } else if (ev.key === "ArrowRight") {
        ev.preventDefault();
        const cur = isNum(state.telTipIdx) ? state.telTipIdx : hist.length - 1;
        state.telTipIdx = Math.min(hist.length - 1, cur + 1);
        renderTelemetryCanvas(state.lastData);
      } else if (ev.key === "Escape") {
        state.telTipIdx = null;
        renderTelemetryCanvas(state.lastData);
      }
    });

    if (typeof ResizeObserver === "function") {
      const ro = new ResizeObserver(function () {
        if (state.activeTelMetric && state.lastData) {
          renderTelemetryCanvas(state.lastData);
        }
      });
      ro.observe(els.telCanvasWrap);
    }
  }

  function startPolling() {
    if (state.timerId !== null) clearInterval(state.timerId);
    state.timerId = setInterval(function () {
      if (!state.paused && !document.hidden) {
        pollOnce();
      }
    }, POLL_MS);
  }

  /* Event Bindings */
  els.btnPause.addEventListener("click", function () {
    state.paused = !state.paused;
    els.btnPause.setAttribute("aria-pressed", state.paused ? "true" : "false");
    els.btnPause.textContent = state.paused ? t("btn_resume") : t("btn_pause");
  });

  els.btnRefresh.addEventListener("click", function () {
    refreshRunsList();
    pollOnce();
  });

  els.btnDownloadPng.addEventListener("click", function () {
    downloadChartPng();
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

  els.btnLangEn.addEventListener("click", function () {
    applyLang("en");
  });

  els.btnLangId.addEventListener("click", function () {
    applyLang("id");
  });

  els.btnTheme.addEventListener("click", function () {
    applyTheme(state.theme === "dark" ? "light" : "dark");
  });

  els.btnCloseNotice.addEventListener("click", hideNotice);

  els.selRun.addEventListener("change", function () {
    const val = els.selRun.value || "";
    const optText = els.selRun.options[els.selRun.selectedIndex]
      ? els.selRun.options[els.selRun.selectedIndex].textContent
      : val;
    if (val.indexOf("demo:") === 0) {
      const profile = val.slice(5);
      postSelection("/api/run/select", { demo: true, profile: profile }, "switch_ok_run", optText);
    } else if (val.indexOf("run:") === 0) {
      const runId = val.slice(4);
      postSelection("/api/run/select", { run_id: runId }, "switch_ok_run", optText);
    }
  });

  els.selTarget.addEventListener("change", function () {
    const targetId = els.selTarget.value || "";
    if (!targetId) return;
    const optText = els.selTarget.options[els.selTarget.selectedIndex]
      ? els.selTarget.options[els.selTarget.selectedIndex].textContent
      : targetId;
    postSelection("/api/target/select", { target_id: targetId }, "switch_ok_target", optText);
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
      if (m) setTelMetric(m);
    });
  });

  document.querySelectorAll("[data-tel-tab]").forEach(function (tab) {
    tab.addEventListener("click", function () {
      const m = tab.getAttribute("data-tel-tab");
      if (!m) return;
      state.activeTelMetric = m;
      state.telTipIdx = null;
      updateTelDrawerButtons();
      if (state.lastData) renderTelemetryCanvas(state.lastData);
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
    if (!document.hidden && !state.paused) {
      pollOnce();
    }
  });

  document.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape") {
      els.chartLoss.removeAttribute("data-tip-epoch");
      els.chartMetrics.removeAttribute("data-tip-epoch");
      const g1 = els.chartLoss.querySelector(".hover-guide");
      const g2 = els.chartMetrics.querySelector(".hover-guide");
      if (g1) g1.setAttribute("visibility", "hidden");
      if (g2) g2.setAttribute("visibility", "hidden");
      els.tooltipLoss.classList.add("hidden");
      els.tooltipMetrics.classList.add("hidden");
      if (state.telTipIdx !== null) {
        state.telTipIdx = null;
        if (state.lastData) renderTelemetryCanvas(state.lastData);
      }
    }
  });

  bindTelemetryCanvasEvents();
  initPreferences();
  refreshRunsList();
  pollOnce();
  startPolling();
})();
