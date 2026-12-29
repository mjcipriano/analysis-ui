# Exporting: take your work into other programs

Analysis UI exports **native, editable objects** wherever the target program
has one: real numbers and Excel tables instead of text, real Word tables
instead of screenshots, real PowerPoint and Excel charts (with your error
bars) next to the picture of the graph. This page says which export to use
for what, what exactly is editable in each file, and where the limits are.

## I want to … → use this export

| I want to … | Use | What you get |
|---|---|---|
| Edit the graph in Illustrator, Inkscape or Affinity | **SVG** or **PDF** with *editable text* switched on | Vector shapes; text stays text (retype, change the font) |
| Submit a figure to a journal | **TIFF**, **EPS** or **PDF**, 600–1200 dpi for TIFF | TIFF is LZW-compressed; EPS and PDF are vector |
| Put the graph on a slide and restyle it there | **PowerPoint (.pptx)** of the graph | Slide 1: high-resolution picture. Slide 2: a native PowerPoint chart you can recolour, relabel and "Edit Data" |
| Rearrange the panels of a multi-panel figure | **Figure → PowerPoint** | One slide; every panel is its own picture, the labels A, B, C and the title are text boxes |
| A multi-panel figure for print | **Figure → PDF** | True vector PDF (no pixels), labels and title are real text |
| Keep analysing in Prism | **Data → Prism (.pzfx)** | One Prism data table per table |
| Keep analysing in SPSS / Stata / R | **Data → .sav / .dta / .rds** | Variables with valid names, the original column names kept as labels; R factors keep their level order |
| Have the numbers in Excel with a chart that follows them | **Graph → Excel (.xlsx)** | The plotted data, the summary (n, mean, error) and a native Excel chart that references those cells |
| Put the results into a manuscript | **Results → Word (.docx)** | Editable tables in a journal-like style, the plain-language conclusion, plots as images |
| Re-use the result numbers | **Results → Excel (.xlsx)** | One worksheet per analysis, numbers stored at full precision and *displayed* like in the app |
| Paste results into a README, notebook or wiki | **Results → Markdown / HTML** | Pipe tables / a standalone web page |
| Hand over everything for a paper | **Bundle (.zip)** | Data, results (Word + Excel), every graph and figure, a slide deck and a README that lists how each file was made |

## What is native and what is a picture

| Export | Native / editable | Picture |
|---|---|---|
| Data → Excel | Everything. Numbers are numbers, categories are text; each sheet holds an Excel *table* (filter and sort arrows), bold frozen header | – |
| Data → CSV / TSV | Plain text. CSV has a UTF-8 byte-order mark so Excel shows µ, °, ± correctly. Several tables arrive as one zip | – |
| Results → Word | Headings, conclusion box, tables (header row repeats on page breaks, numbers right-aligned), footnotes, warnings | Diagnostic plots (PNG, 220 dpi) |
| Results → Excel | All numbers are real numbers with a number format that mirrors the app (`0.0312`, `<0.0001`, `1,500`, `25.6%`), so they can be used in formulas. An *Index* sheet links to every analysis | Diagnostic plots (PNG below the tables) |
| Graph → PowerPoint | Slide 2: native chart with the graph's colours, axis titles, chart title, legend, log axes and **custom error bars**; the numbers sit in the chart's embedded workbook. Speaker notes describe the graph (type, columns, what the error bars mean, n per group) | Slide 1: the graph exactly as drawn (PNG; the resolution is raised automatically when the picture is enlarged on the slide) |
| Graph → Excel | Sheets *Data* (the tidy plotted data), *Summary* (group, n, center, lower, upper), one sheet per computed curve (fit, bins, survival …), *Chart data* and *Chart* with a native Excel chart whose series and error bars reference *Chart data* | Only for graph types without a native equivalent: a picture on the *Chart* sheet |
| Figure → PowerPoint | Position and size of every panel, panel labels, title (text boxes), slide background. Image panels: the original picture with PowerPoint's own crop, the scale bar (a rectangle), its label and the caption (text boxes), the border; annotations as separate shapes (lines, rectangles, ovals, freeform arrowheads; an arrow is a group of a line and its head; text as text boxes); marker and lane labels as text boxes (rotated where needed) and ticks as lines. Text panels: one wrapping text box | Graph panels (PNG); SVG and PDF image panels (PNG of the visible part). Shapes cut by the crop are exported as freeform lines of their visible part |
| Figure → PDF / SVG | Graphs are vector; labels, title, captions, scale-bar labels, text annotations, marker and lane labels and text panels are text; scale bars, borders, arrows, lines, boxes and ellipses are vector shapes (annotations are clipped to the picture). SVG and PDF image panels stay vector in PDF | Raster image panels: embedded at their own pixels (PDF: at most 600 dpi; SVG: the stored image, cropped by a clip). A PDF image panel in SVG output: a 600-dpi PNG (at most 6000 px) |
| Figure → PNG / TIFF | – | Everything, at the chosen dpi; image panels are resampled (Lanczos when reduced, bicubic when enlarged); annotations are anti-aliased |
| Graph → SVG / PDF / EPS | Vector. With *editable text*, text is stored as text (SVG `<text>`, PDF TrueType fonts) instead of outlines | – |
| Graph → PNG / TIFF / JPG | – | Raster at the chosen dpi |

