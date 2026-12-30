# Analysis UI

Point-and-click statistics and publication-quality graphs in your browser,
computed by **R** and **Python**.

Paste a table, pick an analysis, and get a results sheet that starts with a
plain-language conclusion and a graph you can restyle by clicking. The
numbers come from the open-source statistical ecosystems (R: `emmeans`,
`afex`, `lme4`, `survival`, `car` …; Python: `scipy`, `statsmodels`,
`lifelines`, `scikit-learn` …) and the figures are drawn by `ggplot2`,
`matplotlib` or Plotly. Results and graphs update live as you change options
or data, every option explains itself, and everything can be assembled into
publication-ready figures without leaving the app.

![Start page: three steps and one-click examples](docs/img/start.png)

| Results that start with a plain-language conclusion | Graphs you restyle by clicking |
|---|---|
| ![One-way ANOVA results](docs/img/results.png) | ![Bar graph with Tukey brackets](docs/img/graph.png) |

Export to PNG, TIFF, PDF, SVG or EPS for journals, or to PowerPoint, Excel and
Word as objects you can keep editing ([details](docs/exporting.md)):

![Export dialog](docs/img/export.png)

Draw schematics and assemble figures with the built-in figure tool and its
library of 1535 original, recolourable SVG biology icons
([details](docs/user-guide.md)):

![Figure tool: a schematic drawn with icons, arrows and text](docs/img/figure-tool.png)

## What it does

* **Figures** — combine graphs, images (micrographs, blots, PDF pages) and
  text into journal-sized multi-panel figures; annotate images; add free
  text in any font, arrows and shapes; and drop in any of 1535 original,
  recolourable SVG biology icons (cells, antibodies and bispecific formats,
  signalling, lab equipment, organisms, organs, clinical …) to draw
  schematics without leaving the app.

* **Claude** — connect the app to Claude Desktop with one button and work by
  asking, signed in to your own Claude account ([how](docs/mcp.md)). The
  built-in assistant panel works with any OpenAI-compatible API key.
* **Edit on the graph** — click a title, axis, legend or data set to change it;
  style each data set, add a second Y axis, hatch fills.
* **Validated** — results are compared with certified and independent
  references ([report](docs/validation.md)).
* **Drug discovery** — plate-reader import with a plate map and quality
  checks, your own curve equations and global fitting, binding and inhibition
  models, combination synergy, pharmacokinetics, spider and swimmer plots.
* **Table types** — column, grouped, XY, contingency, survival, parts of a
  whole, multiple variables and nested tables, each wired to the analyses and
  graphs that suit it, with a short guide to choosing one. Several also accept
  mean, SD or SEM and N when the individual values are not available.
* **Data** — a fast spreadsheet (type, paste from Excel, fill, undo/redo).
  Import CSV/TSV, Excel, SPSS, Stata, SAS, R (`.rds`/`.RData`), JSON and
  Parquet, or drop a file on the window. Columns are numeric, categorical or
  ordered; types are detected automatically. Both data layouts work
  everywhere: *one column per group* **or** *values + grouping column* (tidy
  data). Transform, normalize, compute with formulas,
  and reshape wide ↔ long.
* **Analyses** — t tests and their nonparametric counterparts, one-way to
  N-way ANOVA, repeated-measures and mixed ANOVA, mixed-effects models,
  multiple comparisons (Tukey, Dunnett, Šidák, Holm, Games–Howell, Dunn, FDR
  …), correlation, linear / multiple / logistic / Poisson / Cox regression,
  nonlinear curve fitting (dose–response, enzyme kinetics, exponentials,
  growth …) with interpolation, contingency tables, survival analysis, ROC
  curves, Bland–Altman, PCA and clustering, power and sample size, and more.
  Every result sheet has exact P values, effect sizes with confidence
  intervals, assumption checks, and a plain-language conclusion.
  → [full list](docs/analyses.md)
