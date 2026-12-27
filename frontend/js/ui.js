/* CrimeScope Editorial UI v5 — Anti-AI-Slop Design System
   Instant Explore / Behind the Scenes swap toggle, Source Serif 4 + IBM Plex Sans/Mono,
   purposeful motion, zero gimmicks. */
(function () {
  const THEME_KEY = "crimescope_theme_v2";
  const initialTheme = localStorage.getItem(THEME_KEY) || "light";
  document.documentElement.setAttribute("data-theme", initialTheme);

  // Load editorial journalism font pairing (never Inter)
  if (!document.getElementById("cs-editorial-fonts")) {
    const pre = document.createElement("link");
    pre.rel = "preconnect";
    pre.href = "https://fonts.googleapis.com";
    document.head.appendChild(pre);
    const link = document.createElement("link");
    link.id = "cs-editorial-fonts";
    link.rel = "stylesheet";
    link.href = "https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,600;8..60,700&display=swap";
    document.head.appendChild(link);
  }

  const isSubpage = window.location.pathname.includes("/pages/");
  const root = isSubpage ? ".." : ".";
  const pagesBase = isSubpage ? "." : "./pages";

  // Crisp 15px stroke SVG icons
  const ICONS = {
    map: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><polygon points="3 6 9 3 15 6 21 3 21 18 15 21 9 18 3 21"/><line x1="9" y1="3" x2="9" y2="18"/><line x1="15" y1="6" x2="15" y2="21"/></svg>`,
    compare: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="7" height="16" rx="1"/><rect x="14" y="4" width="7" height="16" rx="1"/></svg>`,
    rankings: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>`,
    overview: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/></svg>`,
    clean: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>`,
    outlier: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>`,
    wave: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M3 17l5-5 4 4 8-10"/><path d="M17 6h3v3"/></svg>`,
    scatter: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="7" cy="8" r="1.8"/><circle cx="16" cy="8" r="1.8"/><circle cx="11" cy="15" r="1.8"/><circle cx="17" cy="16" r="1.8"/></svg>`,
    cluster: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="12" r="4.5"/><circle cx="16" cy="8.5" r="3"/><circle cx="16" cy="16" r="3"/></svg>`,
    rules: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.5 1.5"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.5-1.5"/></svg>`,
    flask: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3h6"/><path d="M10 3v6l-5.5 9.5A2 2 0 0 0 6.2 21h11.6a2 2 0 0 0 1.7-2.5L14 9V3"/></svg>`,
    book: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>`,
    info: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>`,
  };

  const EXPLORE_ITEMS = [
    { id: "explorer", label: "India Map", href: `${root}/index.html`, icon: ICONS.map },
    { id: "compare-districts", label: "Compare Districts", href: `${pagesBase}/compare-districts.html`, icon: ICONS.compare },
    { id: "trends", label: "Rankings & States", href: `${pagesBase}/compare-trends.html`, icon: ICONS.rankings },
  ];

  const PROCESS_ITEMS = [
    { id: "process-overview", label: "Overview", href: `${pagesBase}/process-overview.html`, icon: ICONS.overview },
    { id: "quality", label: "Missing Values", href: `${pagesBase}/data-quality.html`, icon: ICONS.clean },
    { id: "anomalies", label: "Outliers", href: `${pagesBase}/anomalies.html`, icon: ICONS.outlier },
    { id: "transformations", label: "log1p & PCA", href: `${pagesBase}/transformations.html`, icon: ICONS.wave },
    { id: "tsne", label: "t-SNE Embedding", href: `${pagesBase}/tsne.html`, icon: ICONS.scatter },
    { id: "clustering", label: "Clustering", href: `${pagesBase}/clustering.html`, icon: ICONS.cluster },
    { id: "rules", label: "Association Rules", href: `${pagesBase}/association-rules.html`, icon: ICONS.rules },
    { id: "hypothesis", label: "Hypothesis Tests", href: `${pagesBase}/hypothesis-testing.html`, icon: ICONS.flask },
    { id: "methodology", label: "Methodology", href: `${pagesBase}/methodology.html`, icon: ICONS.book },
  ];

  // Bookmarks
  const BOOKMARKS_KEY = "crimescope_saved_districts_v1";
  function getBookmarks() {
    try { return JSON.parse(localStorage.getItem(BOOKMARKS_KEY) || "[]"); }
    catch { return []; }
  }
  function isBookmarked(geoKey) {
    return getBookmarks().some(b => b.geo_key === geoKey);
  }
  function toggleBookmark(item) {
    let list = getBookmarks();
    const exists = list.some(b => b.geo_key === item.geo_key);
    if (exists) {
      list = list.filter(b => b.geo_key !== item.geo_key);
      toast(`Removed ${item.district}`);
    } else {
      list = [{ geo_key: item.geo_key, district: item.district, state: item.state, state_slug: item.state_slug }, ...list].slice(0, 6);
      toast(`Saved ${item.district}`);
    }
    try { localStorage.setItem(BOOKMARKS_KEY, JSON.stringify(list)); } catch {}
    renderSavedSlot();
    return list;
  }

  function renderSavedSlot() {
    const slot = document.getElementById("cs-sidebar-saved");
    if (!slot) return;
    const saved = getBookmarks();
    if (!saved.length) { slot.innerHTML = ""; return; }
    slot.innerHTML = `
      <div class="nav-group-label" style="margin-top:12px;">Saved</div>
      ${saved.map(b => `
        <a class="sidebar-saved-item" href="${root}/index.html#state=${b.state_slug}&district=${encodeURIComponent(b.geo_key)}">
          <span class="saved-dot"></span>
          <span class="saved-name">${b.district}</span>
        </a>
      `).join("")}
    `;
  }

  // Toast notifications
  function toast(message, duration = 2400) {
    let stack = document.getElementById("cs-toast-stack");
    if (!stack) {
      stack = document.createElement("div");
      stack.id = "cs-toast-stack";
      stack.className = "cs-toast-stack";
      document.body.appendChild(stack);
    }
    const t = document.createElement("div");
    t.className = "cs-toast";
    t.textContent = message;
    stack.appendChild(t);
    setTimeout(() => {
      t.style.opacity = "0";
      t.style.transition = "opacity 0.2s ease";
      setTimeout(() => t.remove(), 220);
    }, duration);
  }

  // Theme
  function getTheme() {
    return document.documentElement.getAttribute("data-theme") || "light";
  }
  function getPlotColors() {
    const dark = getTheme() === "dark";
    return {
      grid: dark ? "#2c2b27" : "#e6e3dc",
      line: dark ? "#3f3e38" : "#cbc6ba",
      text: dark ? "#d6d3cb" : "#2e2e2a",
      title: dark ? "#eceae4" : "#171715",
      tick: dark ? "#9e9a90" : "#5a5852",
    };
  }
  function rethemeAllPlots() {
    if (!window.Plotly) return;
    const c = getPlotColors();
    document.querySelectorAll(".js-plotly-plot").forEach(el => {
      try {
        window.Plotly.relayout(el, {
          paper_bgcolor: "rgba(0,0,0,0)",
          plot_bgcolor: "rgba(0,0,0,0)",
          "font.color": c.text,
          "xaxis.gridcolor": c.grid,
          "xaxis.linecolor": c.line,
          "xaxis.tickfont.color": c.tick,
          "xaxis.title.font.color": c.title,
          "yaxis.gridcolor": c.grid,
          "yaxis.linecolor": c.line,
          "yaxis.tickfont.color": c.tick,
          "yaxis.title.font.color": c.title,
        });
      } catch {}
    });
  }
  function setTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    try { localStorage.setItem(THEME_KEY, theme); } catch {}
    document.querySelectorAll(".theme-seg-btn").forEach(btn => {
      btn.classList.toggle("active", btn.dataset.themeChoice === theme);
    });
    rethemeAllPlots();
    window.dispatchEvent(new CustomEvent("crimescope-theme-change", { detail: { theme } }));
  }

  // Glossary modal
  function ensureGlossaryModal() {
    if (document.getElementById("glossary-modal")) return;
    const modal = document.createElement("div");
    modal.id = "glossary-modal";
    modal.className = "modal-backdrop";
    modal.style.display = "none";
    modal.innerHTML = `
      <div class="modal-card" role="dialog" aria-modal="true" aria-labelledby="glossary-title">
        <div class="modal-header">
          <h2 id="glossary-title" style="margin:0;">How to Read This Data</h2>
          <button type="button" class="btn" id="glossary-close">Close</button>
        </div>
        <div class="modal-body">
          <div class="glossary-row">
            <strong>Recorded Cases ≠ Crime Rate</strong>
            <p>All figures are registered FIR counts reported by NCRB. Larger districts record more cases; higher counts can also reflect higher reporting. Without annual district population denominators, CrimeScope does not compute rates per lakh or safety scores.</p>
          </div>
          <div class="glossary-row">
            <strong>IPC (2021–2023) vs BNS (2024)</strong>
            <p>India replaced the Indian Penal Code (IPC) with the Bharatiya Nyaya Sanhita (BNS) in 2024. Because offence definitions changed, 2023 IPC and 2024 BNS totals are never joined into a single trend line.</p>
          </div>
          <div class="glossary-row">
            <strong>Special &amp; Local Laws (SLL)</strong>
            <p>Offences under specific acts outside IPC/BNS (Arms, NDPS, Excise, Dowry Prohibition, IT Act). Tracked consistently across 2021–2024.</p>
          </div>
          <div class="glossary-row" style="border-bottom:none;padding-bottom:0;margin-bottom:0;">
            <strong>Unmapped / Newly Split Districts</strong>
            <p>Recently split districts missing from the base boundary map are listed cleanly inside each state view so every NCRB record remains accessible.</p>
          </div>
        </div>
      </div>
    `;
    document.body.appendChild(modal);
    const close = () => { modal.style.display = "none"; };
    modal.querySelector("#glossary-close").addEventListener("click", close);
    modal.addEventListener("click", (e) => { if (e.target === modal) close(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && modal.style.display !== "none") close(); });
  }
  function openGlossary() {
    ensureGlossaryModal();
    document.getElementById("glossary-modal").style.display = "flex";
  }

  // Mobile drawer
  function mountMobileBar(sidebarEl) {
    if (document.getElementById("cs-mobile-topbar")) return;
    const bar = document.createElement("div");
    bar.id = "cs-mobile-topbar";
    bar.className = "mobile-topbar";
    bar.innerHTML = `
      <span class="brand-name">CrimeScope</span>
      <button type="button" class="btn" id="cs-menu-btn" style="padding:5px 10px;">Menu</button>
    `;
    const backdrop = document.createElement("div");
    backdrop.className = "mobile-backdrop";
    document.body.insertBefore(bar, document.body.firstChild);
    document.body.appendChild(backdrop);
    const toggle = (open) => {
      sidebarEl.classList.toggle("open", open);
      backdrop.classList.toggle("open", open);
    };
    bar.querySelector("#cs-menu-btn").addEventListener("click", () => toggle(!sidebarEl.classList.contains("open")));
    backdrop.addEventListener("click", () => toggle(false));
  }

  // Sidebar with instant Explore | Behind the Scenes MODE SWAP
  function mountSidebar(activeId) {
    const el = document.getElementById("sidebar");
    if (!el) return;
    const dark = getTheme() === "dark";
    const isProcess = PROCESS_ITEMS.some(i => i.id === activeId);
    let currentMode = isProcess ? "process" : "explore";

    const renderLink = (it) => {
      const cls = it.id === activeId ? "nav-link active" : "nav-link";
      return `<a class="${cls}" href="${it.href}"><span class="nav-icon">${it.icon}</span><span class="nav-text">${it.label}</span></a>`;
    };

    const renderModeContent = (mode) => {
      if (mode === "explore") {
        return `
          <div class="mode-pane">
            <div class="nav-group-label">Public Explorer</div>
            ${EXPLORE_ITEMS.map(renderLink).join("")}
            <div id="cs-sidebar-saved"></div>
          </div>
        `;
      }
      return `
        <div class="mode-pane">
          <div class="nav-group-label">Behind the Scenes</div>
          ${PROCESS_ITEMS.map(renderLink).join("")}
        </div>
      `;
    };

    el.innerHTML = `
      <div class="brand">
        <a href="${root}/index.html" class="brand-anchor">
          <div class="brand-name">CrimeScope</div>
          <div class="brand-sub">NCRB District Atlas · 2021–24</div>
        </a>
      </div>

      <!-- Top-Level Mode Swap: Explore <-> Behind the Scenes -->
      <div class="mode-switch" role="tablist" aria-label="Dashboard mode">
        <button type="button" role="tab" aria-selected="${currentMode === "explore"}" class="mode-btn ${currentMode === "explore" ? "active" : ""}" data-mode="explore">Explore</button>
        <button type="button" role="tab" aria-selected="${currentMode === "process"}" class="mode-btn ${currentMode === "process" ? "active" : ""}" data-mode="process">Behind the Scenes</button>
      </div>

      <nav class="nav-group" id="cs-mode-nav">
        ${renderModeContent(currentMode)}
      </nav>

      <div class="sidebar-bottom">
        <div class="theme-segmented" role="group" aria-label="Theme">
          <button type="button" class="theme-seg-btn ${!dark ? "active" : ""}" data-theme-choice="light">Light</button>
          <button type="button" class="theme-seg-btn ${dark ? "active" : ""}" data-theme-choice="dark">Dark</button>
        </div>
        <button type="button" class="sidebar-guide-btn" id="btn-open-glossary">
          <span class="nav-icon">${ICONS.info}</span>
          <span>Data Guide</span>
        </button>
      </div>
    `;

    renderSavedSlot();

    // Instant swap between Explore and Behind the Scenes
    el.querySelectorAll(".mode-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        const next = btn.dataset.mode;
        if (next === currentMode) return;
        currentMode = next;
        el.querySelectorAll(".mode-btn").forEach(b => {
          const act = b.dataset.mode === next;
          b.classList.toggle("active", act);
          b.setAttribute("aria-selected", String(act));
        });
        const navSlot = el.querySelector("#cs-mode-nav");
        navSlot.innerHTML = renderModeContent(next);
        if (next === "explore") renderSavedSlot();
      });
    });

    el.querySelector("#btn-open-glossary").addEventListener("click", openGlossary);
    el.querySelectorAll(".theme-seg-btn").forEach(btn => {
      btn.addEventListener("click", () => setTheme(btn.dataset.themeChoice));
    });
    mountMobileBar(el);
  }

  const CLUSTER_PALETTE = [
    "#0f5c54", "#1d4ed8", "#9f2b1c", "#b45309", "#475569",
    "#0f766e", "#6d28d9", "#0369a1", "#78716c", "#be123c",
  ];

  function mergeLayout(extra) {
    const c = getPlotColors();
    const base = {
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      font: { family: "IBM Plex Sans, -apple-system, Segoe UI, sans-serif", size: 12, color: c.text },
      margin: { t: 26, r: 22, b: 50, l: 58 },
      xaxis: {
        gridcolor: c.grid,
        zerolinecolor: c.line,
        linecolor: c.line,
        tickfont: { color: c.tick },
        title: { font: { color: c.title, size: 12.2 } },
      },
      yaxis: {
        gridcolor: c.grid,
        zerolinecolor: c.line,
        linecolor: c.line,
        tickfont: { color: c.tick },
        title: { font: { color: c.title, size: 12.2 } },
      },
    };
    const out = Object.assign({}, base, extra || {});
    out.xaxis = Object.assign({}, base.xaxis, (extra && extra.xaxis) || {});
    out.yaxis = Object.assign({}, base.yaxis, (extra && extra.yaxis) || {});
    out.margin = Object.assign({}, base.margin, (extra && extra.margin) || {});
    return out;
  }

  window.CrimeScopeUI = {
    mountSidebar, openGlossary, toast,
    getTheme, setTheme,
    getBookmarks, isBookmarked, toggleBookmark,
    mergeLayout, CLUSTER_PALETTE,
  };
})();
