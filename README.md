# CrimeScope

**Explore recorded crime across India, district by district.** CrimeScope is a lightweight, open web dashboard for exploring district-wise crime records published by the National Crime Records Bureau (NCRB). It brings maps, district profiles, comparisons, rankings, and a reproducible data science pipeline into one project.

**Live demo:** [crimescope-india.vercel.app](https://crimescope-india.vercel.app/)

The dashboard covers **IPC (2021–2023)**, **BNS (2024)**, and **Special & Local Laws (SLL, 2021–2024)**. IPC and BNS are kept separate because India changed its criminal code in 2024.

![CrimeScope home page](screenshots/01_home_hero.png)

## Explore the dashboard

### Explore

Start with the India map, zoom into a state, then inspect district records. Maps can be recoloured by crime topic and data family. District profiles show recorded totals, state rank and median context, an IPC trend for 2021–2023, SLL totals, offence breakdowns, and similar crime mixes. Profiles can be bookmarked, exported as CSV, or printed. Shareable links open a selected district directly.

![India map and state selection](screenshots/02_explore_india.png)

![Delhi district map](screenshots/03_explore_delhi.png)

![District profile](screenshots/04_district_delhi_northwest.png)

Compare any two districts side by side, or browse sortable state and district rankings.

![District comparison](screenshots/06_compare_districts.png)

![State rankings](screenshots/07_rankings_states.png)

### Behind the Scenes

The data lab documents the analysis pipeline and its assumptions:

- **Data quality:** missing-value audit, reporting-unit filters, and duplicate handling. Missing values are not silently converted to zero.
- **Outliers:** compare IQR, raw Z-score, and log1p-MAD methods.
- **Transformations:** log1p skew reduction and full-SVD PCA with scree and loading views.
- **Embeddings:** separately reproducible t-SNE views for IPC, BNS, and SLL records.
- **Clustering:** K-Means++ for *k* = 2–10, evaluated with inertia, silhouette, Davies–Bouldin, and Calinski–Harabasz scores; Ward hierarchical clustering reports ΔSSE.
- **Association rules:** support, confidence, and lift.
- **Hypothesis tests:** HT-01 through HT-05 with Benjamini–Hochberg false-discovery-rate correction.

![Data lab overview](screenshots/08_data_lab_overview.png)

![Outlier detection methods](screenshots/10_outlier_detection.png)

![PCA and transformations](screenshots/11_log1p_pca.png)

![Clustering analysis](screenshots/13_clustering.png)

## Data and sources

The **source of record** is NCRB's annual *Crime in India* publication. For repeatable ingestion, the downloader reads the searchable table index and extracted table files maintained in the NCRB data repository below. Geographic boundaries come from the linked India shapefile repository. The downloaded source tables and boundary files used by the project are included in `data/`.

| Dataset | Years | Use in CrimeScope | Source |
| --- | --- | --- | --- |
| NCRB IPC district tables | 2021–2023 | IPC maps, profiles, comparisons, and analysis | [2021](https://www.ncrb.mha.gov.in/crime-in-india-year-wise.html?year=2021) · [2022](https://www.ncrb.mha.gov.in/crime-in-india-year-wise.html?year=2022) · [2023](https://www.ncrb.mha.gov.in/crime-in-india-year-wise.html?year=2023) · [searchable table index and extracted files](https://github.com/reclaimchennai/NCRB/blob/main/data/tables_index.csv) |
| NCRB BNS district tables | 2024 | BNS 2024 exploration and analysis | [NCRB 2024 publication](https://www.ncrb.mha.gov.in/crime-in-india-year-wise.html?year=2024) · [searchable table index and extracted files](https://github.com/reclaimchennai/NCRB/blob/main/data/tables_index.csv) |
| NCRB SLL district tables | 2021–2024 | SLL totals, comparisons, and analysis | [NCRB previous publications](https://www.ncrb.mha.gov.in/crime-in-india-all-previous-publications.html) · [searchable table index and extracted files](https://github.com/reclaimchennai/NCRB/blob/main/data/tables_index.csv) |
| India state and district boundaries | Map boundaries | India, state, and district maps | [datta07/INDIAN-SHAPEFILES](https://github.com/datta07/INDIAN-SHAPEFILES) |

The downloader's table selectors and source paths are recorded in [`scripts/download_all_ncrb.py`](scripts/download_all_ncrb.py). The dashboard displays **recorded counts**. It does not estimate unreported crime, make population-adjusted rates, or produce a safety score. Differences in reporting and district boundaries can affect comparisons; see the in-app [Methodology](frontend/pages/methodology.html) and [About & Sources](frontend/pages/about.html) pages for details.

## Run the dashboard

The frontend is plain HTML, CSS, and JavaScript. There is no Node install or build step. Use Python's local HTTP server so the browser can load the bundled JSON and GeoJSON files:

```powershell
git clone https://github.com/kiran-8287/crimescope.git
cd crimescope
python -m http.server 8000
```

Open [http://localhost:8000/frontend/index.html](http://localhost:8000/frontend/index.html). Stop the server with `Ctrl+C`.

Python 3 is needed for the local server. The dashboard's map and chart libraries and web fonts load from external CDNs, so those parts need an internet connection. The generated project data is already in the repository; you do not need to run the analysis pipeline to use the dashboard.

## Deploy to GitHub Pages

The repository includes a GitHub Actions workflow that publishes the static frontend and its precomputed data whenever a commit is pushed to `master`. It also supports a manual run from the Actions tab. The raw source tables, Python environment, and analysis scripts are not included in the published site artifact.

To enable the first deployment, open the repository's **Settings → Pages** and set **Build and deployment → Source** to **GitHub Actions**. Push the workflow to `master`; GitHub Actions will publish the site at [https://kiran-8287.github.io/crimescope/](https://kiran-8287.github.io/crimescope/). Future pushes to `master` deploy automatically. The root page redirects to the dashboard at `frontend/index.html`.

## Deploy to Vercel

The repository includes `vercel.json` and `scripts/prepare_vercel.sh`. Vercel runs the script to publish the static frontend at the domain root and the precomputed files under `analysis/output/`; it does not run the Python analysis pipeline. No environment variables or database are required.

1. Push this repository to GitHub.
2. In Vercel, choose **Add New → Project**, import the GitHub repository, and authorize access if prompted.
3. Keep the project root at the repository root. Vercel reads `vercel.json`; no framework preset or extra build settings are needed.
4. Select **Deploy**. When the first deployment finishes, open the generated `*.vercel.app` URL to load the dashboard directly at the root.

Vercel deploys new commits from the connected production branch automatically. You can change that branch in **Project Settings → Git**. To use a custom domain, open **Project Settings → Domains**, add the domain, and apply the DNS records Vercel shows.

## Rebuild the data

To download the source tables and regenerate analysis and map data, create a Python environment and install the dependencies:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Then run the three pipeline steps in order:

```powershell
python scripts/download_all_ncrb.py
python scripts/crimescope_pipeline.py
python scripts/build_explorer_data.py
```

The download step refreshes `data/ncrb_2021_2024/`. The analysis step writes the data-lab outputs in `analysis/output/v2/`; the explorer step writes its index, state records, and map GeoJSON in `analysis/output/explorer/`. Rebuilding downloads current source files and can replace the bundled data with newer source revisions.

## Project layout

```text
frontend/                 Static dashboard pages, shared styles, scripts, and assets
data/ncrb_2021_2024/      NCRB district source tables used by the pipeline
data/geo/                 State and district boundary inputs
analysis/output/v2/       Precomputed analysis data consumed by the data lab
analysis/output/explorer/ Precomputed map and district data consumed by Explore
scripts/                  NCRB downloader and reproducible analysis/build scripts
screenshots/              README screenshots of the current dashboard
```

## Screenshot gallery

<details>
<summary>View the full dashboard gallery</summary>

![Pune district profile](screenshots/05_district_pune.png)

![Missing values audit](screenshots/09_missing_values.png)

![t-SNE explorer](screenshots/12_tsne_explorer.png)

![Association rules](screenshots/14_association_rules.png)

![Hypothesis tests](screenshots/15_hypothesis_tests.png)

![Methodology](screenshots/16_methodology.png)

![About and data sources](screenshots/17_about_sources.png)

</details>