### Which graph types get a native chart

| Graph | Native chart |
|---|---|
| Bar graph (`column_bar`) | Column / bar chart of the means or medians, one colour per group, error bars |
| Grouped bar graph (`grouped_bar`) | Clustered or stacked columns: categories × subgroups, error bars |
| Interaction plot (`interaction_line`) | Line chart with markers and error bars |
| Frequency bar chart (`count_bar`) | Clustered, stacked or 100 % stacked columns of the counts / percentages |
| Waterfall plot (`waterfall`) | Column chart, one bar per subject, one series per colour group |
| XY graphs (`xy`, `xy_line`, `xy_regression`, `dose_response`, `bubble`) | Scatter chart: the points and/or the means with error bars, joined by lines if the graph joins them; fitted curves as smooth lines; log axes |
| Pie / donut (`pie`, `donut`) | Pie / doughnut chart |

All other graph types (box, violin, raincloud, histogram, density, survival,
heat map, forest, volcano, ROC, Bland–Altman …) and any graph that is **split
into panels** are exported as a picture plus their data sheets; Excel and
PowerPoint have no faithful native equivalent for them.

Not carried over into a native chart: individual data points drawn on top of
bars, significance brackets and stars, confidence bands around fitted curves,
bubble sizes, reference lines, annotations, and theme details such as tick
direction or a dark background. The picture slide / the image exports have all
of these.

To change error bars in PowerPoint or Excel: select them → *Format Error Bars*
→ *Custom* → *Specify Value*. In the Excel workbook simply edit the `+SD` /
`−SD` columns on the *Chart data* sheet.

## Data formats in detail

* **Excel (.xlsx)** – sheet names are shortened to Excel's 31 characters and
  made unique.
* **Prism (.pzfx)** – every numeric column becomes a Y column of a *Column*
  table; if the table has text columns, the first one becomes the row titles
  and the others are left out (Prism data tables hold numbers). Stacked data
  (one value column plus a grouping column) is exported as it is; unstack it
  first (*Transform → unstack*) if you want one Prism column per group.
  **This file is written from the published structure of the format (the same
  one the R package `pzfx` writes) and has not been tested against GraphPad
  Prism itself.** If Prism refuses the file, export CSV and paste.
* **SPSS (.sav) / Stata (.dta)** – variable names may only contain letters,
  digits and `_`, so `Dose (mg)` becomes `Dose_mg`; the original name is kept
  as the variable label. Categories are written as text (string variables), not
  as numeric codes with value labels.
* **R (.rds)** – a data frame with the original column names; nominal and
  ordinal columns are factors (ordered factors for ordinal) with their levels
  in the order shown in the app. Read it with `readRDS("file.rds")`. Needs R
  on the computer that runs Analysis UI.
