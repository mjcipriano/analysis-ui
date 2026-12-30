# Agent actions

The project (tables, analyses, graphs, layouts) lives in the browser. Anything
that drives the app — the built-in AI assistant and the MCP server — does so
through one small vocabulary of *actions* executed by the open app
(`frontend/src/agent.ts`).

External callers reach them through the bridge:

```
POST /api/agent/call   {"action": "add_graph", "args": {...}, "timeout": 60}
  -> {"status": "ok", "result": {...}}
  -> {"status": "error", "code": "no_app" | "timeout" | "action_failed", "message": "..."}
GET  /api/agent/status -> {"connected": <number of open app windows>}
```

`no_app` means no browser tab has the app open. Tables and items can be
referred to by id **or** by name (case-insensitive) everywhere.

| action | args | result |
|---|---|---|
| `get_state` | – | `{project, tables: [{id, name, rows, columns: [{name, type, levels?}]}], analyses: [{id, name, analysis, table, status, message?}], graphs: [{id, name, graph_type, engine, table, status, message?}], layouts: [{id, name, graphs}], styles: [{id, label, builtin}], default_style, selection}` |
| `get_table` | `table`, `max_rows` (default 50) | `{id, name, total_rows, columns: [{name, type}], rows: [[cell, …], …]}`; a table with a kind also has `kind, entry?, paired?, row_factor?, column_factor?, y_title?, data_sets?, analysis_columns` |
| `create_table` | `name`, `columns?: [{name, type?, values: […], set?, role?, subgroup?}]`, `kind?`, `entry?`, `paired?`, `row_factor?`, `column_factor?`, `y_title?`, `data_sets?`, `replicates?` | `{id, name, kind?, entry?}` (see *Table kinds*) |
| `import_text` | `text` (CSV / TSV), `name?` | `{tables: [{id, name}]}` |
| `load_sample` | `sample` (id from `GET /api/samples`) | `{tables: [{id, name}]}` |
| `update_table` | `table`, any of: `name`, `rename: {old: new}`, `types: {column: "continuous" \| "nominal" \| "ordinal"}`, `delete_columns: […]`, `add_columns: [{name, type?, values}]`, `set_cells: [{column, row, value}]` (row is 0-based) | `{id, name, rows, columns}` |
| `delete_table` | `table` | `{deleted}` |
| `add_analysis` | `table`, `analysis` (id), `options?` (partial; the rest is auto-filled), `name?` | item result (below) |
| `add_graph` | `table`, `graph_type` (id), `options?`, `engine?` (`matplotlib` \| `ggplot2`), `style?` (style id), `name?` | item result |
| `set_options` | `item`, `options` (partial patch), `engine?`, `name?` | item result |
| `get_item` | `item` | item result plus `options` |
| `exclude_values` | `table`, `cells: [{column, row}]` (0-based rows), `include?` | `{table, changed, excluded: [{column, row, value}]}` |
| `graph_from_analysis` | `item` (an analysis) | the new graph, as `add_graph`, plus `note` |
| `create_schematic` | `width_mm?`, `height_mm?`, `name?`, `background?`, `template?` (`timeline` \| `animal_study` \| `cell_assay` \| `signalling` \| `bispecific`) | `{id, name, width_mm, height_mm, page: {width: 1, height}}` |
| `search_icons` | `query`, `category?`, `limit?` | `{total, categories, icons: [{id, name, category, colors, height_per_width}]}` |
| `get_figure` | `layout` | `{id, name, width_in, panels: [{number, label, kind, name?}], page: {width: 1, height}, elements: [{index, id, …}]}` |
| `add_figure_elements` | `layout`, `elements: [{kind: "text"\|"icon"\|"shape", id?, …}]`; lines take `from?` / `to?` (`{element: id, side?}` or `{panel: letter, side?}`) and `gap?`; `shape: "path"` takes `points`, `smooth?`, `closed?` | as `get_figure`, plus `added`, `first_index` |
| `update_figure_elements` | `layout`, `updates?: [{index, set}]`, `remove?: [index]` | as `get_figure` |
| `set_image_display` | `layout`, `image` (panel letter, name or element index), `settings?` (`black`, `white` in file units, `brightness`, `contrast`, `gamma`, `invert`, `grayscale`, `color`), `channels?: [{index, …}]`, `reset?` | `{image, bit_depth, channels?, applied}` |
| `delete_item` | `item` | `{deleted}` |
| `list_styles` | – | `{styles: [{id, label, description, builtin}], default_style}` |
| `apply_style` | `style` (id or label), `graphs?` (ids/names; default: every graph), `set_default?` (bool: also use for new graphs) | `{applied: n}` |
| `save_style` | `name`, `from_graph` | `{id, label}` |
| `create_layout` | `graphs` (ids/names), `template?` (see below), `cols?`, `name?`, `title?`, `width?`, `panel_height?`, `labels?` (`A` \| `a` \| `1` \| `none`) | `{id, name, status, message?}` |
| `update_layout` | `layout`, any of the `create_layout` fields | same |
| `get_graph_export` | `item` | `{graph: {type, engine, options}, columns: […]}` — POST as `{graph, data: {columns}, format, dpi}` to `/api/graphs/export` to get the image |
| `get_layout_export` | `layout` | `{layout: {...}}` — POST as `{layout, format, dpi}` to `/api/layouts/export`. Image, text and blank panels that the user added in the app are included (`kind: "image" \| "text" \| "blank"`, images as data URLs — this can be several MB) |
| `select` | `id` (table, item or layout) | `{selected}` |

