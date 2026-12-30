# Changelog

## 0.14.0

**Fixed: the Windows app could freeze** when it was started a second time while
already open.

**Drug discovery**
- Plates: read plate-reader exports (24 to 1536 wells), mark blanks, controls,
  standards, samples and dilution series on a plate map, check Z′ and CVs, and
  make dose–response or standard-curve tables in one click. Layouts can be
  reused.
- Drug combinations: HSA, Bliss, Loewe and ZIP synergy and the Chou–Talalay
  combination index, with synergy heat map and surface.
- Pharmacokinetics (non-compartmental, single dose).
- Spider and swimmer plots.

**Curve fitting**
- Type your own equation.
- Fit several data sets together, sharing chosen parameters, and test whether a
  parameter differs between them.
- Binding kinetics, competitive binding (Ki), enzyme inhibition and
  tight-binding (Morrison) models.

## 0.13.0

_Not published on its own: its changes are part of 0.14.0._

**Figures**
- Microscopy and blot images: black and white levels with a histogram,
  brightness, contrast, gamma, invert, grayscale and pseudo-colour, and merging
  single-channel images into a colour composite. The original is kept, 16-bit
  TIFFs stay 16-bit, and a note of what was applied goes into the methods text.
- Arrows and lines stay attached to icons, shapes, text and panels when you
  move them.
- Freehand pen, polygons and smooth curves, with point editing.
- Schematic templates: timeline, animal study, cell assay, signalling pathway,
  bispecific mechanism.
- My icons: import your own SVG, recolour it and reuse it.

**Icons**
- 698 more, 1535 in total: tissues, animal studies and dosing, instruments,
  assays, genetics, protein structures, plots and more.

**Fixed: faults on particular systems**, found by running the tests on
Windows, macOS and Linux.
- Mac without XQuartz (most Macs): the ggplot2 engine drew nothing, and
  analyses that use R and show a plot stopped with "cannot open the
  connection" or "invalid font type".
- Windows, ggplot2 engine: Inter, IBM Plex, Montserrat, DejaVu and the
  Liberation fonts were silently replaced by Arial (SVG, PDF, EPS). On Linux
  the same happened to fonts that are not installed system-wide.
- Windows and most Macs: text in figure layouts was measured without kerning,
  so super- and subscripts stood apart and wrapped lines could break
  differently in the picture than in the PDF.
- K-means could give slightly different clusters for the same data in another
  unit.

## 0.12.0

**Fixed: results that could be wrong — please re-run affected analyses**
Found by the new validation suite; all concern very small numbers.
- Curve fits with very small X values (for example concentrations in mol/L)
  could give a wrong EC50 or Kd and wrong standard errors and intervals
  (dose–response, Hill, Gompertz, standard-curve interpolation, curves on XY
  graphs).
- Nested tests, mixed models and some ANOVAs on very small measured values
  (below about 0.00001) could give wrong P values without a warning, or refuse
  the data.
- Columns of very small values could be rejected as "all identical".
- Two-phase decay could collapse into a single rate; mixed ANOVA with technical
  replicates stopped with an error.

**Fixed in the desktop app**
- Pressing Alt or F10 froze the window until you clicked in it (Windows).
- A zoomed window can be reset: Ctrl+0, Ctrl+plus and Ctrl+minus, the File
  menu, and an "Actual size" button while zoomed.
- PowerPoint export failed in the Linux (and likely macOS) app.
- Installing R packages on Windows reported failure because of an unused
  package.

**Edit on the graph**
- Click a title, axis, legend, bar, point or line, or empty space, to change it
  where it is. Undo works for these changes.
- Per data set: colour, symbol, size, line style and width, fill pattern, open
  or solid, hide, and which Y axis.
- A second (right-hand) Y axis.
- Italic (`*E. coli*`), superscript and subscript in titles and axis labels;
  minor ticks.

**Validation**
- docs/validation.md compares 57 of the 58 analyses with certified (NIST),
  published or independently computed results, and the comparisons run with the
  tests. t-SNE/UMAP has no reference value and is not covered.

**Testing**
- Every release now drives the real Windows window before it is published.

