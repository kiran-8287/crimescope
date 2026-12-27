# CrimeScope — India District Crime Explorer (2021–2024)

Interactive **HTML, CSS, JavaScript + Leaflet.js + Plotly.js** dashboard for NCRB district-wise recorded crime data across **IPC (2021–2023)**, **BNS (2024)**, and **SLL (2021–2024)**.

## Quick Start

```powershell
python -m http.server 8000
```

Open: **http://localhost:8000/frontend/index.html**

## Main Features (`Explore`)

- **Interactive India → State → District Map (`index.html`)**
  - Click any state to isolate it and inspect all district polygons inside (35/35 states matched; 518/594 district polygons matched; all newly split NCRB districts accessible via clickable state pills).
  - Switch between **BNS 2024**, **IPC 2021–2023**, and **SLL 2021–2024**.
  - Recolour the entire map by crime topic (*Total, Women & Child, Theft, Vehicle Theft, Murder, Robbery, Kidnapping, Assault/Hurt, Cheating/Fraud*).
  - Plain-English **Crime Snapshot**, neutral 2021–23 trend badge, **Top 5 Similar Crime-Mix Districts**, **Bookmarks** (`localStorage`), **Shareable URLs**, **District CSV download**, and **Print-friendly Report**.
- **Compare Any Two Districts (`pages/compare-districts.html`)** — Side-by-side totals, topic bars, overlaid 2021–2023 trends, and comparison table.
- **Rankings & Leaderboards (`pages/compare-trends.html`)** — Sort by highest/lowest total or biggest 2021–2023 rise/drop; click any row to jump directly to that district on the map.

## Behind the Scenes

Every analytical pipeline page lives under the **Behind the Scenes** tab in the sidebar: Overview, Missing Values, Outliers, `log1p` & PCA, t-SNE Embedding, Clustering, Association Rules, Hypothesis Tests (HT-01 to HT-05), and Methodology.

## Rebuild From Scratch

```powershell
.venv\Scripts\python.exe scripts/download_all_ncrb.py
.venv\Scripts\python.exe scripts/crimescope_pipeline.py
.venv\Scripts\python.exe scripts/build_explorer_data.py
```
