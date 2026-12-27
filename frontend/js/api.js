/* Shared data loader & CSV download helper for CrimeScope HTML/JS frontend */
(function () {
  const isSubpage = window.location.pathname.includes("/pages/");
  const prefix = isSubpage ? ".." : ".";

  async function loadJson(name) {
    const candidates = [
      `/api/v1/v2/${name}.json`,
      `${prefix}/analysis/output/v2/${name}.json`,
      `../analysis/output/v2/${name}.json`,
      `../../analysis/output/v2/${name}.json`,
    ];
    let lastErr = null;
    for (const url of candidates) {
      try {
        const res = await fetch(url, { cache: "no-store" });
        if (res.ok) return await res.json();
      } catch (err) {
        lastErr = err;
      }
    }
    throw new Error(`Could not load dataset "${name}". Run python scripts/crimescope_pipeline.py first. (${lastErr ? lastErr.message : "404"})`);
  }

  function downloadCsv(filename, rows, columns) {
    if (!rows || !rows.length) return;
    const cols = columns || Object.keys(rows[0]);
    const esc = (v) => {
      if (v === null || v === undefined) return "";
      const s = String(v);
      return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    const lines = [cols.map(esc).join(",")];
    for (const r of rows) {
      lines.push(cols.map((c) => esc(r[c])).join(","));
    }
    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(a.href);
  }

  function fmtNum(v, decimals = 0) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    return Number(v).toLocaleString("en-IN", {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    });
  }

  function fmtP(p) {
    if (p === null || p === undefined || Number.isNaN(Number(p))) return "—";
    const n = Number(p);
    if (n < 0.0001) return n.toExponential(2);
    return n.toFixed(4);
  }

  function escapeHtml(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  window.CrimeScopeAPI = { loadJson, downloadCsv, fmtNum, fmtP, escapeHtml };
})();