## 0.11.0

**Security fix — please update from any earlier version**
- While the app was running, a web page open in your browser could send it
  commands: read or delete tables, and through the formula transform write
  files on your computer. Requests from other websites are now refused.
- Column formulas can only do arithmetic, comparisons and maths functions.
- A server's own AI key is only sent to the server's own AI address.
- If you call the server from another web app or through a reverse proxy, you
  may need `AUI_ALLOWED_ORIGINS` or `AUI_ALLOWED_HOSTS`.

**Use your Claude account**
- "Connect to Claude" (File menu, Help, or the Assistant panel) adds Analysis
  UI to Claude Desktop with one button. Restart Claude Desktop, then ask Claude
  to create tables, run analyses, draw graphs and build figures in your open
  window. No API key is needed; data Claude reads is sent to Anthropic.
- A desktop extension file (`.mcpb`) and a Claude Code command are offered as
  alternatives.

## 0.10.0

**Data table types**
- Eight kinds of table: column, grouped, XY, contingency, survival, parts of a
  whole, multiple variables and nested, with grouped headers and replicate
  subcolumns where they apply.
- "Which table do I need?": a few plain questions lead to a recommendation
  with a worked example. Every kind has an example dataset.
- Analyses and graphs lead with what suits the table and fill in their options
  from it. The table type can be changed later; when a change would lose
  information, a converted copy is made instead.
- Column, grouped and XY tables accept mean, SD or SEM and N instead of
  individual values. The unpaired t test, one-way and two-way ANOVA, multiple
  t tests, descriptive statistics and bar, grouped and XY graphs work from
  them; paired and rank-based tests need individual values and say so.

**Fixed**
- In a one-way ANOVA, one group with a single value no longer blanks every
  follow-up comparison.
- Undo no longer removes a newly created table as a side effect.

**Known limitations**
- No table layout for three-way ANOVA or two-factor repeated measures (use a
  multiple-variables table), or for means in nested tables.
- Projects saved earlier open unchanged and have no table type until you give
  them one.

## 0.9.1

- Fixed: making a figure from an interactive (Plotly) graph could stay at
  "Composing…" for ever. The app window now draws the static copy itself, for
  figure layouts and every export, so no separate browser is needed while the
  app is open.
- Without an open window (scripts, tests) the background browser now has a time
  limit and ends in an error instead of waiting.

## 0.9.0

**Desktop application — no Docker, no Python install**
- Windows: a Full installer with R and its packages bundled, a Lite installer
  without R, and a portable zip. macOS (Apple Silicon): a .dmg. Linux: an
  AppImage and a .tar.gz. All are attached to each release.
- The app opens in its own window on Windows and macOS (in the browser on
  Linux); exports are saved through a native "Save as" dialog; starting it
  twice opens the running copy; project files can be opened with it.
- Lite builds use an R that is installed on the machine, and otherwise run
  without the R-only analyses and say so.
- Inter, IBM Plex, Montserrat and Liberation fonts ship with the app, so
  themes look the same on every machine.
- Static export of interactive (Plotly) graphs uses a Chrome or Edge that is
  already installed; with none, the export says so at once.

**Other**
- README describes the tool on its own terms and puts the desktop downloads
  first.
- Fixed: exporting an interactive graph with no browser installed could wait
  forever.

**Known limitations**
- The apps are unsigned: Windows shows an "unknown publisher" prompt and
  macOS needs right-click → Open the first time.
- No Intel Mac build.
- UMAP is not in the Windows Lite build.

## 0.8.1

- Start page: a "Make a figure" section — draw a schematic, build a
  multi-panel figure, export.
- `create_schematic` for the assistant and the MCP server (39 tools): an empty
  canvas to draw on with `add_figure_elements`.
- README shows the figure tool.
- A GitHub release is created automatically on every push to main.

## 0.8.0

- Figure tool: text boxes with a width wrap automatically and have resize
  handles; "New schematic" makes a free canvas with no panels; icons placed
  by click no longer stack; multi-selections can be resized, rotated and
  flipped; Alt-drag duplicates; right-click menus; picker favourites,
  keyboard navigation and thumbnail size.