* **Graphs** — 30+ graph types (scatter/bar/box/violin/raincloud column
  graphs, grouped graphs, XY with fitted curves, survival curves, histograms,
  heat maps, volcano, forest, waterfall, ROC …). Every graph can be drawn by
  **matplotlib**, **ggplot2** or as an **interactive Plotly** chart (hover to
  read values, zoom, hide series) — switch with one click. 30 themes and 34
  palettes. A *Format graph*
  panel controls everything: themes, journal color palettes and per-group
  colors, fonts, axes (limits, log scales, ticks), error bars, point shapes
  and layouts, significance brackets, reference lines, legend, size. Double-
  click the title, an axis or the data to jump to its settings; copy a
  graph's style and paste it onto another. Export PNG / TIFF / JPEG up to
  1200 dpi, or vector PDF / SVG with editable text. Split any column, grouped
  or XY graph into panels by a variable; add text and arrows by clicking and
  dragging on the graph; combine graphs into multi-panel figures (A, B, C …).
  → [full list](docs/graphs.md)
* **Theme sets and figures** — apply a style set (Nature, Science, Cell,
  clinical journal, slide, grayscale … or your own saved look) to one graph,
  to a selection, or to every graph, and make it the default for new graphs so
  a whole project looks the same. The *All graphs* board shows every graph
  side by side for multi-select restyling. Combine graphs into multi-panel
  figures with ten arrangements (grid, 1 over 2, 1 beside 2, hero + grid …),
  panel labels and a title.
* **AI, with your own key** — connect any OpenAI-compatible server (OpenAI,
  OpenRouter, Groq, a local Ollama or LM Studio …). The assistant runs
  analyses, builds and restyles graphs and tidies tables for you; *Import with
  AI* reads messy spreadsheets (title rows, unit rows, several tables on a
  sheet), shows the tables it found, and creates them when you confirm. The
  model only decides *where* the data are — values are copied by the program,
  never retyped — and everything it creates stays fully editable.
* **MCP server** — `analysis-ui-mcp` lets Claude (Desktop or Code) start the
  app, load data, run analyses, make graphs and figures, and look at the
  results. → [docs/mcp.md](docs/mcp.md)
* **Fast to drive** — Ctrl/⌘+K command palette, paste anywhere to create a
  table, select columns in the grid and click *Analyze selected*,
  Ctrl/Shift-click to multi-select items.
* **Projects** — everything (tables, analyses, graphs) is kept in one project
  file (`.aui.json`); the session is also auto-saved in the browser.
  Result sheets can be saved as HTML or printed; tables copy straight into
  Excel or Word.

## Documentation

- [User guide](docs/user-guide.md) — how the app works, data layouts, reading results responsibly
- [Which analysis should I use?](docs/choosing-an-analysis.md) — a decision guide
- [Analyses](docs/analyses.md) — when to use each, assumptions, interpretation, options, methods
- [Icon library](docs/icons.md) — format, colour slots and how to add icons
- [Gap analysis](docs/gap-analysis.md) — how the feature set compares with what biology papers need
- [Exporting](docs/exporting.md) — which format to use for journals, slides, spreadsheets, documents and other statistics programs
- [Desktop application](docs/desktop.md) — downloads, first start, where data lives, R, building the installers
- [Graph types](docs/graphs.md) · [Glossary](docs/glossary.md) · [MCP server](docs/mcp.md) · [Developer guide](docs/developing.md)

The same help is built into the app (**F1**): an ⓘ on every option, a *Guide*
tab on every analysis, tooltips on result-table headers, an interactive
"Which analysis?" guide and a searchable glossary.

## Install

### Desktop application (recommended)

