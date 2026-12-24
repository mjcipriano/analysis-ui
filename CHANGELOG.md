# Changelog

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
