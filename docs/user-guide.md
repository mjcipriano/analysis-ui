# User guide

Analysis UI is for scientists who need sound statistics and good figures
without becoming statisticians — and for statisticians who want to get
routine work done quickly. This guide walks through the app; the reference
pages go deeper:

- [Which analysis should I use?](choosing-an-analysis.md) — a decision guide
- [Analyses](analyses.md) — every analysis: when to use it, assumptions, how to read the results, options, methods
- [Graph types](graphs.md) — every graph type and every formatting option
- [Glossary](glossary.md) — P values, confidence intervals, SD vs SEM and 60 more terms in plain language
- [MCP server](mcp.md) — let Claude operate the app

Everything in these pages is also inside the app: press **F1** or click **Help**.

## 1. The idea

There are three kinds of things in a project, listed in the sidebar:

| | What it is |
|---|---|
| **Data tables** | Your numbers. One table can feed many analyses and graphs. |
| **Results** | Analyses. Each has options on the left and a results sheet on the right. |
| **Graphs** (and **Figure layouts**) | Editable figures, and pages that combine several graphs. |

Analyses and graphs stay linked to their table: change a value or an option
and they recalculate. Nothing is ever "run once and frozen".

## 2. Getting data in

- **Type** into a new table, **paste** from Excel or Google Sheets
  (Ctrl/⌘+V; a header row becomes the column names), or **drop a file** on the
  window (CSV, Excel, SPSS, Stata, SAS, R, JSON, Parquet).
- With an AI key configured, *Import with AI* reads messy sheets — title rows,
  unit rows, several tables on one sheet — shows what it found and creates the
  tables when you confirm. The AI only decides where the tables are; the
  values are copied by the program.

### Two ways to lay out groups — both work everywhere

**One column per group** (as in GraphPad Prism):

| Control | Drug A | Drug B |
|---|---|---|
| 98 | 84 | 70 |
| 102 | 91 | 69 |

**Values plus a grouping column** (tidy data, as in R or jamovi):

| Response | Treatment |
|---|---|
| 98 | Control |
| 84 | Drug A |

Use whichever your data already have. Designs with two or more factors
(treatment × sex), covariates, or repeated measures need the second form:
one row per observation and one column per variable. *Transform → Reshape*
converts between the two.

### Column types

Each column is **numbers**, **categories** (group names, IDs) or **ordered
categories** (low < medium < high). The type is detected as you type; change
it from the ▾ on the column header. The order of categories set there is the
order used on graph axes and in tables.

### What is a row?

One row should be one **independent unit** — an animal, a patient, a culture
prepared separately. Three wells pipetted from the same sample are technical
replicates, not three subjects: average them, or use a nested analysis.
Getting this wrong is the most common cause of P values that are too small.

## 3. Choosing and running an analysis

Click **Analyze**. If you know what you want, search for it. If not, click
**Not sure which one?** — a few plain-language questions (How many groups?
Same subjects measured twice? Numbers or categories?) lead to a
recommendation with the reason for it.

Pointing at an analysis in the list shows what it is for, what data it needs
and when something else is better.

In an analysis:

- **Columns are assigned automatically**; change them at the top of the left
  panel. Fields that still need a column are highlighted.
- **Every option has an ⓘ**. It says what the option does, when you would
  change it, and what each choice means. The explanation of the choice
  currently selected is shown under the control.
- The **Guide** tab explains the analysis: when to use it, its assumptions
  and how to check each one here, how to read every part of the results,
  common mistakes, a model sentence for your paper, and — for statisticians —
  the exact method and references.
- **Results** begin with a plain-language conclusion. Column headers with a
  dotted underline (P value, df, SEM, 95% CI …) explain themselves when you
  point at them.
- Tables copy into Excel or Word; the whole sheet saves as HTML or prints.

### Reading results responsibly

- Look first at the **size of the effect and its confidence interval**, then
  at the P value. A tiny difference can be "significant" with enough data,
  and a large one can miss significance with too little.
- A P value is *not* the probability that the result is due to chance, and
  P > 0.05 does *not* show that there is no difference.
- Comparing many groups or outcomes needs a **multiple-comparison**
  correction; the ANOVA-family analyses do this for you and say which method
  was used.
- When a method here differs from another program's default, the table
  footnote names the method used.

## 4. Graphs

Click **Graph** and pick a type; the gallery shows what each looks like.

- The **Format** panel on the right controls everything, each option with its
  ⓘ. Double-click the title, an axis or the data to jump to the right setting.
- **Engine**: draw with matplotlib or ggplot2 — the numbers are identical.
- **Error bars**: SD shows how scattered the data are; SEM and 95% CI show how
  precisely the mean is known. Say which you used in the legend.
- **Significance brackets** can be added from the Significance section; for a
  full report with the right multiple-comparison method, run the analysis.
- **Panels**: split a graph by a variable. **Text and arrows**: use the
  Annotate buttons, then drag.
- **Style sets** make every graph in a project look the same (Nature, Science,
  slide …, or save your own). The **All graphs** board lets you restyle
  several at once.
- **Figure layouts** combine graphs into a multi-panel figure with A/B/C
  labels.
- **Export** PNG/TIFF up to 1200 dpi, or vector PDF/SVG.

## 5. Working faster

| | |
|---|---|
| Ctrl/⌘+K | Search and run anything — analyses, graph types, glossary terms |
| Ctrl/⌘+J | AI assistant (needs your own OpenAI-compatible key) |
| F1 | Help |
| Select columns → Analyze | Use only the selected columns |
| Ctrl/Shift-click in the sidebar | Select several items for bulk actions |

## 6. Saving

*File → Save project* writes one `.aui.json` file with tables, analyses,
graphs, layouts and styles. The session is also kept in the browser between
visits.

## Recent projects

The app saves your work in the browser as you go. The last 12 projects are listed on the start page under *Continue where you left off*; click one to reopen it (results are recalculated when you open them). These copies live only in this browser: use **File → Save project** for a file you can back up, move to another computer or share.