- Check figure covers free elements: text sizes, more than two font
  families, elements outside the page, low-resolution free images.
- Changed: snapping is switched off with Ctrl/Cmd while dragging (Alt now
  duplicates).
- Claude (through the MCP server, now 38 tools) and the built-in assistant can
  draw on figures: `search_icons`, `get_figure`, `add_figure_elements` and
  `update_figure_elements` add free text, icons, arrows and shapes, and
  `create_layout` accepts `blank_panels` for an empty canvas.

## 0.7.0

A built-in figure-making tool.

**Free elements on figures**
- Text, shapes, icons and small images can be placed anywhere on a figure,
  across panels or on a blank panel used as a schematic canvas.
- Text: any installed font, bold, italic, underline, colour, rotation,
  superscript and subscript, and a Greek and symbol palette.
- Shapes: arrows (triangle, open, T-bar, circle, double-headed), curved
  arrows, lines, boxes, rounded boxes, ellipses, brackets and braces.
- Editing: multi-select, snapping with guides, resize and rotate handles,
  nudge, duplicate, copy between figures, layer order, lock, group, align
  and distribute, undo and redo.
- Exports keep icons and shapes vector in SVG and PDF and text as real text;
  in PowerPoint each element is a separate, editable object.

**Icon library (837 original SVG icons, MIT licensed)**
- 14 categories: cells (133), organelles (31), molecules (51), antibodies and
  engineered formats (105, including the bispecific formats), therapeutic
  modalities (55), signalling and immunology (91), microbes and viruses (26),
  lab equipment (76), model organisms and people (39), plants, fungi and
  environment (56), organs and tissues (39), clinical and translational (56),
  techniques and data (38), symbols and shapes (41).
- Searchable picker with category tabs and recents; click or drag to place.
- Colour editing per icon through named colour slots; apply colours to all
  icons of a figure; replace an icon keeping its place and colours.
- The icons are generated by scripts in scripts/icon_sources/.

**Known limitations**
- Antibody-format icons are schematic; check a format's architecture against
  its primary reference before publishing.
- Free text does not wrap automatically.
- The assistant and MCP tools cannot create free elements.
- Embedded-SVG icons in PowerPoint were verified in LibreOffice only.

## 0.6.0

Closes most of the gaps left open in docs/gap-analysis.md.

**Graphs**
- Broken (split) axes: Y axis on the column, grouped and XY families, X axis
  on XY graphs. A broken graph always carries a note that distances across
  the break are not to scale.
- Inset: a zoomed region on XY graphs, with outline and connectors.
- New types (all three engines): rose plot, MA plot, Manhattan plot, flow
  diagram for sample attrition. 42 graph types in total.
- SuperPlot and dot matrix can be split into panels; SuperPlot and estimation
  plot can show excluded values; estimation plot accepts axis limits.
- Style sets no longer copy axis breaks or inset regions between graphs.

**Analyses (58 in total)**
- Equivalence and non-inferiority test (TOST).
- Circular statistics: mean direction, Rayleigh, V and Watson–Williams tests.
- Bayes-factor t test (JZS).

**Figures**
- Annotations on image panels: arrows, arrowheads, lines, text, box and
  ellipse outlines.
- Molecular-weight marker labels and lane labels for blots and gels.
- PDF pages as image panels (needs the `office` extra, which now includes
  pypdfium2).
- Replace an image keeping its settings; match settings across image panels.
- Fixed: a project containing only an image figure was lost on reload.

**Known limitations**
- A broken axis cannot be combined with log or square-root scales, facets,
  stacked bars or an inset; the graph is then drawn unbroken with a warning.
- Interactive (Plotly) graphs cannot be zoomed along a broken axis.
- Circular statistics do not handle axial data (0–180°).

## 0.5.0

Driven by a gap analysis against what biology papers report and what their
figures contain (see docs/gap-analysis.md).

**Analyses (7 new, 55 in total)**
- Estimation statistics: effect sizes with bootstrap confidence intervals.
- qPCR relative expression (ΔΔCt) with fold change, CI and tests on ΔCt.
- Adjust P values: Bonferroni, Holm, Hochberg, Benjamini–Hochberg,
  Benjamini–Yekutieli, Storey q-values.
