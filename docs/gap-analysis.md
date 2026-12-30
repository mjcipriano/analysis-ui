# Gap analysis: what biology papers need vs. what Analysis UI does

*Written for release 0.5.0; updated up to 0.14.0.*

## How this was done

This is a comparison of the app's analyses, graph types and figure tools
against (a) published meta-research on how biologists analyse and present
data and (b) the methods that are routine in current cell-biology, molecular
biology, pharmacology, immunology and genomics papers. It is **not** a
paper-by-paper count carried out for this document; where a number is quoted
it comes from the cited study.

Evidence used (retrieved from PubMed):

- Riedel et al. 2022 screened about 228,000 papers from 23 fields: bar graphs
  of continuous data remain common in biochemistry and cell biology,
  physiology, genetics, pharmacology, microbiology and immunology; dot, box
  and violin plots are the recommended replacements.
  <https://doi.org/10.1042/CS20220287>
- Weissgerber et al. 2018 examined 328 physiology papers: 84.5% used a t test
  or ANOVA, 95% of ANOVA papers did not say which ANOVA, and 26.7% did not
  name the post-hoc test. <https://doi.org/10.7554/eLife.36163>
- Lord et al. 2020, SuperPlots: show cell-level variability together with
  replicate-level reproducibility, and test on biological replicates.
  <https://doi.org/10.1083/jcb.202001064>
- Ho et al. 2019 and Claridge-Chang & Assam 2016, estimation statistics:
  report effect sizes with confidence intervals rather than P values alone.
  <https://doi.org/10.1038/s41592-019-0470-3>,
  <https://doi.org/10.1038/nmeth.3729>

## Already covered before 0.5.0

| Need | In the app |
|---|---|
| t tests, Mann–Whitney, Wilcoxon, one-sample tests | yes |
| One-way to N-way ANOVA, repeated measures, mixed ANOVA, nested ANOVA, mixed models | yes, with Tukey, Dunnett, Šidák, Holm, Games–Howell, Dunn |
| Saying exactly which test was used | results name it; File → Methods paragraph drafts the text |
| Correlation; linear, multiple, logistic, Poisson, Cox regression | yes |
| Dose–response / EC50, enzyme kinetics, standard curves, AUC | yes |
| Survival (Kaplan–Meier, log-rank, hazard ratio) | yes |
| Contingency tables, Fisher, χ², goodness of fit for expected ratios | yes |
| ROC, Bland–Altman, agreement | yes |
| PCA, clustering, power and sample size | yes |
| Graphs that show every data point (scatter, box, violin, raincloud, before–after) | yes |
| Volcano, heat map, forest, waterfall, survival, ROC graphs | yes |
| Multi-panel figures with panel letters; export to TIFF/PDF/SVG/EPS/PPTX | yes |

## Gaps closed in 0.5.0

| Gap | Why it matters | Added |
|---|---|---|
| Replicate-aware plots | Pooling cells from several experiments inflates n and shrinks P values | **SuperPlot** graph; tests run on replicate means |
| Effect sizes with intervals | Increasingly requested by journals and reviewers | **Estimation statistics** analysis and **estimation plot** (Gardner–Altman / Cumming) |
| qPCR | One of the most common bench assays; usually done by hand in a spreadsheet | **qPCR ΔΔCt** analysis with fold change, CI and tests on ΔCt |
| Correcting many P values | Screens, panels and omics tables | **Adjust P values** (Bonferroni, Holm, Hochberg, BH, BY, Storey q) |
| Overlap of gene lists | Standard in omics figures | **Enrichment** (hypergeometric) analysis; **Venn** and **UpSet** graphs |
| Trend across doses or stages | Toxicology, pharmacology, genetics | **Trend test** (Jonckheere–Terpstra, Cochran–Armitage) |
| Embeddings | Multi-marker and single-cell style data | **t-SNE / UMAP** |
| Pooling studies | Preclinical systematic reviews, replication across cohorts | **Meta-analysis** with forest and funnel plots |
| Marker-gene / enrichment dot plots | Ubiquitous in single-cell and pathway figures | **Dot matrix** graph |
| Clustered heat maps | Expression panels | Dendrograms and an annotation strip on the **heat map** |
| Images in figures | Most figures combine graphs with micrographs, blots or schematics | **Image panels** with crop, caption and calibrated **scale bar**; **text panels** |
| Journal sizing | Figures are rejected or rescaled when built at the wrong width | Width presets in mm for common journals |
| Pre-submission checks | Tiny text, mixed fonts and low-resolution images are common desk-reject reasons | **Check figure** and a colour-vision preview |

## Gaps closed in 0.6.0

| Gap | Added |
|---|---|
| Broken (split) axes | Y-axis break on the column, grouped and XY families; X-axis break on XY graphs. Every broken graph carries a note that distances across the break are not to scale |
| Inset graphs | Zoomed inset with outline and connectors on XY graphs |
| Annotations on images | Arrows, arrowheads, lines, text, box and ellipse outlines on image panels |
| Blot and gel labels | Molecular-weight marker column and lane labels |
| PDF as an image panel | One page of a PDF, kept vector in PDF output |
| Facets and excluded-value markers on the 0.5.0 graph types | Facets for SuperPlot and dot matrix; excluded markers for SuperPlot and estimation plot |
| Equivalence | TOST equivalence and non-inferiority test |
| Circular data | Circular statistics (Rayleigh, V, Watson–Williams) and rose plot |
| Bayesian alternative | JZS Bayes-factor t test |
| Genomics result plots | MA plot and Manhattan plot |
| Sample attrition | CONSORT-style flow diagram |

## Gaps closed in 0.12.0

| Gap | Added |
|---|---|
| Changing a graph where you see it | Click titles, axes, legend, data sets or empty space |
| Per data set appearance | Symbol, line, fill pattern, open or solid, hide |
| Two scales on one graph | Right-hand Y axis |
| Species names and units in labels | Italic, superscript and subscript; minor ticks |
| Evidence that the numbers are right | [Validation report](validation.md) |

## Gaps closed in 0.13.0

| Gap | Added |
|---|---|
| Image processing for figures | Levels, gamma, pseudo-colour and channel merging, with a note of what was applied |
| Schematics | Attached connectors, freehand shapes, templates, imported icons, 1535 built-in icons |

## Gaps closed in 0.14.0

| Gap | Added |
|---|---|
| Plate-reader data | Import, plate map, quality checks, tables for curve fitting |
| Models not in the list | Own equations, global fitting, binding and inhibition models |
| Drug combinations and exposure | Synergy models, non-compartmental pharmacokinetics |
| Trial and animal-study plots | Spider and swimmer plots |

## Gaps that remain

- **Sequencing-scale pipelines** — differential expression (DESeq2, edgeR,
  limma), single-cell clustering, peak calling. These belong in dedicated
  tools; the app graphs and tests their output tables.
- **Flow-cytometry gating, image quantification, densitometry** — upstream of
  the app.
- **Sankey / alluvial diagrams.**
- **Axial circular data** (0–180° orientations) and nonparametric circular
  tests.
- **Bayesian analyses beyond the t test** (ANOVA, regression, one-sided or
  interval hypotheses).
- **Facets on estimation plots, Venn and UpSet graphs**; a broken axis
  together with facets, log scales or an inset.
- **Annotations and blot labels through the assistant / MCP tools** (they can
  only be added by hand).