* **Parquet** – needs the `pyarrow` package.
* **JSON** – the app's own table format (`{"name", "columns": [{"name",
  "type", "values", "levels"}]}`).
* .sav, .dta, .rds and Parquet hold exactly one table per file.

## The bundle

`README.txt` at the top of the zip lists every file, which graph engine drew
it and at what resolution, and anything that had to be skipped (a graph that
cannot be drawn does not stop the export; the reason is listed instead).

```
README.txt
data/Data.xlsx                (or one CSV per table)
results/Results.docx, Results.xlsx
graphs/<graph name>.<png|pdf|svg|tiff|eps>
figures/<figure name>.<png|pdf|svg|tiff>
slides/Graphs.pptx            one slide per graph, one per figure
```

Multi-panel figures cannot be written as EPS; with EPS selected they are
included as vector PDF.

Figures with image and text panels are bundled like any other figure; a
figure that cannot be drawn (for example a broken image) is listed under
*Skipped* in the README with the reason.

## Limitations

* **Fonts.** Editable text in SVG / PDF, Word, PowerPoint and Excel refers to
  fonts by name. If the font is not installed on the computer that opens the
  file, the program substitutes another one and labels may shift slightly.
  Export with outlined text (editable text off) or as PNG/TIFF when the look
  must not change.
* **EPS** cannot store transparency: translucent points and bands are drawn
  opaque. Prefer PDF unless the journal insists on EPS.
* **Interactive (Plotly) graphs** need the optional `kaleido` package and a
  Chrome-family browser on the computer (Chrome, Edge, Chromium, Brave) for any
  static export; without them the export explains what to install. The desktop
  application includes `kaleido` and uses an installed browser
  (`AUI_BROWSER_PATH` chooses a specific one).
* **PowerPoint / Word / vector figure PDF** need the optional Office packages:
  `pip install "analysis-ui[office]"` (python-pptx, python-docx, pypdf,
  cairosvg). Without `pypdf`, figure PDFs fall back to an embedded image.
* The native charts were verified by re-reading the files and by opening them
  in LibreOffice; they follow the Office Open XML chart schema but were not
  opened in Microsoft Office during development.
* Word tables longer than 1,000 rows are truncated with a note; the Excel
  export always holds the complete table.

## For developers: the endpoints

All are `POST` with a JSON body and answer with the file (`Content-Disposition:
attachment; filename="…"`), or HTTP 400 `{"status": "error", "message"}`.
Logic: `backend/analysis_ui/exports.py`; routes: `backend/analysis_ui/export_api.py`.

| Endpoint | Body | `format` |
|---|---|---|
| `/api/export/data` | `{tables: [{name, columns}], format, name?}` | `xlsx` `csv` `tsv` `pzfx` `sav` `dta` `rds` `parquet` `json` |
| `/api/export/results` | `{title, items: [{name, subtitle?, results: {elements, warnings}}], format, name?}` | `docx` `xlsx` `md` `html` |
| `/api/export/graph` | `{graph, data, format, dpi?, name?, options?: {slide: "16:9" \| "4:3", native_chart: true}}` | `pptx` `xlsx` |
| `/api/export/layout` | `{layout, format, dpi?, name?, options?: {slide: "figure" \| "16:9" \| "4:3"}}` | `pptx` |
| `/api/export/bundle` | `{name, tables, results: [{name, subtitle?, results}], graphs: [{name, graph, data}], layouts: [{name, layout}], options: {image_format, dpi, data_format, editable_text, slide, include: {pptx, docx}}}` | – (zip) |

Image files stay on `/api/graphs/export` and `/api/layouts/export`
(`svg`, `png`, `pdf`, `tiff`, `jpg`, and `eps` for single graphs).

### Figure layouts with images and text

A layout may also carry `elements`: free text boxes, icons of the built-in
library, arrows, shapes and small images drawn above all panels. They are
exported in every format — vector shapes and real text (in the chosen font)
in SVG and PDF, pixels in PNG/TIFF, and separate objects in PowerPoint
(editable text boxes, native lines and shapes, icons as pictures that carry
their SVG drawing). The list is described at the top of
`backend/analysis_ui/elements.py`; `GET /api/icons` lists the icons and
`GET /api/fonts` the font families.

A layout is `{panels, cols, width, panel_height, gap, labels, label_size,
title, background, transparent}` (inches and points). Each panel has a
`kind`, default `"graph"`, so existing payloads are unchanged:

```jsonc
{"kind": "graph", "graph": {...}, "data": {"columns": [...]}, "cell": {...}}
{"kind": "image", "cell": {...}, "label_color": "#FFFFFF",        // optional; default: automatic
 "image": {"src": "data:image/png;base64,…",                      // PNG, JPEG, GIF, WebP, TIFF, BMP, SVG or PDF
           "px_width": 2048, "px_height": 1536,                   // optional reference size for crop + calibration
           "fit": "contain", "zoom": 1, "offset_x": 0, "offset_y": 0,
           "border": false, "border_color": "#000000", "border_width": 0.75, "background": "none",
           "scale_bar": {"length": 50, "unit": "µm", "pixels_per_unit": 3.2, "position": "bottom-right",
                         "color": "#FFFFFF", "thickness": 2, "label": true, "label_size": 7},
           "caption": {"text": "DAPI", "position": "bottom-left", "color": "#FFFFFF", "size": 8, "bold": true},
           "annotations": [                                       // on the picture, clipped to it; at most 200
             {"kind": "arrow", "x": 0.2, "y": 0.3, "x2": 0.4, "y2": 0.5, "color": "#FFFFFF", "width": 1.5},   // tip at (x2, y2); "size": head length, pt
             {"kind": "arrowhead", "x": 0.2, "y": 0.3, "x2": 0.4, "y2": 0.5, "color": "#FFFFFF", "size": 8}, // only the tip, aimed away from (x, y)
             {"kind": "line", "x": 0.1, "y": 0.9, "x2": 0.9, "y2": 0.9, "color": "#FFFFFF", "width": 1},
             {"kind": "rect", "x": 0.1, "y": 0.1, "x2": 0.3, "y2": 0.4, "color": "#FFE600", "width": 1},     // outline; also "ellipse"
             {"kind": "text", "x": 0.5, "y": 0.2, "text": "nucleus", "size": 8, "color": "#FFFFFF", "bold": true, "align": "center"}],
           "markers": {"side": "left", "labels": [{"text": "250", "y": 0.08}, {"text": "150", "y": 0.21}],
                       "unit": "kDa", "size": 7, "color": "#111111", "tick": true},
           "lanes": {"labels": ["Ctrl", "KO", "Rescue"], "left": 0.05, "right": 0.95, "rotation": 0,        // 0, 45 or 90
                     "size": 7, "color": "#111111"}}}
{"kind": "text", "cell": {...},
 "text": {"title": "Key", "body": "Bars: mean ± SD.", "size": 8, "title_size": 9,
          "align": "left", "valign": "top", "color": "#111111", "background": "none"}}
{"kind": "blank", "cell": {...}}
```

`cell` is `{col, row, colspan, rowspan}`; `label: true|false` on any panel
overrides whether it gets a letter. Errors name the panel
(`Panel 2: the scale bar … is wider than the visible part of the image`).

**Coordinates on images.** `x`, `y`, `x2`, `y2` of annotations, `y` of marker
labels and `left` / `right` of the lanes are **fractions of the whole image**
(0, 0 = its top-left corner; 1, 1 = its bottom-right corner) — not of the
panel and not of the visible crop. They therefore stay on the same feature
when the panel is resized, the fit changes or the image is cropped or zoomed,
and the preview and every export use the same mapping. Annotations are
clipped to the picture's frame (one wholly outside the visible part is
skipped); marker and lane labels whose band or lane is cropped away are left
out. `width` and `size` are points on the page. A text annotation is anchored
at the middle of its height. Marker labels (a column left or right of the
picture, each centred on its `y`, with an optional 4-pt tick) and lane labels
(a row above it, centred on `n` equal lanes between `left` and `right`) are
drawn outside the picture inside the panel's cell: the picture is fitted into
what is left. Layouts without these keys render exactly as before.

**PDF as an image.** `src` may be `data:application/pdf;base64,…` with
`"page": 1` (default). The page (crop box and rotation applied) is merged as
vector artwork into PDF output with the same crop as any image; SVG, PNG,
TIFF and PowerPoint get pixels (pdfium; transparent page; SVG: 600 dpi at the
panel size, at most 6000 px). `/api/layouts/image` returns a single-page PDF
as `src` plus a PNG `preview` of the same aspect ratio, so the preview copy
lays out identically. Needs `pypdf` and `pypdfium2` (both in the `office`
extra); encrypted (password needed to open) and unreadable PDFs give a 400
with the reason. If an unusual PDF cannot be merged, that panel alone falls
back to a 600-dpi picture inside the PDF.

`figures.replace_image(image, imported)` (Python) swaps the file of an image
panel and keeps fit, crop, border, scale bar, caption, annotations and
labels; it returns the new `image` object and notes (different shape,
calibration to check or read from the new file).

| Endpoint | Body | Returns |
|---|---|---|
| `/api/layouts/render` | `{layout}` | `{status, svg}` |
| `/api/layouts/export` | `{layout, format, dpi}` | the file (`svg` `png` `pdf` `tiff` `jpg`); 400 + `{status: "error", message}` on a bad panel |
| `/api/layouts/image` | multipart `file`, optional `page` (PDF, from 1) | `{status, image: {src, preview, width, height, original_width, original_height, downscaled, vector, calibration, notes}}` — the file normalised for a project (≤ 4000 px, PNG/JPEG/SVG; a PDF: one page as PDF, plus `pdf`, `page`, `pages`) |
| `/api/layouts/check` | `{layout, min_pt?: 5, min_dpi?: 300, max_height_mm?: 247}` | `{status, report: {width_mm, height_mm, smallest_text_pt, panels: [...], findings: [{level, code, text, panels}]}}` |

## Excluded values

Values you excluded in a data table are handled per format:

- **Excel**: the value is kept in its cell, grey and struck through, with a cell note saying it was excluded.
- **Prism (.pzfx)**: the value is written with Prism's own excluded marker.
- **CSV, TSV, SPSS, Stata, R, Parquet, JSON**: the cell is empty, so other programs do not silently include the value.
- **Graph exports**: the Excel workbook of a graph lists them on an "Excluded" sheet when *Show excluded values* is on, and the notes say how many were left out.