**Table kinds.** `kind` is `column`, `grouped`, `xy`, `contingency`,
`survival`, `parts`, `variables` or `nested`; without it the table is general.
The columns of each: column – one per group (`paired: true` when a row is one
subject); grouped – row labels, then `Group – replicate 1`, …; xy – X, then
`Set – replicate 1`, …; contingency – row labels, then counts per outcome;
survival – time, then 1/0 codes per group; parts – category, value;
variables – one per variable; nested – `Group – Animal 1`, …. With `entry`
`mean_sd_n` or `mean_sem_n` (column, grouped, xy) the columns are
`Group – Mean`, `Group – SD` or `– SEM`, `Group – N`. `set`, `role` (`x`,
`title`, `y`, `mean`, `sd`, `sem`, `n`) and `subgroup` can say the same without
the header names. With `kind` and no `columns` an empty table is made.

For a table with a kind, `get_state` lists the columns that analyses and graphs
see (the *analysis view*, e.g. row factor, column factor and `Value` for a
grouped table); use those names in options. `add_analysis` and `add_graph` fill
them in from the kind, and refuse what cannot be computed from a table of
means. `update_table` addresses the table's own columns (`get_table`); a data
set name stands for its subcolumns in `rename` and `delete_columns`.

**Item result** (analyses and graphs): `{id, name, kind, status: "ok" | "error"
| "incomplete", message?, warnings?, results?}`. The action waits until the
analysis has run or the graph has been drawn. For analyses `results` is a
compact plain-text rendering of the result tables and conclusions; `incomplete`
means required columns are still missing (`message` lists them).

Layout templates: `grid` (uniform; uses `cols`), `row` (all side by side),
`column` (stacked), `1+2` (one wide on top, two below), `2+1`, `1|2` (one tall
on the left, two stacked on the right), `2|1`, `1+3`, `3+1`, `hero+grid` (first
panel wide on top, the rest in a grid below).

`create_layout` and `update_layout` set the *graphs* of a figure. Image, text
and blank panels are added by the user in the app (there is no image upload in
the agent API); they keep their place in the panel order when `graphs` is
changed, and `panels` in the result still counts graphs only.

Option schemas for every analysis and graph type are in `GET /api/catalog`
(`analyses[].options`, `graphs[].options`); built-in styles are in
`catalog.stylesets`.
