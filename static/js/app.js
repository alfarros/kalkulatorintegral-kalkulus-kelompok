/* ==========================================================================
   KalkulusKu — Frontend Vanilla JS (Fetch API, KaTeX, Plotly, Toast)
   ========================================================================== */

(function () {
  "use strict";

  // Konfigurasi per mode kalkulator (teks halaman, field yang tampil, hash URL, contoh)
  const MODES = {
    indefinite: {
      hash: "#tak-tentu",
      topic: "Integral",
      label: "Integral Tak Tentu",
      title: "Kalkulator Integral Tak Tentu",
      subtitle: "Hitung antiturunan simbolik lengkap dengan langkah penyelesaian dan grafik fungsi f(x).",
      previewHint: "Ketik fungsi f(x) untuk melihat pratinjau integral…",
      endpoint: "/api/integrate",
    },
    definite: {
      hash: "#tentu",
      topic: "Integral",
      label: "Integral Tentu",
      title: "Kalkulator Integral Tentu",
      subtitle: "Hitung nilai simbolik & aproksimasi numerik pada batas [a, b] beserta area terarsir pada grafik.",
      previewHint: "Ketik fungsi f(x) untuk melihat pratinjau integral…",
      endpoint: "/api/integrate",
    },
    limit: {
      hash: "#limit",
      topic: "Limit",
      label: "Hitung Limit",
      title: "Kalkulator Limit",
      subtitle: "Hitung limit fungsi saat x mendekati suatu titik (dua sisi, kiri, kanan, atau tak hingga) beserta langkahnya.",
      previewHint: "Ketik fungsi f(x) dan titik a untuk melihat pratinjau limit…",
      endpoint: "/api/limit",
      lowerLabel: "Titik x mendekati (a)",
      lowerPlaceholder: "misal: 0, 2, pi, -oo, atau +oo",
      examples: [
        { expr: "(x^2-1)/(x-1)", lower: "1", desc: "Faktorisasi (x → 1)" },
        { expr: "sin(x)/x", lower: "0", desc: "Bentuk 0/0 (x → 0)" },
        { expr: "(1-cos(x))/x^2", lower: "0", desc: "L'Hôpital (x → 0)" },
        { expr: "1/x", lower: "0", direction: "right", desc: "Tak hingga (x → 0⁺)" },
        { expr: "1/x", lower: "0", direction: "both", desc: "Limit tidak ada (x → 0)" },
        { expr: "(2x^2+1)/(x^2-3)", lower: "+oo", desc: "Rasional (x → ∞)" },
        { expr: "(1+1/x)^x", lower: "+oo", desc: "Bilangan e (x → ∞)" },
      ],
    },
    derivative: {
      hash: "#turunan",
      topic: "Turunan",
      label: "Hitung Turunan",
      title: "Kalkulator Turunan",
      subtitle: "Hitung turunan ke-n dari f(x) dengan langkah aturan turunan, opsional di titik x = a, beserta grafik f dan turunannya.",
      previewHint: "Ketik fungsi f(x) untuk melihat pratinjau turunan…",
      endpoint: "/api/derive",
      lowerLabel: "Hitung di x = a (opsional)",
      lowerPlaceholder: "kosongkan, atau misal: 1, pi/2",
      examples: [
        { expr: "x^3+2x", lower: "", order: "1", desc: "Aturan pangkat" },
        { expr: "x^2*sin(x)", lower: "", order: "1", desc: "Aturan perkalian" },
        { expr: "ln(x)/x", lower: "", order: "1", desc: "Aturan hasil bagi" },
        { expr: "sin(x^2)", lower: "", order: "1", desc: "Aturan rantai" },
        { expr: "e^(2x)", lower: "", order: "3", desc: "Turunan ke-3" },
        { expr: "x^3-3x", lower: "2", order: "2", desc: "f'' di x = 2" },
      ],
    },
  };

  // State aplikasi
  const state = {
    mode: "indefinite", // "indefinite" | "definite" | "limit" | "derivative"
    isLoading: false,
    lastQuery: null,
    lastPlainResult: "",
    lastResultLatex: "",
    lastFocusedBound: "lower",
    previewAbort: null,
  };

  // Referensi elemen DOM utama
  const el = {
    // Navigasi & Sidebar
    sidebar: document.getElementById("sidebar"),
    sidebarBackdrop: document.getElementById("sidebar-backdrop"),
    mobileMenuBtn: document.getElementById("mobile-menu-btn"),
    sidebarCloseBtn: document.getElementById("sidebar-close-btn"),
    navIndefinite: document.getElementById("nav-indefinite"),
    navDefinite: document.getElementById("nav-definite"),
    navLimit: document.getElementById("nav-limit"),
    navDerivative: document.getElementById("nav-derivative"),
    btnStartCalc: document.getElementById("btn-start-calc"),

    // Header Halaman
    breadcrumbTopic: document.getElementById("breadcrumb-topic"),
    breadcrumbMode: document.getElementById("breadcrumb-mode"),
    pageTitle: document.getElementById("page-title"),
    pageSubtitle: document.getElementById("page-subtitle"),

    // Form Input
    form: document.getElementById("integral-form"),
    exprInput: document.getElementById("expr-input"),
    btnClearExpr: document.getElementById("btn-clear-expr"),
    boundsRow: document.getElementById("bounds-row"),
    lowerInput: document.getElementById("lower-input"),
    upperInput: document.getElementById("upper-input"),
    labelLower: document.getElementById("label-lower"),
    fieldUpper: document.getElementById("field-upper"),
    fieldOrder: document.getElementById("field-order"),
    fieldDirection: document.getElementById("field-direction"),
    orderInput: document.getElementById("order-input"),
    directionInput: document.getElementById("direction-input"),
    examplesList: document.getElementById("examples-list"),
    previewMath: document.getElementById("preview-math"),
    previewHint: document.getElementById("preview-hint"),

    // Aksi & Contoh
    btnSubmit: document.getElementById("btn-submit"),
    btnSpinner: document.getElementById("btn-spinner"),
    btnSubmitIcon: document.getElementById("btn-submit-icon"),
    btnSubmitText: document.getElementById("btn-submit-text"),
    btnExamples: document.getElementById("btn-examples"),
    examplesMenu: document.getElementById("examples-menu"),

    // Hasil
    resultsStack: document.getElementById("results-stack"),
    resultCard: document.getElementById("result-card"),
    statusBadge: document.getElementById("status-badge"),
    resultProblem: document.getElementById("result-problem"),
    resultSymbolic: document.getElementById("result-symbolic"),
    numericChip: document.getElementById("numeric-chip"),
    resultNote: document.getElementById("result-note"),
    btnCopyResult: document.getElementById("btn-copy-result"),
    copyBtnText: document.getElementById("copy-btn-text"),

    // Langkah Penyelesaian
    stepsToggle: document.getElementById("steps-toggle"),
    stepsBody: document.getElementById("steps-body"),
    stepCountPill: document.getElementById("step-count-pill"),
    stepsList: document.getElementById("steps-list"),

    // Grafik
    graphSubtitle: document.getElementById("graph-subtitle"),
    plotXmin: document.getElementById("plot-xmin"),
    plotXmax: document.getElementById("plot-xmax"),
    btnApplyRange: document.getElementById("btn-apply-range"),
    btnResetRange: document.getElementById("btn-reset-range"),
    plotContainer: document.getElementById("plot-container"),

    // Toast
    toastContainer: document.getElementById("toast-container"),
  };

  /* ========================================================================
     Utilitas: Debounce, KaTeX, Toast
     ======================================================================== */

  function debounce(fn, delayMs) {
    let timerId = null;
    return function (...args) {
      clearTimeout(timerId);
      timerId = setTimeout(() => fn.apply(this, args), delayMs);
    };
  }

  function renderKatex(targetEl, latexStr, displayMode = true) {
    if (!targetEl) return;
    if (typeof window.katex === "undefined") {
      targetEl.textContent = latexStr;
      return;
    }
    try {
      window.katex.render(latexStr, targetEl, {
        displayMode,
        throwOnError: false,
        strict: false,
      });
    } catch (_err) {
      targetEl.textContent = latexStr;
    }
  }

  function showToast(message, type = "error", title = "") {
    if (!el.toastContainer) return;

    const defaultTitles = {
      error: "Terjadi Kesalahan",
      success: "Berhasil",
      info: "Informasi",
    };

    const toast = document.createElement("div");
    toast.className = `toast toast-${type}`;
    toast.setAttribute("role", "alert");

    const body = document.createElement("div");
    body.className = "toast-body";

    const titleEl = document.createElement("div");
    titleEl.className = "toast-title";
    titleEl.textContent = title || defaultTitles[type] || "Notifikasi";

    const msgEl = document.createElement("div");
    msgEl.textContent = message;

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "toast-close";
    closeBtn.setAttribute("aria-label", "Tutup notifikasi");
    closeBtn.innerHTML = "&times;";

    body.appendChild(titleEl);
    body.appendChild(msgEl);
    toast.appendChild(body);
    toast.appendChild(closeBtn);
    el.toastContainer.appendChild(toast);

    const dismiss = () => {
      if (toast.parentNode) {
        toast.remove();
      }
    };

    closeBtn.addEventListener("click", dismiss);
    setTimeout(dismiss, 4600);
  }

  /* ========================================================================
     Manajemen Mode (Tak Tentu vs Tentu) & Sinkronisasi URL Hash
     ======================================================================== */

  function setMode(mode, updateHash = true) {
    const normalized = MODES[mode] ? mode : "indefinite";
    const cfg = MODES[normalized];
    const modeChanged = state.mode !== normalized;
    // Kolom a/b punya arti berbeda pada limit & turunan, jadi isinya dikosongkan saat berpindah
    const resetBounds =
      modeChanged && [state.mode, normalized].some((m) => m === "limit" || m === "derivative");
    state.mode = normalized;

    const isDefinite = normalized === "definite";
    const isLimit = normalized === "limit";
    const isDerivative = normalized === "derivative";

    // Sembunyikan hasil mode sebelumnya saat berpindah mode agar tampilan tetap bersih
    if (modeChanged && el.resultsStack) {
      el.resultsStack.classList.add("hidden");
    }

    // Update status aktif pada sidebar
    [
      [el.navIndefinite, "indefinite"],
      [el.navDefinite, "definite"],
      [el.navLimit, "limit"],
      [el.navDerivative, "derivative"],
    ].forEach(([btn, key]) => {
      const active = key === normalized;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-current", active ? "page" : "false");
    });

    // Update breadcrumb, judul, dan subjudul
    el.breadcrumbTopic.textContent = cfg.topic;
    el.breadcrumbMode.textContent = cfg.label;
    el.pageTitle.textContent = cfg.title;
    el.pageSubtitle.textContent = cfg.subtitle;

    // Field tambahan: baris batas/parameter, label titik a, orde, dan arah
    el.boundsRow.classList.toggle("hidden", !(isDefinite || isLimit || isDerivative));
    el.fieldUpper.classList.toggle("hidden", !isDefinite);
    el.fieldOrder.classList.toggle("hidden", !isDerivative);
    el.fieldDirection.classList.toggle("hidden", !isLimit);
    el.labelLower.textContent = cfg.lowerLabel || "Batas bawah (a)";
    el.lowerInput.placeholder = cfg.lowerPlaceholder || "misal: 0 atau -oo";
    if (resetBounds) {
      el.lowerInput.value = "";
      el.upperInput.value = "";
    }

    // Chip tak hingga dipakai pada integral tentu dan limit
    document.querySelectorAll(".definite-only").forEach((node) => {
      node.classList.toggle("hidden", !(isDefinite || isLimit));
    });

    renderExamples(normalized);

    // Sinkronkan URL hash agar mode bertahan saat refresh
    if (updateHash && window.location.hash !== cfg.hash) {
      history.replaceState(null, "", cfg.hash);
    }

    // Perbarui pratinjau KaTeX sesuai mode baru
    if (el.exprInput.value.trim()) {
      requestPreview();
    } else {
      resetPreview();
    }
  }

  function syncModeFromHash() {
    const hash = window.location.hash.toLowerCase();
    const found = Object.keys(MODES).find((key) => MODES[key].hash === hash);
    if (found) {
      setMode(found, false);
    } else if (hash === "#definite") {
      setMode("definite", false);
    } else {
      setMode("indefinite", false);
    }
  }

  /* ========================================================================
     Pratinjau KaTeX Real-time (Debounce 300ms)
     ======================================================================== */

  function resetPreview() {
    el.previewHint.textContent = "";
    const hint = MODES[state.mode].previewHint;
    el.previewMath.innerHTML = "";
    const span = document.createElement("span");
    span.className = "preview-placeholder";
    span.textContent = hint;
    el.previewMath.appendChild(span);
  }

  async function requestPreview() {
    const expr = el.exprInput.value.trim();
    el.btnClearExpr.classList.toggle("hidden", expr.length === 0);

    if (!expr) {
      resetPreview();
      return;
    }

    // Batalkan permintaan pratinjau sebelumnya jika user masih mengetik
    if (state.previewAbort) {
      state.previewAbort.abort();
    }
    state.previewAbort = new AbortController();

    try {
      const response = await fetch("/api/preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: state.previewAbort.signal,
        body: JSON.stringify({
          expression: expr,
          mode: state.mode,
          lower: el.lowerInput.value.trim(),
          upper: el.upperInput.value.trim(),
          order: el.orderInput.value,
          direction: el.directionInput.value,
        }),
      });
      const data = await response.json();

      if (data.valid && data.latex) {
        el.previewHint.textContent = "";
        renderKatex(el.previewMath, data.latex, true);
      } else {
        el.previewHint.textContent = data.error || "Periksa penulisan ekspresi…";
      }
    } catch (err) {
      if (err.name !== "AbortError") {
        el.previewHint.textContent = "";
      }
    }
  }

  const debouncedPreview = debounce(requestPreview, 300);

  /* ========================================================================
     Submit Perhitungan Integral
     ======================================================================== */

  function setLoading(loading) {
    state.isLoading = loading;
    el.btnSubmit.disabled = loading;
    el.btnSpinner.classList.toggle("hidden", !loading);
    el.btnSubmitIcon.classList.toggle("hidden", loading);
    el.btnSubmitText.textContent = loading ? "Menghitung…" : "Hitung";
  }

  async function submitIntegral(event) {
    event.preventDefault();
    if (state.isLoading) return;

    const expression = el.exprInput.value.trim();
    const lower = el.lowerInput.value.trim();
    const upper = el.upperInput.value.trim();

    if (!expression) {
      showToast("Silakan masukkan fungsi f(x) terlebih dahulu.", "error", "Input Kosong");
      el.exprInput.focus();
      return;
    }

    if (state.mode === "definite" && (!lower || !upper)) {
      showToast(
        "Masukkan batas bawah (a) dan batas atas (b) untuk menghitung integral tentu.",
        "error",
        "Batas Belum Lengkap"
      );
      (!lower ? el.lowerInput : el.upperInput).focus();
      return;
    }

    if (state.mode === "limit" && !lower) {
      showToast(
        "Masukkan titik a yang didekati x untuk menghitung limit.",
        "error",
        "Titik Belum Diisi"
      );
      el.lowerInput.focus();
      return;
    }

    const order = el.orderInput.value;
    const direction = el.directionInput.value;
    const cfg = MODES[state.mode];
    const isPointMode = state.mode === "limit" || state.mode === "derivative";
    const payload = isPointMode
      ? { expression, point: lower, order, direction }
      : { expression, mode: state.mode, lower, upper };

    setLoading(true);

    try {
      const response = await fetch(cfg.endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      const data = await response.json();

      if (!response.ok || data.error) {
        showToast(data.error || "Gagal menghitung. Periksa kembali input Anda.", "error");
        return;
      }

      state.lastQuery = {
        expression,
        mode: data.mode,
        lower,
        upper,
        point: lower,
        order,
        direction,
        status: data.status,
        defaultXMin: data.plot ? data.plot.default_x_min : -5,
        defaultXMax: data.plot ? data.plot.default_x_max : 5,
      };

      renderResult(data);
      renderSteps(data.steps || []);
      renderPlot(data.plot);

      // Tampilkan stack kartu hasil dengan animasi halus
      el.resultsStack.classList.remove("hidden");
      retriggerRevealAnimations();

      // Gulir halus ke kartu hasil bila belum terlihat penuh
      el.resultCard.scrollIntoView({ behavior: "smooth", block: "nearest" });
    } catch (_err) {
      showToast(
        "Tidak dapat terhubung ke server Flask. Pastikan server berjalan.",
        "error",
        "Koneksi Gagal"
      );
    } finally {
      setLoading(false);
    }
  }

  function retriggerRevealAnimations() {
    el.resultsStack.querySelectorAll(".animate-reveal").forEach((card) => {
      card.classList.remove("animate-reveal");
      void card.offsetWidth; // trigger reflow ringan
      card.classList.add("animate-reveal");
    });
  }

  /* ========================================================================
     Render Kartu Hasil
     ======================================================================== */

  function renderResult(data) {
    // Status badge
    el.statusBadge.textContent = data.status_label || "Berhasil";
    el.statusBadge.className = `status-badge status-${data.status || "success"}`;

    // Soal integral
    renderKatex(el.resultProblem, `${data.problem_latex} =`, false);

    // Hasil simbolik utama
    renderKatex(el.resultSymbolic, data.result_latex || "", true);

    // Simpan teks hasil untuk tombol Salin
    state.lastPlainResult = data.plain_result || "";
    state.lastResultLatex = data.result_latex || "";
    el.copyBtnText.textContent = "Salin hasil";

    // Chip aproksimasi numerik
    if (data.numeric_approx !== null && data.numeric_approx !== undefined) {
      el.numericChip.textContent = `≈ ${data.numeric_approx}`;
      el.numericChip.classList.remove("hidden");
    } else {
      el.numericChip.classList.add("hidden");
      el.numericChip.textContent = "";
    }

    // Catatan tambahan (divergensi / non-elementer)
    if (data.note) {
      el.resultNote.textContent = data.note;
      el.resultNote.className = "result-note";
      if (data.status === "divergent") {
        el.resultNote.classList.add("is-danger");
      } else if (data.status === "no_closed_form") {
        el.resultNote.classList.add("is-warning");
      }
      el.resultNote.classList.remove("hidden");
    } else {
      el.resultNote.classList.add("hidden");
    }
  }

  /* ========================================================================
     Render Langkah Penyelesaian (Vertical Stepper)
     ======================================================================== */

  function renderSteps(steps) {
    el.stepsList.innerHTML = "";
    el.stepCountPill.textContent = `${steps.length} langkah`;

    // Default terbuka setiap ada hasil baru
    el.stepsToggle.setAttribute("aria-expanded", "true");
    el.stepsBody.classList.remove("is-collapsed");

    steps.forEach((step) => {
      const li = document.createElement("li");
      li.className = "step-item";

      const numBadge = document.createElement("div");
      numBadge.className = "step-number";
      numBadge.textContent = String(step.number);

      const content = document.createElement("div");
      content.className = "step-content";

      const head = document.createElement("div");
      head.className = "step-head";

      const title = document.createElement("h3");
      title.className = "step-title";
      title.textContent = step.title;
      head.appendChild(title);

      if (step.method) {
        const tag = document.createElement("span");
        tag.className = "step-method-tag";
        tag.textContent = step.method;
        head.appendChild(tag);
      }

      content.appendChild(head);

      if (step.description) {
        const desc = document.createElement("p");
        desc.className = "step-desc";
        desc.textContent = step.description;
        content.appendChild(desc);
      }

      if (step.latex) {
        const mathBox = document.createElement("div");
        mathBox.className = "step-math";
        renderKatex(mathBox, step.latex, true);
        content.appendChild(mathBox);
      }

      if (step.note) {
        const note = document.createElement("p");
        note.className = "step-note";
        note.textContent = `Catatan: ${step.note}`;
        content.appendChild(note);
      }

      li.appendChild(numBadge);
      li.appendChild(content);
      el.stepsList.appendChild(li);
    });
  }

  /* ========================================================================
     Render Grafik Plotly & Kontrol Rentang x
     ======================================================================== */

  function renderPlot(plotData) {
    if (!plotData || !el.plotContainer) return;

    // Sinkronkan input rentang x
    el.plotXmin.value = plotData.x_min;
    el.plotXmax.value = plotData.x_max;
    el.graphSubtitle.textContent = plotData.expression_label || "Kurva y = f(x)";

    if (typeof window.Plotly === "undefined") {
      el.plotContainer.innerHTML =
        '<p style="padding:24px;text-align:center;color:#64748B;">Plotly.js belum dimuat. Periksa koneksi internet untuk melihat grafik.</p>';
      return;
    }

    const traces = [];
    const fillColor = plotData.is_divergent
      ? "rgba(185, 28, 28, 0.14)"
      : "rgba(37, 99, 235, 0.18)";
    const fillLineColor = plotData.is_divergent
      ? "rgba(185, 28, 28, 0.35)"
      : "rgba(37, 99, 235, 0.35)";

    // Trace area terarsir (hanya integral tentu)
    (plotData.shaded_segments || []).forEach((seg, idx) => {
      traces.push({
        x: seg.x,
        y: seg.y,
        type: "scatter",
        mode: "lines",
        fill: "tozeroy",
        fillcolor: fillColor,
        line: { color: fillLineColor, width: 1 },
        name: plotData.is_divergent ? "Area (divergen)" : "Area integral [a, b]",
        showlegend: idx === 0,
        hoverinfo: "skip",
      });
    });

    // Trace kurva utama f(x)
    traces.push({
      x: plotData.x,
      y: plotData.y,
      type: "scatter",
      mode: "lines",
      name: plotData.expression_label || "f(x)",
      line: { color: "#2563EB", width: 2.5 },
      connectgaps: false,
      hovertemplate: "x = %{x:.4f}<br>f(x) = %{y:.4f}<extra></extra>",
    });

    // Kurva tambahan (misal turunan f'(x) pada kalkulator turunan)
    (plotData.extra_curves || []).forEach((curve) => {
      traces.push({
        x: curve.x,
        y: curve.y,
        type: "scatter",
        mode: "lines",
        name: curve.name,
        line: { color: "#F97316", width: 2.5, dash: "dash" },
        connectgaps: false,
        hovertemplate: "x = %{x:.4f}<br>y = %{y:.4f}<extra></extra>",
      });
    });

    // Garis vertikal untuk batas a, b dan asimtot vertikal
    const shapes = [];
    const annotations = [];

    (plotData.bound_markers || []).forEach((marker) => {
      shapes.push({
        type: "line",
        x0: marker.x,
        x1: marker.x,
        y0: 0,
        y1: 1,
        yref: "paper",
        line: { color: "#0EA5E9", width: 1.5, dash: "dot" },
      });
      annotations.push({
        x: marker.x,
        y: 1.02,
        yref: "paper",
        text: marker.label,
        showarrow: false,
        font: { size: 11, color: "#0369A1", family: "Inter, sans-serif" },
      });
    });

    (plotData.asymptotes || []).forEach((ax) => {
      shapes.push({
        type: "line",
        x0: ax,
        x1: ax,
        y0: 0,
        y1: 1,
        yref: "paper",
        line: { color: "#DC2626", width: 1.5, dash: "dash" },
      });
      annotations.push({
        x: ax,
        y: 0.96,
        yref: "paper",
        xanchor: "left",
        xshift: 4,
        text: `asimtot x = ${ax}`,
        showarrow: false,
        font: { size: 11, color: "#B91C1C", family: "Inter, sans-serif" },
      });
    });

    const layout = {
      margin: { t: 28, r: 20, b: 44, l: 52 },
      paper_bgcolor: "#FFFFFF",
      plot_bgcolor: "#FFFFFF",
      font: { family: "Inter, system-ui, sans-serif", size: 12, color: "#334155" },
      xaxis: {
        title: { text: "x", standoff: 8 },
        range: [plotData.x_min, plotData.x_max],
        gridcolor: "#E2E8F0",
        zerolinecolor: "#94A3B8",
        zerolinewidth: 1.3,
      },
      yaxis: {
        title: { text: "f(x)", standoff: 8 },
        range: plotData.y_range,
        gridcolor: "#E2E8F0",
        zerolinecolor: "#94A3B8",
        zerolinewidth: 1.3,
      },
      legend: {
        orientation: "h",
        y: -0.22,
        x: 0,
        font: { size: 12 },
      },
      shapes,
      annotations,
      hovermode: "closest",
    };

    const config = {
      responsive: true,
      displaylogo: false,
      modeBarButtonsToRemove: ["lasso2d", "select2d", "autoScale2d"],
    };

    window.Plotly.react(el.plotContainer, traces, layout, config);
  }

  async function updatePlotRange(resetToDefault = false) {
    if (!state.lastQuery) return;

    const xMin = resetToDefault ? state.lastQuery.defaultXMin : Number(el.plotXmin.value);
    const xMax = resetToDefault ? state.lastQuery.defaultXMax : Number(el.plotXmax.value);

    if (!Number.isFinite(xMin) || !Number.isFinite(xMax) || xMin >= xMax) {
      showToast("Nilai x min harus lebih kecil dari x max.", "error", "Rentang Tidak Valid");
      return;
    }

    el.btnApplyRange.disabled = true;
    try {
      const response = await fetch("/api/plot", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          expression: state.lastQuery.expression,
          mode: state.lastQuery.mode,
          lower: state.lastQuery.lower,
          upper: state.lastQuery.upper,
          point: state.lastQuery.point,
          order: state.lastQuery.order,
          status: state.lastQuery.status,
          x_min: xMin,
          x_max: xMax,
        }),
      });
      const data = await response.json();
      if (!response.ok || data.error) {
        showToast(data.error || "Gagal memperbarui rentang grafik.", "error");
        return;
      }
      renderPlot(data.plot);
    } catch (_err) {
      showToast("Gagal memperbarui grafik. Periksa koneksi ke server.", "error");
    } finally {
      el.btnApplyRange.disabled = false;
    }
  }

  /* ========================================================================
     Salin Hasil, Sisip Cepat, Dropdown Contoh, Drawer & Modal
     ======================================================================== */

  async function copyResult() {
    const textToCopy = state.lastPlainResult || state.lastResultLatex;
    if (!textToCopy) return;

    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(textToCopy);
      } else {
        const temp = document.createElement("textarea");
        temp.value = textToCopy;
        temp.style.position = "fixed";
        temp.style.opacity = "0";
        document.body.appendChild(temp);
        temp.select();
        document.execCommand("copy");
        temp.remove();
      }
      el.copyBtnText.textContent = "Tersalin!";
      showToast("Hasil berhasil disalin ke clipboard.", "success", "Tersalin");
      setTimeout(() => {
        el.copyBtnText.textContent = "Salin hasil";
      }, 1800);
    } catch (_err) {
      showToast("Gagal menyalin hasil ke clipboard.", "error");
    }
  }

  function insertAtCursor(inputEl, snippet) {
    const start = inputEl.selectionStart ?? inputEl.value.length;
    const end = inputEl.selectionEnd ?? inputEl.value.length;
    const before = inputEl.value.slice(0, start);
    const after = inputEl.value.slice(end);
    inputEl.value = before + snippet + after;
    const nextPos = start + snippet.length;
    inputEl.focus();
    inputEl.setSelectionRange(nextPos, nextPos);
    debouncedPreview();
  }

  function toggleDropdown(forceOpen) {
    const isOpen =
      typeof forceOpen === "boolean"
        ? forceOpen
        : el.examplesMenu.classList.contains("hidden");
    el.examplesMenu.classList.toggle("hidden", !isOpen);
    el.btnExamples.setAttribute("aria-expanded", String(isOpen));
  }

  function renderExamples(mode) {
    if (!el.examplesList) return;
    el.examplesList.innerHTML = "";

    // Mode integral memakai contoh yang ada di HTML; limit & turunan punya daftar sendiri
    const examples = MODES[mode].examples;
    el.examplesList.classList.toggle("hidden", !examples);
    el.examplesMenu
      .querySelectorAll(":scope > .dropdown-item, :scope > .dropdown-divider")
      .forEach((node) => node.classList.toggle("hidden", Boolean(examples)));

    (examples || []).forEach((ex) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "dropdown-item";
      btn.setAttribute("role", "menuitem");

      const exprSpan = document.createElement("span");
      exprSpan.className = "dropdown-expr";
      exprSpan.textContent = ex.expr;
      const descSpan = document.createElement("span");
      descSpan.className = "dropdown-desc";
      descSpan.textContent = ex.desc;
      btn.appendChild(exprSpan);
      btn.appendChild(descSpan);

      btn.addEventListener("click", () => applyPreset(ex));
      el.examplesList.appendChild(btn);
    });
  }

  function applyPreset(example) {
    el.exprInput.value = example.expr;
    if (state.mode !== "indefinite") {
      el.lowerInput.value = example.lower || "";
      el.upperInput.value = example.upper || "";
    }
    if (state.mode === "derivative") {
      el.orderInput.value = example.order || "1";
    }
    if (state.mode === "limit") {
      el.directionInput.value = example.direction || "both";
    }

    toggleDropdown(false);
    requestPreview();
    el.exprInput.focus();
  }

  function toggleSidebar(open) {
    el.sidebar.classList.toggle("is-open", open);
    el.sidebarBackdrop.classList.toggle("is-open", open);
    el.mobileMenuBtn.setAttribute("aria-expanded", String(open));
  }

  function openModal(modalId) {
    const modal = document.getElementById(modalId);
    if (!modal) return;
    modal.classList.remove("hidden");
  }

  function closeAllModals() {
    document.querySelectorAll(".modal-overlay").forEach((m) => m.classList.add("hidden"));
  }

  /* ========================================================================
     Inisialisasi Event Listeners
     ======================================================================== */

  function initEvents() {
    // Sidebar mode switching
    el.navIndefinite.addEventListener("click", () => {
      setMode("indefinite", true);
      toggleSidebar(false);
    });

    el.navDefinite.addEventListener("click", () => {
      setMode("definite", true);
      toggleSidebar(false);
    });

    el.navLimit.addEventListener("click", () => {
      setMode("limit", true);
      toggleSidebar(false);
    });

    el.navDerivative.addEventListener("click", () => {
      setMode("derivative", true);
      toggleSidebar(false);
    });

    // Sinkronisasi hash URL saat tombol Back/Forward dipakai
    window.addEventListener("hashchange", syncModeFromHash);

    // Drawer mobile
    el.mobileMenuBtn.addEventListener("click", () => {
      const willOpen = !el.sidebar.classList.contains("is-open");
      toggleSidebar(willOpen);
    });
    el.sidebarCloseBtn.addEventListener("click", () => toggleSidebar(false));
    el.sidebarBackdrop.addEventListener("click", () => toggleSidebar(false));

    // Tombol Top bar "Mulai Hitung" & Home/Integral
    el.btnStartCalc.addEventListener("click", () => {
      el.exprInput.scrollIntoView({ behavior: "smooth", block: "center" });
      el.exprInput.focus();
    });

    document.querySelectorAll('[data-nav="home"], [data-nav="integral"]').forEach((link) => {
      link.addEventListener("click", (e) => {
        e.preventDefault();
        window.scrollTo({ top: 0, behavior: "smooth" });
        el.exprInput.focus();
      });
    });

    // Input ekspresi & batas -> pratinjau KaTeX real-time (debounce 300ms)
    el.exprInput.addEventListener("input", () => {
      el.btnClearExpr.classList.toggle("hidden", el.exprInput.value.trim().length === 0);
      debouncedPreview();
    });
    el.lowerInput.addEventListener("input", debouncedPreview);
    el.upperInput.addEventListener("input", debouncedPreview);
    el.orderInput.addEventListener("change", requestPreview);
    el.directionInput.addEventListener("change", requestPreview);
    el.lowerInput.addEventListener("focus", () => {
      state.lastFocusedBound = "lower";
    });
    el.upperInput.addEventListener("focus", () => {
      state.lastFocusedBound = "upper";
    });

    // Bersihkan input
    el.btnClearExpr.addEventListener("click", () => {
      el.exprInput.value = "";
      el.btnClearExpr.classList.add("hidden");
      resetPreview();
      el.exprInput.focus();
    });

    // Chip sisip cepat ekspresi
    document.querySelectorAll("[data-insert]").forEach((btn) => {
      btn.addEventListener("click", () => {
        insertAtCursor(el.exprInput, btn.dataset.insert || "");
      });
    });

    // Chip sisip cepat batas (-oo / +oo)
    document.querySelectorAll("[data-insert-bound]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const val = btn.dataset.insertBound || "";
        const target =
          state.lastFocusedBound === "upper" ? el.upperInput : el.lowerInput;
        target.value = val;
        target.focus();
        debouncedPreview();
      });
    });

    // Submit form
    el.form.addEventListener("submit", submitIntegral);

    // Dropdown Contoh
    el.btnExamples.addEventListener("click", (e) => {
      e.stopPropagation();
      toggleDropdown();
    });

    el.examplesMenu.querySelectorAll(":scope > .dropdown-item").forEach((item) => {
      item.addEventListener("click", () => applyPreset(item.dataset));
    });

    document.addEventListener("click", (e) => {
      if (!el.examplesMenu.classList.contains("hidden")) {
        const inside = e.target.closest("#examples-dropdown");
        if (!inside) toggleDropdown(false);
      }
    });

    // Salin hasil
    el.btnCopyResult.addEventListener("click", copyResult);

    // Accordion Langkah Penyelesaian
    el.stepsToggle.addEventListener("click", () => {
      const expanded = el.stepsToggle.getAttribute("aria-expanded") === "true";
      el.stepsToggle.setAttribute("aria-expanded", String(!expanded));
      el.stepsBody.classList.toggle("is-collapsed", expanded);
    });

    // Kontrol rentang x grafik
    el.btnApplyRange.addEventListener("click", () => updatePlotRange(false));
    el.btnResetRange.addEventListener("click", () => updatePlotRange(true));
    [el.plotXmin, el.plotXmax].forEach((inp) => {
      inp.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          updatePlotRange(false);
        }
      });
    });

    // Modal Panduan / Bantuan / Tentang
    document.querySelectorAll("[data-modal-open]").forEach((trigger) => {
      trigger.addEventListener("click", () => openModal(trigger.dataset.modalOpen));
    });
    document.querySelectorAll("[data-modal-close]").forEach((btn) => {
      btn.addEventListener("click", closeAllModals);
    });
    document.querySelectorAll(".modal-overlay").forEach((overlay) => {
      overlay.addEventListener("click", (e) => {
        if (e.target === overlay) closeAllModals();
      });
    });

    // Tutup modal/dropdown/drawer dengan tombol Esc
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        closeAllModals();
        toggleDropdown(false);
        toggleSidebar(false);
      }
    });
  }

  // Mulai aplikasi saat DOM siap
  document.addEventListener("DOMContentLoaded", () => {
    initEvents();
    syncModeFromHash();
  });
})();
