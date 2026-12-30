# User guide

Analysis UI is for scientists who need sound statistics and good figures
without becoming statisticians — and for statisticians who want to get
routine work done quickly. This guide walks through the app; the reference
pages go deeper:

- [Which analysis should I use?](choosing-an-analysis.md) — a decision guide
- [Analyses](analyses.md) — every analysis: when to use it, assumptions, how to read the results, options, methods
- [Graph types](graphs.md) — every graph type and every formatting option
- [Glossary](glossary.md) — P values, confidence intervals, SD vs SEM and 60 more terms in plain language
- [Use it with your Claude account](#use-it-with-your-claude-account) — let Claude operate the app ([MCP server](mcp.md))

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

Pasted and imported data arrive as **general** tables: their columns are used
exactly as they are. To get a layout made for your experiment, with the right
analyses filled in, use a [table type](#3-table-types).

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

## 3. Table types

**New data table** (start page, the **+** beside *Data tables*, or Ctrl/⌘+K)
shows eight layouts, each with a small picture, what goes in it, what it suits
and an example dataset. The type of a table decides which analyses and graphs
are offered first, and fills in their columns for you. Everything else stays
available under *All*.

### Which table do I need?

The second tab of that dialog asks up to four questions: what you measured,
how many things define your groups, whether the same subjects were measured
more than once, and whether you have the individual values or only mean and
error. It ends with a recommendation, the reason for it and a small worked
example. In short:

| You have … | Use |
|---|---|
| one value per subject, groups defined by one thing | **Column** |
| the same, groups defined by two things (treatment and time) | **Grouped** |
| measurements at a series of doses, times or concentrations | **XY** |
| numbers of subjects by group and outcome | **Contingency** |
| time until an event, some subjects still event-free | **Survival** |
| counts that add up to one total | **Parts of a whole** |
| several different measurements on each subject | **Multiple variables** |
| many measurements from each animal or dish | **Nested** |

### The eight types

**Column** — one column per group; groups may have different numbers of
values. Tick **Rows are matched (same subject)** when one row is one subject
(before and after, every donor in every condition): paired and
repeated-measures tests are then offered first. A first column of subject names
is kept as row titles.

| Control | Drug A | Drug B |
|---|---|---|
| 98 | 84 | 70 |
| 102 | 91 | 69 |

*t tests, one-way and repeated-measures ANOVA, rank tests, descriptives, ROC ·
bar, scatter, box, violin, before–after graphs*

A t test starts with the first two columns (change them in its panel). An ROC
curve takes the first column as the controls and the second as the patients;
move a column with its ▾ menu to change which.

**Grouped** — two factors: one in the rows, the other in the column groups,
with replicates side by side in subcolumns. Name both factors above the table
(*Rows are*, *Columns are*).

| Time | Control 1 | Control 2 | Treated 1 | Treated 2 |
|---|---|---|---|---|
| Week 0 | 101 | 99 | 98 | 102 |
| Week 4 | 330 | 310 | 205 | 220 |

*Two-way ANOVA, multiple t tests (one per row; two column groups), mixed model
· grouped bar, points, box and violin graphs, interaction lines*

**XY** — X in the first column, one column group per Y data set, replicates
for the same X in subcolumns.

*Curve fitting and dose–response, linear and simple logistic regression,
correlation, area under the curve, standard curves · XY scatter, lines,
regression and dose–response graphs*

**Contingency** — one row per group, one column per outcome, each cell the
exact number of subjects.

*Chi-square and Fisher's exact test, relative risk, odds ratio · grouped bars
of the counts, count bars, heat map*

**Survival** — one row per subject: the elapsed time, then 1 (the event
happened) or 0 (censored) in the column of the subject's group.

| Months | Control | Treated |
|---|---|---|
| 5.2 | 1 | |
| 21.0 | | 0 |

*Kaplan–Meier with log-rank test, Cox regression · survival curves*

**Parts of a whole** — a category and its count or fraction on each row.

*Binomial test and chi-square goodness of fit, confidence interval of a
proportion (these need whole counts) · pie, donut, count bars*

**Multiple variables** — tidy data: one row per observation, one column per
variable (numbers and categories).

*Correlation, multiple, logistic and Poisson regression, two-way and N-way
ANOVA (including three factors), mixed models, PCA and clustering ·
correlation matrix, XY, heat map*

**Nested** — column groups are treatments, each subcolumn is one subgroup (an
animal, a culture; rename it from the ▾ menu) and its rows are repeated
measurements of it.

*Nested t test and nested one-way ANOVA · SuperPlot*

### Individual values or mean and error

Column, Grouped, XY and Nested tables take the individual replicate values;
the app computes mean, SD, SEM, confidence interval or range. Column, Grouped
and XY tables can instead take **mean, SD and N** or **mean, SEM and N** that
were calculated elsewhere (not Nested). Such a table offers only what can be
computed from summaries:

| Table of means | Analyses | Graphs |
|---|---|---|
| Column | t test (two groups), one-way ANOVA, descriptives | bar, column scatter |
| Grouped | two-way ANOVA, multiple t tests (two column groups), descriptives | grouped bar, grouped points, interaction lines |
| XY | curve fitting, linear regression, area under the curve, multiple t tests (two data sets), descriptives | XY scatter, lines, regression, dose–response, bubble |

Everything else (rank tests, paired tests, normality checks, graphs of single
points) needs the individual values, and is greyed out with that explanation.

### Editing a table

- **+ Group / + Data set / + Outcome** adds one; the ▾ on a column (or a click
  on the group header) renames, moves or deletes it.
- **Replicates** (or **Subgroups per group**) adds or removes subcolumns; a
  single subcolumn can be added to one group from its ▾ menu.
- **Paste** a block from a spreadsheet onto the top-left cell. A header row
  names the groups (leave the cells to its right blank, or repeat the name,
  where a group has several subcolumns), and row labels may be included. A
  table of means per group also accepts rows of *Group, Mean, SD, N*.
- Leave a cell empty where there is no value. **Excluded** values stay visible
  and are left out. Neither is ever counted as zero.
- *Transform* on a table with a layout makes a transformed **copy** with the
  same layout; normalisations treat all replicates of a data set together.

### Changing the type

Click **Table type: … change / what is this?** above the table. A change that
keeps every value is made in place (Ctrl/⌘+Z undoes it), and the analyses and
graphs of the table follow. A change that would lose something says what, and
makes a converted **copy**, leaving the original as it is.

| From | To | |
|---|---|---|
| General, Multiple variables | Column, Grouped, XY, Survival, Contingency, Parts, Nested | you choose which column plays which role; a copy if other columns would be left out |
| Column, Grouped, XY, Nested, Survival, Contingency, Parts | Multiple variables | one row per observation |
| Column, Grouped, XY (individual values) | the same type with mean, SD/SEM and N | always a copy |
| Mean and SD | Mean and SEM, and back | in place when every entry has N |
| Nested | Column of subgroup means | always a copy |
| Contingency with one outcome | Parts of a whole | in place |

Projects and imported files without a type keep working exactly as before. In
them, and in a Multiple variables table, a comparison of groups can be given
either as one column per group or as a values column plus a grouping column;
*Transform → Reshape* converts between the two.

Not covered by a table layout: three factors (use Multiple variables with three
factor columns), and repeated measures in two factors (Multiple variables with
a subject column).

## 4. Choosing and running an analysis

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

## 5. Graphs

Click **Graph** and pick a type; the gallery shows what each looks like.

- **Change a graph by clicking on it** (see below). The **Format** panel on
  the right controls everything, each option with its ⓘ.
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
- **Figure layouts** combine graphs, images and text into a multi-panel
  figure with A/B/C labels — see the next section.
- **Export** PNG/TIFF up to 1200 dpi, or vector PDF/SVG.

### Editing on the graph

Point at a part of the graph: it lights up and says what a click will do. A
click, a double click and a right click all do the same.

| Click | What you can change |
|---|---|
| A title or axis title | The text, typed where it is. Enter or a click elsewhere keeps it, Esc drops it |
| An axis or its tick labels | Title, minimum, maximum, scale, tick interval, axis break, label angle |
| A bar, point, line or legend entry | That data set: colour, symbol and size, fill, line, pattern, left or right Y axis, hide |
| The legend | Position and title. **Drag** it to move it to a side or an inside corner |
| Significance labels | The test and how the labels read |
| Empty space | Title, theme, colours, font size, width and height, grid lines, legend position |

- Each kind of graph offers the data set settings it can draw: a survival
  curve has colour and line, for example, and no symbol size.
- **Data sets** in the Format panel has the same controls as a list. Use it to
  find a data set you have hidden (**Show** is also in the settings you get
  from empty space).
- Put a data set on the **right Y axis** and the right axis gets its own title,
  range and scale: click it, or look under Axes in the panel.
- **Apply to all graphs of this table** gives the data set of the same name the
  same colour, symbol, line and pattern in the other graphs of the table.
- **Reset** in each popover puts just that part back.
- **Ctrl/⌘ Z** undoes changes to the graph and **Ctrl/⌘ Shift Z** (or Y) redoes
  them; the arrows above the graph do the same. Each graph has its own history,
  separate from the one of the data tables, for as long as the app is open.
- **Without a mouse:** Tab to a part of the graph, press Enter, and Esc to
  close.
- **Interactive engine:** dragging across the plot zooms in. **Reset zoom** (or a
  double click) shows everything again. Zooming only affects the screen, not
  exports.
- **Copy this graph’s look / Paste look** carries the colours, symbols, lines
  and patterns of single data sets over by their order (first to first), never
  by name. Saved style sets do not include them, nor the right-axis settings.
- A few drawings have no parts that can be picked out (ggplot2’s dot plot
  matrix and flow diagram): a click there opens the graph settings, and the
  Format panel has the rest.

## Figures: graphs, images and text on one page

A **figure layout** (sidebar → *Figure layouts* → **+**) is a page of panels
with letters A, B, C. A panel can be

| Panel | What it is for | How to add it |
|---|---|---|
| **Graph** | Any graph of the project, redrawn at the size of its panel | *Add a graph* |
| **Image** | Micrographs, western blots, gels, photos, schematics, PDF pages | *Add image*, or drop image files on the figure |
| **Text** | A legend, key or note: optional bold heading plus wrapped text | *Add text* |
| **Blank** | An empty cell, to leave a gap | *Add blank* |

Panels fill the cells of the chosen **arrangement** in list order, and any
kind of panel can go in any cell. Reorder by dragging a row or with the
up/down arrows. Text and blank panels do not use up a letter.

**Images.** PNG, JPEG, TIFF (8-, 16- and 32-bit; first page of a stack), GIF,
WebP, BMP, SVG and PDF are accepted, up to 64 MB per file. Images are stored inside the project,
so they travel with the project file, the autosaved session and *Recent
projects*. PNG and JPEG files are kept byte-for-byte; other formats are
converted to PNG (lossless). An image larger than **4000 px** on its long
side is reduced to 4000 px and you are told so; 16-bit images are stretched
linearly to 8 bit for display.

A **PDF** file gives one page — the first; for another page set *PDF page* in
the panel's settings and choose the file again with *Replace image*. Only that
page is stored. It stays vector artwork in PDF exports and is drawn as pixels
(600 dpi at the panel size, at most 6000 px on the long side) in SVG,
PNG/TIFF and PowerPoint exports, on a transparent page. Password-protected
and damaged PDFs are refused with the reason. (PDF panels need the `office`
extra: `pip install "analysis-ui[office]"`.)

Click an image panel in the list — or the image itself in the preview — to
edit it:

- **Fit** – *Whole image* (letter-boxed in its cell) or *Fill panel* (the
  overhang is cropped). **Zoom** crops further; the two position sliders
  choose which part stays visible. Nothing is thrown away — the crop can be
  changed at any time, and in PowerPoint the crop is PowerPoint's own.
- **Border**, **background** (behind a letter-boxed or transparent image)
  and the colour of the **panel letter**. The letter is drawn on the image;
  *Auto* makes it white on a dark image.
- **Scale bar** – enter its length and unit (for example 50 µm) and the
  **calibration in pixels per unit of the original file** (from the
  microscope software, or Fiji: *Analyze → Set Scale*). The bar is then drawn
  at exactly that many image pixels, whatever the panel size or crop.
  Calibration stored by ImageJ/Fiji in a TIFF is read automatically. Choose
  the corner, colour, thickness and whether the bar is labelled. A bar that
  would be wider than the visible image is not drawn and a warning explains
  why. The app cannot know the calibration of a PNG or JPEG: a wrong number
  gives a wrong bar.
- **Caption** – a short label on the image (DAPI, Merge …) in a corner.
- **Replace image…** swaps the file and keeps everything else: fit and crop,
  border, scale bar, caption, annotations and blot labels. If the new file
  carries its own calibration (ImageJ TIFF) that is used; if its pixel size
  differs you are asked to check the calibration, and if its shape differs,
  to check the annotations.
- **Match image settings…** copies the look of this image panel to the other
  image panels you tick, so a row of channels is uniform: fit, zoom and crop
  position, border, background, panel-letter colour, the scale bar (shown or
  not, length, unit, corner, colour, thickness, label) and the caption style.
  Not copied: the image, its name, the caption text, annotations and blot
  labels. **Calibration is never overwritten** — it belongs to each file. A
  panel that has none receives this panel's calibration only when its image
  has exactly the same pixel size (as the channels of one acquisition do);
  otherwise the same number would draw a bar of the wrong length, so that
  panel shows no bar until you enter its own calibration. Panels with the
  same pixel size are pre-selected.

**Annotations on an image.** With an image panel selected, choose a tool
under *Annotations on the image* and draw on the image in the preview:

| Tool | How to place it |
|---|---|
| **Arrow** | drag from the tail to the tip |
| **Arrowhead** (no tail) | click where the tip goes, or drag towards the tip to aim it |
| **Line** | drag from end to end |
| **Text** | click, type, Enter |
| **Box**, **Ellipse** (outlines, for regions of interest) | drag from corner to corner |

Click an annotation to select it; drag it to move it; drag its round handles
to resize it or re-aim it; double-click text to edit it; **Delete** removes
it and Esc deselects. The selected annotation's colour, line width (arrowhead:
size; text: size, alignment, bold) are set in the panel. A new annotation is
white on a dark image and black on a light one until you pick a colour, which
is then reused for the next ones on that image.

Annotations are **attached to the image, not to the panel**: positions are
stored as fractions of the whole image, so an arrow stays on the same cell or
band when you resize the panel, change the fit, zoom or move the crop — and
when the crop cuts through an annotation, the part outside the visible image
is cut off (an annotation wholly outside is not drawn). Line widths and text
sizes are points on the page and do not change with the panel size.

**Blot and gel labels** (under *Blot / gel labels*) are drawn *outside* the
image, inside the panel's cell; the image is made slightly smaller to make
room.

- **Molecular-weight markers** – type the sizes from top to bottom
  (`250, 150, 100, 75, 50, 37`). Each gets a handle on the edge of the image:
  drag it onto its band. Options: unit (shown once above the column, e.g.
  kDa), left or right side, tick marks, size and colour.
- **Lane labels** – type one label per lane (`Ctrl, KO, Rescue`; an empty
  entry leaves a lane unlabelled). They are spaced evenly between a left and
  a right bound: drag the two diamond handles on the top edge of the image to
  the outer edges of the first and last lane (or use the sliders). Rotation
  0°, 45° or 90°, size and colour.

Marker positions and lane bounds are fractions of the whole image as well, so
they follow the bands when you crop; labels of bands or lanes that are cropped
away are left out.

**Journal sizes.** *Page → Journal width* sets the figure width to typical
column widths: Nature-style 89 / 120 / 183 mm, Cell 85 / 114 / 174 mm,
Science 57 / 121 / 184 mm. These are typical values — journals differ and
change their rules, so check the current author guidelines. The size is shown
in mm and inches, with a warning when the figure is taller than 247 mm (a
Nature-style page).

**Check figure** reports, for the figure at its final size:

| Check | What it looks at | What it cannot see |
|---|---|---|
| Smallest text | The text actually drawn in each graph panel, plus captions, scale-bar labels, text annotations, marker and lane labels, text panels and panel letters; warns below 5 pt (journals typically want 5–7 pt) | Text inside image files; graphs of the interactive engine are judged from their font settings |
| Consistent styling | Font family and the sizes of axis titles, tick labels, legends and titles across graph panels | Colours, line widths, symbol sizes |
| Image resolution | Stored pixels per inch at print size after cropping; warns below 300 dpi | Whether an image was enlarged before import; SVG and PDF images (no pixels) |
| Page height | Against 247 mm | Other journals' limits |
| Free elements | The size of every free text (it counts for *Smallest text*); the font families used in the whole figure — free text, graphs, panel letters and captions — with a warning for more than two; elements partly or completely outside the page; pixels per inch of free raster images at their size on the page | Super- and subscripts (65 % of the text size) are not counted; **whether text, icons or shapes overlap or hide panel content or each other is not checked** — look at the preview |

Not checked: colour mode (RGB/CMYK), file size, line weights and image
integrity rules. The **colour-vision preview** shows the on-screen preview as
seen with deuteranopia, protanopia or tritanopia (Machado et al. 2009, full
severity) or in greyscale; it never changes the exported file.

**Export** as PNG / TIFF (images resampled at the chosen dpi), SVG (images
embedded, text is text), vector PDF (images keep their own pixels, capped at
600 dpi; scale bars, captions and text panels are vector and selectable) or
PowerPoint (every image is its own picture; scale bar, its label, captions
and text panels are separate, editable objects). Annotations and blot labels
look the same in every format: vector shapes and real text in SVG and PDF,
anti-aliased pixels in PNG/TIFF, and separate editable shapes and text boxes
in PowerPoint (an arrow is a group of a line and its head). PowerPoint cannot
crop shapes, so where the crop cuts a line, box or ellipse only its visible
part is exported (as a freeform line); text is never cut there.

### Free elements, text and icons

On top of the panel grid a figure has a **free layer**: text boxes, icons,
arrows, shapes and small images that can sit anywhere on the page — across
panels, in the margins, or on a **blank panel** used as a canvas for a
schematic. Everything is in *Free elements: text, icons, shapes* on the right.

**A schematic without panels.** For a pathway, a workflow or a graphical
abstract choose **New schematic…** (the + of *Figure layouts* in the sidebar,
the ⋯ menu of a figure, or Ctrl/Cmd+K → “New schematic”). It asks for a width
(the journal presets, or any value in mm), a height in mm and a background —
white, transparent or a colour — and gives one free canvas with no grid and no
panel letters. Size and background can be changed afterwards under *Canvas*.
Everything below works on it, it is checked and exported like any figure (PNG,
TIFF, SVG, PDF, PowerPoint, and in “Export everything”), and image files
dropped on it become free images. A transparent background is kept in PNG,
SVG, PDF and PowerPoint; TIFF gets a white page. Graph panels cannot be added
to a schematic — to combine both, make a multi-panel figure and draw on it.

| Element | How to add it | What can be changed |
|---|---|---|
| **Text** | *Text* tool and click — or just **double-click empty space** | Font (the same installed fonts as for graphs: Arial/Liberation Sans, Inter, IBM Plex Sans / Serif / Mono, Montserrat, DejaVu …), size in pt, bold, italic, underline, colour, alignment, line spacing, rotation, optional background and border, and an optional **width** to wrap to |
| **Icon** | *Icons…* opens the library: click an icon to place it in the middle of the visible part of the figure, or drag it to its spot | Every colour slot (fill, accent, detail, outline …), size, rotation, flip, opacity; *Replace…* swaps the drawing and keeps place, size and matching colours |
| **Arrow, Inhibit ⊣, Curved, Line** | Choose the tool, drag from tail to tip (a click gives a default size) | Start and end: none, arrow, open arrow, T-bar (inhibition), ball; arrows at both ends for a double-headed arrow; colour, width, solid / dashed / dotted, head size; drag the yellow middle handle to bend any line |
| **Box, Rounded, Ellipse** | Drag from corner to corner (Shift: square / circle) | Line colour, width and style, fill colour and fill opacity, corner radius, rotation |
| **Bracket, Brace** | Drag from corner to corner | Line colour and width; flip or turn them to face the other way |
| **Image** | *Image…* (a logo, a cut-out) | Size, rotation, flip, opacity |

**Text.** Enter starts a new line. A new text is as wide as its longest line.
To make it a paragraph that **wraps**, drag the handle at its left or right
edge (or choose *Wrap to a width* in its settings): the text then has a width
— stored like every other length, as a fraction of the page width — and its
lines are broken at spaces to fit. The breaks are computed on the server with
the real font files and are the same in the preview, SVG, PDF, PNG and TIFF.
(While you drag, the preview breaks the lines itself and corrects them a
moment later if the server disagrees — in a test of 1,950 paragraphs in all 13
fonts that happened for about 1 in 40.) A word longer than the width is not
cut; lines you ended with Enter still end there; the block grows downwards.
*As typed* removes the width again. In PowerPoint a text with a width becomes
a wrapping text box of that width with your paragraphs; PowerPoint breaks the
lines itself with the fonts of its computer, so a line can end a word earlier
or later there. Write
`^{2}` for a superscript and `_{2}` for a subscript — `Ca^{2+}`, `H_{2}O` —
or select some text and press the x² / x₂ buttons. The small palette under the
text box inserts Greek letters and symbols (α β γ δ µ Δ ° ± × → …).
Double-click a text on the figure to type in place; Esc or a click elsewhere
finishes. The preview loads the fonts from the server, so it shows the same
typeface as the exported file.

**Icons.** The library holds original drawings for biology — cells,
organelles, molecules and nucleic acids, microbes and viruses, lab equipment,
model organisms and people, organs and tissues, symbols. Search by name or
keyword (“mito” finds the mitochondrion; small typos are forgiven), browse by
category, or pick from *Recent* and *★ Favourites* (point at an icon and click
its star, or press F; both lists are kept in this browser). Results are
ranked: the exact name first, then names that begin with what you typed, then
whole keywords — so a format's trade name (“BiTE”, “CrossMab”, “DuoBody”)
finds its drawing — then parts of words. Pointing at an icon shows its name
and category at the bottom of the panel; the slider in the title bar sets the
size of the thumbnails. With the keyboard: type to search, ↓ moves into the
grid, the arrow keys move, Enter places the icon. A click places the icon in
the middle of the part of the figure you can see, about 12 % of the page wide
(less on a low page), and selects it; clicking again steps down and to the
right so that icons do not land exactly on top of each other. The panel can
be dragged by its title bar.
Every icon is a vector drawing with named colour slots. With an icon selected:

- each slot has a colour picker and quick swatches: the colours of this
  figure's graph palette and a row of greys;
- **Outline = text colour** matches the outline to the figure's text;
- **Apply to all icons** gives every icon of the figure these colours, slot by
  slot, for a uniform look; **Reset colours** returns to the icon's own.

**Selecting and arranging.**

| To do this | Do this |
|---|---|
| Select | Click; **Shift-click** adds or removes; drag a rectangle over empty space to select everything it touches; Ctrl/Cmd+A selects all; Esc clears |
| Select | **Tab** / Shift+Tab walk through the elements one by one (while the figure, not a control on the right, has the focus) |
| Move | Drag (press Shift while dragging to keep it horizontal or vertical); **arrow keys** nudge by 1 pt, with Shift by 10 pt |
| Copy by dragging | Hold **Alt / Option** when you start dragging: a copy is dragged and the original stays |
| Resize / turn | Drag the square handles (icons and images keep their shape; Shift keeps a box's shape; the two handles of a text set its width); drag the round handle above the element to turn it (Shift: steps of 15°). Lines have a handle at each end (Shift: steps of 15°) and one in the middle to bend them |
| Resize / turn several | With several elements (or a group) selected, a dashed box surrounds them. Drag one of its corners to **scale them together** about the opposite corner: positions and sizes change, line widths, arrow heads and text sizes do not (a text with a width gets a new width and is wrapped again). Hold **Shift** while dragging the corner to scale the **text sizes too**. Drag the round handle to **turn them all** about the middle of the selection (Shift: steps of 15°) |
| Flip | *Flip ↔* / *Flip ↕* (with several selected, or in the right-click menu) mirror the selection about its middle; text moves to the mirrored place and stays readable |
| Snap | While you drag, edges and centres snap to other elements, to panel edges and centres and to the page, with pink guide lines. Untick *Snap* or hold **Ctrl / Cmd** while dragging to switch it off |
| Right-click | A menu with the common actions for the element or selection (edit text, duplicate, copy, cut, paste, order, flip, group, lock, delete); on empty space: add text here, paste, select all |
| Align / distribute | With two or more selected: align left, centre, right, top, middle, bottom; with three or more: distribute horizontally or vertically (equal gaps) |
| Order | Bring to front / forward (`]`), send backward (`[`) / to back. Free elements are always above the panels |
| Group | *Group* (Ctrl/Cmd+G) makes a selection move and select as one; *Ungroup* is Ctrl/Cmd+Shift+G. Groups are for editing: in exports every element stays its own object |
| Lock | A locked element cannot be moved, resized or deleted with the keyboard until it is unlocked — handy for a background frame |
| Duplicate, copy, paste | Ctrl/Cmd+D duplicates. Ctrl/Cmd+C then Ctrl/Cmd+V pastes — in another figure at the same place, so a schematic can be reused |
| Delete | Delete or Backspace |
| Undo / redo | Ctrl/Cmd+Z and Ctrl/Cmd+Shift+Z or Ctrl/Cmd+Y (or the two arrow buttons), while the figure is shown and you are not typing in a field. Free elements have their own undo history per figure, for the current session; it does not include changes to panels or page size |

*All elements* at the bottom of the section lists them top-first; click a row
to select an element that is hard to reach on the figure. The line under the
figure lists the main shortcuts; *Shortcuts ▾* hides it.

**Positions and page size.** Positions and sizes of free elements are stored
relative to the **page width**. Changing the page width scales a drawing as a
whole (text sizes and line widths stay in points); adding rows or changing the
panel height leaves it where it is, measured from the top of the page. After a
big change of page size, select the drawing (drag a rectangle) and move it
back onto its panel.

**In exports** free elements are drawn above everything else and look the
same in every format:

| Format | Text | Icons and shapes |
|---|---|---|
| SVG | Real text with its font family | Vector; each icon is a group of paths with your colours |
| PDF | Real, selectable text with the font embedded | Vector |
| PNG / TIFF | Drawn at the chosen dpi | Drawn at the chosen dpi |
| PowerPoint | An editable text box in the same font, with super/subscripts (a text with a width: a wrapping text box of that width) | Lines, arrows, boxes, ellipses, brackets and braces are PowerPoint shapes (an inhibition arrow is a group of a line and its bar; a curved arrow is a freeform line). Each icon is a picture that also carries its SVG drawing: PowerPoint 2016 or later shows the vector version and *Graphics Format → Convert to Shape* makes it editable; other programs show the picture |

Fonts are embedded in PDF; SVG and PowerPoint name the font, so the computer
that opens the file needs it installed (otherwise it substitutes a similar
one). Icons, shapes and free images in PNG, TIFF and PDF exports need the
optional `cairosvg` package (`pip install 'analysis-ui[office]'`); SVG export
always works. The icon
format, for adding your own, is described in [icons.md](icons.md).

## 6. Working faster

| | |
|---|---|
| Ctrl/⌘+K | Search and run anything — analyses, graph types, glossary terms |
| Ctrl/⌘+J | AI assistant (needs your own OpenAI-compatible key; with a Claude account, see [below](#use-it-with-your-claude-account)) |
| F1 | Help |
| Select columns → Analyze | Use only the selected columns |
| Ctrl/Shift-click in the sidebar | Select several items for bulk actions |

## Use it with your Claude account

You do not need an API key to have Claude help you. Install
[Claude Desktop](https://claude.com/download) and sign in, then in Analysis UI
choose **File → Connect to Claude… → Add to Claude Desktop** and restart Claude
Desktop completely. Now ask Claude, for example, *“Look at my table in Analysis
UI, tell me which test fits these data, and run it.”* Claude loads data, runs
analyses and draws graphs in the app window; everything stays editable.

What Claude reads from the app is sent to Anthropic as part of your
conversation — keep that in mind with sensitive data. More, including
troubleshooting: [MCP server](mcp.md#use-it-with-your-claude-account).

## 7. Saving

*File → Save project* writes one `.aui.json` file with tables, analyses,
graphs, layouts and styles. The session is also kept in the browser between
visits.

Exporting a data table keeps its layout readable: subcolumns are headed
“Group – replicate 1”, “Group – Mean” and so on. The `.pzfx` export keeps the
subcolumns of XY and Grouped tables of individual values and the Contingency
and Survival layouts; other tables are written as plain columns.

## Recent projects

The app saves your work in the browser as you go. The last 12 projects are listed on the start page under *Continue where you left off*; click one to reopen it (results are recalculated when you open them). These copies live only in this browser: use **File → Save project** for a file you can back up, move to another computer or share.
