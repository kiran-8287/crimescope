/* CrimeScope Shared Shell — Editorial Top Navigation, Sub-Nav, Footer, Bookmarks & Plotly Theme
   Zero frameworks, zero build step. Keeps every real feature intact. */
(function () {
  // Auto-load Source Serif 4 + IBM Plex Sans + IBM Plex Mono
  if (!document.getElementById("cs-editorial-fonts")) {
    const pre = document.createElement("link");
    pre.rel = "preconnect";
    pre.href = "https://fonts.googleapis.com";
    document.head.appendChild(pre);
    const link = document.createElement("link");
    link.id = "cs-editorial-fonts";
    link.rel = "stylesheet";
    link.href = "https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans:wght@400;500;600;700&family=Source+Serif+4:ital,opsz,wght@0,8..60,600;0,8..60,700;1,8..60,600&display=swap";
    document.head.appendChild(link);
  }

  const isSubpage = window.location.pathname.includes("/pages/");
  const root = isSubpage ? ".." : ".";
  const pagesBase = isSubpage ? "." : "./pages";

  // Ensure favicon on all pages
  if (!document.querySelector('link[rel="icon"]')) {
    const fav = document.createElement("link");
    fav.rel = "icon";
    fav.type = "image/svg+xml";
    fav.href = `${root}/assets/favicon.svg`;
    document.head.appendChild(fav);
  }

  const BRAND_SVG = `<svg class="cs-brand-mark" viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round" aria-hidden="true"><path d="M16 3.5l2.5 3.6L21.5 9l-1 4.2L22.2 17l-4 4.5L16 28.5l-2.3-6.5L9.8 17l1.8-4.5L10.3 9l3.1-2z"/><circle cx="16" cy="15" r="2.2" fill="currentColor" stroke="none"/></svg>`;
  const DB_SVG = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" aria-hidden="true"><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v6c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 11v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/></svg>`;

  const TOP_NAV = [
    { id: "home", label: "Home", href: `${root}/index.html` },
    { id: "explore", label: "Explore", href: `${pagesBase}/explore.html` },
    { id: "datalab", label: "Data Lab", href: `${pagesBase}/process-overview.html` },
    { id: "methodology", label: "Methodology", href: `${pagesBase}/methodology.html` },
    { id: "about", label: "About", href: `${pagesBase}/about.html` },
  ];

  const EXPLORE_SUB = [
    { id: "map", label: "India Map", href: `${pagesBase}/explore.html` },
    { id: "compare-districts", label: "Compare Districts", href: `${pagesBase}/compare-districts.html` },
    { id: "trends", label: "Rankings & States", href: `${pagesBase}/compare-trends.html` },
  ];

  const DATALAB_SUB = [
    { id: "process-overview", label: "Overview", href: `${pagesBase}/process-overview.html` },
    { id: "quality", label: "Data Quality", href: `${pagesBase}/data-quality.html` },
    { id: "anomalies", label: "Outliers", href: `${pagesBase}/anomalies.html` },
    { id: "transformations", label: "log1p & PCA", href: `${pagesBase}/transformations.html` },
    { id: "tsne", label: "t-SNE", href: `${pagesBase}/tsne.html` },
    { id: "clustering", label: "Clustering", href: `${pagesBase}/clustering.html` },
    { id: "rules", label: "Association Rules", href: `${pagesBase}/association-rules.html` },
    { id: "hypothesis", label: "Hypothesis Tests", href: `${pagesBase}/hypothesis-testing.html` },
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
    return list;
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

  // Glossary Modal
  function ensureGlossaryModal() {
    if (document.getElementById("glossary-modal")) return;
    const modal = document.createElement("div");
    modal.id = "glossary-modal";
    modal.className = "modal-backdrop";
    modal.style.display = "none";
    modal.innerHTML = `
      <div class="modal-card" role="dialog" aria-modal="true" aria-labelledby="glossary-title">
        <div class="modal-header">
          <h2 id="glossary-title">How to Read NCRB Data</h2>
          <button type="button" class="btn" id="glossary-close">Close</button>
        </div>
        <div class="modal-body">
          <div class="glossary-row">
            <strong>Recorded Cases ≠ Crime Rate</strong>
            <p>All numbers are registered FIR counts published by NCRB. Larger districts naturally record more cases, and higher totals can reflect stronger reporting. Without annual district population figures, CrimeScope never computes safety scores or rates per lakh.</p>
          </div>
          <div class="glossary-row">
            <strong>IPC (2021–2023) vs BNS (2024)</strong>
            <p>India replaced the Indian Penal Code (IPC) with the Bharatiya Nyaya Sanhita (BNS) in 2024. Because statutory offence definitions changed, 2023 IPC and 2024 BNS are kept strictly separate.</p>
          </div>
          <div class="glossary-row" style="border-bottom:none;padding-bottom:0;margin-bottom:0;">
            <strong>Special &amp; Local Laws (SLL)</strong>
            <p>Offences under specific acts outside IPC/BNS (Arms, NDPS, Excise, Dowry Prohibition, IT Act). Tracked consistently across 2021–2024.</p>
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

  // Unified Header + Optional Sub-Nav + Footer
  function mountShell(section, activeSubId) {
    if (document.getElementById("cs-global-header")) return;

    const header = document.createElement("header");
    header.id = "cs-global-header";
    header.className = "cs-header";
    header.innerHTML = `
      <div class="cs-header-inner">
        <a href="${root}/index.html" class="cs-brand" aria-label="CrimeScope Home">
          ${BRAND_SVG}
          <span class="cs-brand-wordmark">Crime<span>Scope</span></span>
        </a>
        <nav class="cs-nav" aria-label="Primary navigation">
          ${TOP_NAV.map(n => `<a class="cs-nav-link ${n.id === section ? "active" : ""}" href="${n.href}">${n.label}</a>`).join("")}
        </nav>
        <button type="button" class="cs-period-pill" id="cs-period-btn" title="View data scope & guide">
          ${DB_SVG}
          <span>NCRB Data · 2021–2024</span>
        </button>
        <button type="button" class="cs-mobile-btn" id="cs-mobile-toggle" aria-expanded="false" aria-label="Toggle navigation menu">Menu</button>
      </div>
      <div class="cs-mobile-drawer" id="cs-mobile-drawer">
        ${TOP_NAV.map(n => `<a class="${n.id === section ? "active" : ""}" href="${n.href}">${n.label}</a>`).join("")}
      </div>
    `;
    document.body.insertBefore(header, document.body.firstChild);

    header.querySelector("#cs-period-btn").addEventListener("click", openGlossary);
    const mobBtn = header.querySelector("#cs-mobile-toggle");
    const mobDrawer = header.querySelector("#cs-mobile-drawer");
    mobBtn.addEventListener("click", () => {
      const open = mobDrawer.classList.toggle("open");
      mobBtn.setAttribute("aria-expanded", String(open));
    });

    // Optional compact sub-navigation strip for Explore & Data Lab
    const subItems = section === "explore" ? EXPLORE_SUB : (section === "datalab" ? DATALAB_SUB : null);
    if (subItems) {
      const subWrap = document.createElement("div");
      subWrap.className = "cs-subnav-wrap";
      subWrap.innerHTML = `
        <nav class="cs-subnav" aria-label="Section navigation">
          ${subItems.map(it => `<a class="cs-subnav-link ${it.id === activeSubId ? "active" : ""}" href="${it.href}">${it.label}</a>`).join("")}
        </nav>
      `;
      header.insertAdjacentElement("afterend", subWrap);
    }

    // Editorial Footer
    if (!document.getElementById("cs-global-footer")) {
      const footer = document.createElement("footer");
      footer.id = "cs-global-footer";
      footer.className = "cs-footer";
      footer.innerHTML = `
        <div class="cs-footer-grid">
          <div>
            <a href="${root}/index.html" class="cs-brand" style="margin-bottom:10px;">
              ${BRAND_SVG}
              <span class="cs-brand-wordmark">Crime<span>Scope</span></span>
            </a>
            <p style="font-size:13.2px; color:var(--text-secondary); max-width:34ch; margin:8px 0 0;">
              See the patterns. Understand the data. An independent geospatial exploration and statistical analysis project using official NCRB district records (2021–2024).
            </p>
          </div>
          <div>
            <h4>Explore</h4>
            <ul>
              <li><a href="${pagesBase}/explore.html">India District Map</a></li>
              <li><a href="${pagesBase}/compare-districts.html">Compare Districts</a></li>
              <li><a href="${pagesBase}/compare-trends.html">Rankings &amp; States</a></li>
            </ul>
          </div>
          <div>
            <h4>Data Lab</h4>
            <ul>
              <li><a href="${pagesBase}/data-quality.html">Data Quality</a></li>
              <li><a href="${pagesBase}/anomalies.html">Outlier Detection</a></li>
              <li><a href="${pagesBase}/transformations.html">log1p &amp; PCA</a></li>
              <li><a href="${pagesBase}/tsne.html">t-SNE Explorer</a></li>
              <li><a href="${pagesBase}/clustering.html">Clustering</a></li>
              <li><a href="${pagesBase}/association-rules.html">Association Rules</a></li>
              <li><a href="${pagesBase}/hypothesis-testing.html">Hypothesis Tests</a></li>
            </ul>
          </div>
          <div>
            <h4>Project</h4>
            <ul>
              <li><a href="${pagesBase}/methodology.html">Methodology</a></li>
              <li><a href="${pagesBase}/about.html">About CrimeScope</a></li>
              <li><a href="https://github.com/reclaimchennai/NCRB" target="_blank" rel="noopener">NCRB Source Index</a></li>
              <li><button type="button" id="cs-footer-guide" style="background:none;border:none;padding:0;color:var(--text-secondary);font:inherit;cursor:pointer;">Data Reading Guide</button></li>
            </ul>
          </div>
        </div>
        <div class="cs-footer-bottom">
          <span>CrimeScope · Recorded counts only (not population-adjusted crime rates or safety rankings).</span>
          <span>Data: National Crime Records Bureau (IPC 2021–23, BNS 2024, SLL 2021–24)</span>
        </div>
      `;
      document.body.appendChild(footer);
      footer.querySelector("#cs-footer-guide").addEventListener("click", openGlossary);
    }
  }

  // Backward-compatible wrapper so every existing page automatically gets the new global top nav & footer
  function mountSidebar(activeId) {
    const exploreIds = new Set(["explorer", "compare-districts", "trends"]);
    if (activeId === "methodology") return mountShell("methodology", "");
    if (activeId === "about") return mountShell("about", "");
    if (exploreIds.has(activeId)) {
      const mapped = activeId === "explorer" ? "map" : activeId;
      return mountShell("explore", mapped);
    }
    return mountShell("datalab", activeId);
  }

  // Restrained editorial Plotly palette (terracotta, slate blue, sage, ochre)
  const CLUSTER_PALETTE = [
    "#A94025", "#536F82", "#55765C", "#C66A43", "#706A61",
    "#3B5568", "#8C331C", "#6E8B74", "#D99A79", "#24211E",
  ];

  function mergeLayout(extra) {
    const base = {
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      font: { family: "IBM Plex Sans, -apple-system, Segoe UI, sans-serif", size: 12, color: "#4D4841" },
      margin: { t: 28, r: 22, b: 50, l: 58 },
      xaxis: {
        gridcolor: "#E5E0D6",
        zerolinecolor: "#C5BDB0",
        linecolor: "#C5BDB0",
        tickfont: { color: "#706A61" },
        title: { font: { color: "#24211E", size: 12.2 } },
      },
      yaxis: {
        gridcolor: "#E5E0D6",
        zerolinecolor: "#C5BDB0",
        linecolor: "#C5BDB0",
        tickfont: { color: "#706A61" },
        title: { font: { color: "#24211E", size: 12.2 } },
      },
    };
    const out = Object.assign({}, base, extra || {});
    out.xaxis = Object.assign({}, base.xaxis, (extra && extra.xaxis) || {});
    out.yaxis = Object.assign({}, base.yaxis, (extra && extra.yaxis) || {});
    out.margin = Object.assign({}, base.margin, (extra && extra.margin) || {});
    return out;
  }

  window.CrimeScopeUI = {
    mountShell, mountSidebar, openGlossary, toast,
    getTheme: () => "light",
    getBookmarks, isBookmarked, toggleBookmark,
    mergeLayout, CLUSTER_PALETTE,
  };
})();