- Overlap / enrichment test (hypergeometric).
- Trend tests: Jonckheere–Terpstra and Cochran–Armitage.
- t-SNE / UMAP embeddings (UMAP needs the optional `embed` extra).
- Meta-analysis: fixed and random effects, heterogeneity, forest plot.

**Graphs (6 new, 38 in total; all three engines)**
- SuperPlot: measurements coloured by biological replicate, with tests on
  the replicate means.
- Estimation plot (Gardner–Altman / Cumming).
- Venn diagram (2–3 sets) and UpSet plot (up to 8 sets).
- Dot matrix: dot size and colour from two numeric columns.
- Heat map: dendrograms and a row annotation strip; a "clustered heat map"
  preset.

**Figures**
- Figure layouts take image panels (PNG, JPEG, TIFF, GIF, WebP, BMP, SVG)
  with crop, caption and a calibrated scale bar, plus text and blank panels.
- Journal width presets in mm; size shown in mm and inches.
- Check figure: smallest text size, inconsistent fonts, image resolution at
  print size; colour-vision preview.
- PowerPoint export keeps each image, scale bar and caption as separate
  objects.

**Known limitations**
- The new graph types have no facets and do not show excluded values.
- PDF files cannot be used as image panels.
- Images are stored inside the project; many large images slow autosave.

## 0.4.5

- Graph brackets can reproduce the Bonferroni, Šidák, Holm–Šidák and Fisher's
  LSD follow-ups of a one-way ANOVA: a new bracket test uses the ANOVA's
  pooled SD, and Holm–Šidák is available as a correction. "Graph these
  results" now draws these brackets instead of leaving them out.

## 0.4.4

- Claude (through the MCP server) and the built-in assistant can now exclude
  values (`exclude_values`) and create the graph that matches an analysis
  (`graph_from_analysis`). The MCP server has 34 tools.

## 0.4.3

- Result summaries write a P value that is a bound as an inequality
  ("P < 0.0001" instead of "P = <0.0001").
- README shows screenshots of the start page, a results sheet, the graph
  editor and the export dialog.
- The crosses that mark excluded values on graphs are larger and darker, so
  they stand out where they overlap data points.

## 0.4.2

- Exporting a data table no longer drops excluded values: Excel keeps them
  greyed and struck through with a note, and Prism files mark them as
  excluded. CSV, SPSS, Stata, R and Parquet files leave them empty.

## 0.4.1

- A fitted curve on a graph gives up much sooner on data that have no such
  curve (about 0.7 s instead of 5 s for flat data). Fits that converge are
  unchanged, and the curve-fitting analyses keep their full iteration limit.

## 0.4.0