Download one file from the [latest release](https://github.com/mjcipriano/analysis-ui/releases/latest),
start it, and the app opens in its own window — no Docker, no Python:

| Your computer | Download |
|---|---|
| Windows 10 / 11 | `AnalysisUI-<version>-Windows-Full-Setup.exe` — everything included, also R and its packages |
| Windows, smaller | `AnalysisUI-<version>-Windows-Lite-Setup.exe` (or the portable `.zip`) — without R |
| macOS (Apple Silicon) | `AnalysisUI-<version>-macOS-arm64.dmg` |
| Linux | `AnalysisUI-<version>-Linux-x86_64.AppImage` |

The Lite, macOS and Linux builds use R when it is installed on the computer and otherwise run without the
analyses and graphs that need R (they say so). The builds are not code-signed: on Windows choose *More info →
Run anyway*, on macOS right-click the app and choose *Open* the first time.
→ [docs/desktop.md](docs/desktop.md): first start, where data lives, adding R, building the installers.

### With pip (from source)

Requirements: Python ≥ 3.10, Node ≥ 18 (to build the web app once), and —
recommended — R ≥ 4.1.

```bash
./run.sh                         # first run sets everything up, then opens the browser
```

or step by step:

```bash
python3 -m venv backend/.venv
backend/.venv/bin/pip install -e "backend[dev]"
(cd frontend && npm install && npm run build)     # builds into backend/analysis_ui/static
backend/.venv/bin/analysis-ui                     # http://localhost:8765
```

Optional extras: `backend[office]` (PowerPoint / Word / vector-PDF exports), `backend[export]` (static
images of interactive graphs; uses an installed Chrome-family browser), `backend[embed]` (UMAP),
`backend[desktop]` (`analysis-ui-desktop`: the app in a window of its own).

#### Installing R

Without R the Python analyses and matplotlib graphs still work; analyses that
need R are greyed out. To enable everything:

* Ubuntu / Debian: see the `apt-get install` line in the [Dockerfile](Dockerfile)
* any platform: install R, then `Rscript scripts/install_r_packages.R`

If `Rscript` is not on your `PATH`, set `AUI_RSCRIPT=/path/to/Rscript`.

### Docker (for servers)

To run Analysis UI on a server or a shared machine, with R and everything else inside a container:

```bash
docker compose up --build        # then open http://localhost:8765
```

## How it works

```
 browser (React + TypeScript)                 Python (FastAPI)                    R
┌───────────────────────────┐   JSON    ┌──────────────────────────┐  JSON   ┌───────────────────┐
│ spreadsheet · options     │ ───────►  │ registry of analyses and │ ──────► │ persistent worker │
│ panels built from schema  │           │ graph types (schemas)    │         │ analyses/*.R      │
│ results · graph editor    │ ◄───────  │ scipy / statsmodels / …  │ ◄────── │ ggplot2 engine    │
└───────────────────────────┘ tables,   │ matplotlib engine        │ tables, └───────────────────┘
                              SVG       └──────────────────────────┘ SVG
```

* The backend is stateless: the browser sends the columns an analysis needs
  together with its options, and gets back tables, text and plots.
* An analysis is a Python function (or an R script) plus a declarative list
  of options. The options panel, defaults, validation and results rendering
  are generic — **adding an analysis or graph type needs no frontend code.**
* For graphs, Python computes every statistic once (error bars, significance
  brackets, fitted curves, Kaplan–Meier steps …) and hands tidy data to the
  chosen drawing engine, so matplotlib and ggplot2 show identical numbers.

See the [developer guide](docs/developing.md) for how to add analyses and
graph types.

## Development

```bash
backend/.venv/bin/analysis-ui --no-browser --reload   # API on :8765
(cd frontend && npm run dev)                          # app on :5173 with hot reload (proxies /api)

(cd backend && .venv/bin/python -m pytest -q)         # test-suite (R tests are skipped without R)
backend/.venv/bin/python scripts/render_gallery.py    # render every graph type with both engines
backend/.venv/bin/python scripts/make_docs.py         # regenerate docs/analyses.md, docs/graphs.md
```

Settings (environment variables): `AUI_OPENAI_BASE_URL`, `AUI_OPENAI_API_KEY`,
`AUI_OPENAI_MODEL` (server-side AI defaults, used when no key is entered in the
app), `AUI_RSCRIPT` (path to Rscript), `AUI_BROWSER_PATH` (browser for static
exports of interactive graphs),
`AUI_R_WORKERS` (R processes, default 2), `AUI_R_TIMEOUT` (seconds, default
120).

## Notes and limitations

* Analysis UI is a local, single-user application: it has no accounts or
  access control, so do not expose the server to an untrusted network.
* AI features send the cells shown in the import preview, your table
  structure and analysis results to the AI server you configure; nothing is
  sent anywhere unless you set one up. The API key is kept in the browser's
  local storage.
* Statistical results are validated in the test-suite against reference
  implementations (R, scipy, statsmodels, lifelines), but this is young
  software — check critical results independently.
* Wherever a result depends on a choice of method (which correction, which
  interval, which approximation), the table footnote names the method that
  was used.

## License

MIT.