- Graphs can show the values you excluded as grey crosses ("Show excluded
  values" under Points) on bar, scatter, box, violin, raincloud, before–after,
  grouped and XY graphs, in all three engines. They stay out of the bars,
  error bars, tests and fits.

## 0.3.2

- Selecting numbers in a data table shows their n, mean, SD, SEM, median,
  min, max and sum.

## 0.3.1

- Recent projects: every project worked on in this browser is kept and
  listed on the start page, so starting a new project or opening a file no
  longer discards the previous one.
- Interactive (Plotly) graphs verified through the PowerPoint, Excel, figure
  and bundle exports.

## 0.3.0

- Significance brackets on graphs can use Tukey, Dunnett, Games–Howell or
  Dunn, so the stars match the one-way ANOVA / Kruskal–Wallis analysis.
- Exclude values without deleting them (Exclude button on a data table):
  they stay visible, greyed out, and are left out of analyses and graphs.
- Identify outliers → "Exclude flagged values" excludes what the test found
  in one click.
- "Use on another table": copy an analysis or graph, with its settings, onto
  a different data table from its menu in the sidebar.
- "Graph these results" on an analysis creates the matching graph with the
  same columns and, where a graph can reproduce it, the same test.
- Fixed: choosing an entry in a sidebar item's menu (Duplicate, Use on …)
  no longer jumps back to the original item.
- File → Methods paragraph: a draft "Statistical analysis" text listing the
  tests, settings, exclusions and software used in the project.

## 0.2.0

**Graphs**
- A third drawing engine: interactive Plotly charts (hover to read values,
  zoom, click legend entries to hide series), next to matplotlib and ggplot2.
- 20 more themes (30 in total), 16 more palettes (34), and Inter, IBM Plex and
  Montserrat fonts.
- A median combined with SD or SEM error bars now draws the interquartile
  range and says so.

**Exports you can keep editing**
- Graphs: PowerPoint with a native, editable chart (bar, line, scatter, pie)
  including error bars; Excel with the plotted numbers and a live chart; EPS.
- Figures: PowerPoint with every panel and label as a separate object; PDF as
  true vector.
- Results: Word with real tables, Excel with real numbers, Markdown.
- Data: Excel, CSV, GraphPad Prism (.pzfx), SPSS, Stata, R (.rds), Parquet.
- "Export everything": one zip with data, results, graphs, figures and slides.

**Start page**
- New landing page: the three steps at a glance and eight one-click examples
  that load data, run the analysis and draw the graph.

**Statistics**
- Fixes for the behaviours found while writing the guides, including: nested
  ANOVA with zero subgroup variance is tested on subgroup means; nested
  cluster labels in mixed models; Welch-consistent trend test and effect size
  in one-way ANOVA; Hodges–Lehmann estimates that match the Wilcoxon tests;
  the mixed-model option of repeated-measures ANOVA with several within
  factors; a homogeneity-of-slopes check for ANCOVA; generalized VIF; clearer
  naming of the test quoted in contingency-table summaries.
- Result tables state exactly which statistic, correction or interval was
  used wherever one is substituted.

**Known limitations**
- Exports were verified by re-reading the files and in LibreOffice, not in
  Microsoft Office, Prism, SPSS or Stata.
- Interactive graphs need a headless Chrome on the server for static export.

## 0.1.0 — first release

Point-and-click statistics and publication-quality graphs in the browser,
computed by R and Python.

**Data**
- Spreadsheet with paste from Excel, undo/redo and automatic column typing;
  import of CSV, Excel, SPSS, Stata, SAS, R, JSON and Parquet.
- Both data layouts everywhere: one column per group, or values plus a
  grouping column. Transforms, formulas and wide ↔ long reshaping.

**Analyses (48)**
- Descriptive statistics, normality, outliers (ROUT, Grubbs, ESD), frequency
  distributions; t tests and nonparametric tests; one-way to N-way,
  repeated-measures and mixed ANOVA with multiple comparisons; mixed-effects
  and nested models; correlation; linear, multiple, logistic, Poisson and Cox
  regression; nonlinear curve fitting with profile-likelihood intervals and
  interpolation; contingency tables; Kaplan–Meier; ROC; Bland–Altman, ICC and
  kappa; PCA and clustering; power and sample size.
- Results are checked in the test-suite against R, scipy, statsmodels and
  lifelines.

**Graphs (32 types, two engines)**
- Every graph can be drawn with matplotlib or ggplot2 from the same settings.
- Format panel for themes, palettes, fonts, axes, error bars, significance
  brackets and legends; multi-panel (faceted) graphs; text and arrow
  annotations; style sets; an all-graphs board; multi-panel figure layouts;
  export to PNG, TIFF, JPEG, PDF and SVG.

**Help that teaches**
- A guide for every analysis and graph type (when to use it, assumptions and
  how to check them, how to read the results, common mistakes, methods for
  statisticians), an ⓘ on every option, glossary tooltips on result tables, an
  interactive "Which analysis should I use?" guide, and a user guide.

**AI and automation**
- Bring-your-own-key assistant and AI-assisted import for any
  OpenAI-compatible server.
- MCP server (`analysis-ui-mcp`) so Claude can operate the app.

**Known limitations**
- Local, single-user application without access control.
- The Docker image has not been built in CI.
- AI features and the MCP server were tested against scripted stand-ins, not
  against live models or the Claude desktop apps.
- Where a method differs from GraphPad Prism's default, the result table's
  footnote names the method used.
