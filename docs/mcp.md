# MCP server: let Claude drive Analysis UI

## Use it with your Claude account

You can let Claude work in Analysis UI with **your own Claude account** — no API key and no files to edit.
You chat in **Claude Desktop**, the Claude app for your computer; the tables, analyses and graphs Claude makes
appear in Analysis UI, where you can keep editing them.

1. Install [Claude Desktop](https://claude.com/download), sign in, and open it once.
2. In Analysis UI choose **File → Connect to Claude…** (also in the Assistant panel, in Help and in Ctrl+K).
3. Press **Add to Claude Desktop**.
4. **Quit Claude Desktop completely** and open it again. On Windows closing the window is not enough:
   right-click the Claude icon next to the clock and choose **Quit** (macOS: ⌘Q).
5. Ask Claude, for example:
   * “Open Analysis UI, load the Treatment groups example, compare the groups and make a graph of them.”
   * “Look at my table in Analysis UI, tell me which test fits these data, and run it.”
   * “Give all my graphs the same style, combine them into one figure and show it to me.”

The first time Claude uses one of the app's tools it asks you to allow it. If Analysis UI is closed, Claude can
open it (ask it to “open Analysis UI”). To disconnect, press **Remove** in the same panel and restart Claude
Desktop; the Windows uninstaller does this for you.

**Your data.** Whatever Claude reads from the app — table values, results, pictures of graphs — becomes part of
your conversation with Claude and is sent to Anthropic, under the settings of your account. Do not use it with
data you may not share that way.

The **Assistant** panel inside Analysis UI is a different thing: it talks to an AI service directly and still
needs an API key. A Claude account cannot be used to sign in there.

### What the button does

It adds one entry, `analysis-ui`, to Claude Desktop's settings file `claude_desktop_config.json`. Other entries
and settings are kept, the previous file is copied to `claude_desktop_config.backup-<date>-<time>.json` next to
it, and a file that is not valid JSON is not touched (the panel says what is wrong). The panel lists the files
it found:

| | File |
|---|---|
| Windows | `%APPDATA%\Claude\claude_desktop_config.json`. The packaged (MSIX / Microsoft Store) app may read a private copy under `%LOCALAPPDATA%\Packages\Claude_…\LocalCache\Roaming\Claude\` or a folder under `%LOCALAPPDATA%\Claude-Data\`; every one that exists is updated. |
| macOS | `~/Library/Application Support/Claude/claude_desktop_config.json` |
| Linux (Claude Desktop is in beta, Debian and Ubuntu) | `~/.config/Claude/claude_desktop_config.json` |

**If Claude does not show the tools** after a restart: in Claude Desktop, **Settings → Developer** shows the
server and its log (`mcp-server-analysis-ui.log`). Organization accounts can switch local servers or extensions
off; ask the person who manages yours.

### Other ways

* **Desktop extension.** *Other ways to connect → Download analysis-ui.mcpb* saves a
  [desktop extension](https://claude.com/docs/connectors/building/mcpb) for this installation; drag it onto the
  Extensions page in Claude Desktop's settings, or double-click it. It contains no program, only the location of
  the one installed here, so it works on this computer only; download it again if you move the app. Use either
  the extension or the button, not both (you would get every tool twice).
* **Claude Code.** Run once in a terminal (the panel shows the exact line for your installation):

  ```bash
  claude mcp add analysis-ui --scope user -- "C:\Users\you\AppData\Local\Programs\Analysis UI\analysis-ui-mcp.exe"
  ```

  On macOS the program is `"/Applications/Analysis UI.app/Contents/MacOS/analysis-ui-mcp"`; with the Linux
  AppImage use `/path/to/AnalysisUI-…AppImage --mcp`.

The rest of this page is the technical reference.

## About the server

Analysis UI ships a [Model Context Protocol](https://modelcontextprotocol.io)
server, `analysis-ui-mcp`. With it an MCP client — Claude Desktop, Claude Code
or any other — can start the app, load data into it, run analyses, create and
restyle graphs, build multi-panel figures, **look at the graphs** (they come
back as images) and export them. Everything it does appears live in the app
window, where you can keep editing by hand.

```
Claude ──MCP (stdio)──> analysis-ui-mcp ──HTTP──> Analysis UI server ──> the open app window
```

* Catalog tools and the two "headless" tools talk to the server's HTTP API
  directly.
* App-control tools are relayed to the open browser window through the agent
  bridge (`POST /api/agent/call`; the action vocabulary is in
  [agent-actions.md](agent-actions.md)). The project lives in the browser, so
  these tools need the app window to be open.

## Install

The [desktop application](desktop.md) includes the server (`analysis-ui-mcp`, next to the application): use
[Connect to Claude](#use-it-with-your-claude-account). From source or with pip:

```bash
pip install -e "backend[mcp]"          # adds the `mcp` Python SDK (1.x or 2.x)
```

This provides the `analysis-ui-mcp` command next to `analysis-ui` (in a
virtualenv: `backend/.venv/bin/analysis-ui-mcp`). You do not have to start
Analysis UI yourself — the `start_app` tool does it. The **Connect to Claude**
panel works here too and writes the command for this Python environment.

## Configure by hand

### Claude Code

```bash
claude mcp add analysis-ui -- /path/to/analysis-ui/backend/.venv/bin/analysis-ui-mcp
```

or, shared with everyone who works in a project, a `.mcp.json` at its root:

```json
{
  "mcpServers": {
    "analysis-ui": {
      "command": "/path/to/analysis-ui/backend/.venv/bin/analysis-ui-mcp",
      "env": { "AUI_URL": "http://127.0.0.1:8765" }
    }
  }
}
```

### Claude Desktop

Settings → Developer → Edit Config (`claude_desktop_config.json`), then restart
Claude Desktop:

```json
{
  "mcpServers": {
    "analysis-ui": {
      "command": "/path/to/analysis-ui/backend/.venv/bin/analysis-ui-mcp"
    }
  }
}
```

On Windows the command is `C:\\path\\to\\analysis-ui\\backend\\.venv\\Scripts\\analysis-ui-mcp.exe`.
Without the console script, use the interpreter directly:
`"command": "/path/to/python", "args": ["-m", "analysis_ui.mcp_server"]`.

### Environment variables

| variable | default | meaning |
|---|---|---|
| `AUI_URL` | – | Address of the Analysis UI server. Without it the running desktop application is found through its lock file (`instance.json` in its [data folder](desktop.md#where-your-data-lives)), else `http://127.0.0.1:8765`. `start_app` starts something on that port when the address is local and nothing answers there. |
| `AUI_DATA_DIR` | per user | The desktop application's data folder, when it was moved. |
| `AUI_MCP_APP` | – | `desktop`: `start_app` opens `analysis-ui-desktop` (a window) instead of a server and a browser. Automatic for the installed application. |
| `AUI_MCP_NO_BROWSER` | – | Set to any value to stop `start_app` from opening a browser (you open the URL yourself). |

## Tools

**App lifecycle**

| tool | what it does |
|---|---|
| `start_app(open_browser=true)` | Open the desktop application (or bring its window back), or with pip start the server and open the browser; report URL, engines (Python, R version) and whether a window is connected. |
| `app_status()` | The same report without starting anything. |

**Catalog** (no app window needed)

| tool | what it does |
|---|---|
| `list_analyses(search="", category="")` | Every analysis: id, name, engine, one-line description. |
| `describe_analysis(analysis)` | The options of one analysis: name, label, type, default, choices, required, when used. |
| `list_graph_types(search="")` | Every graph type: id, name, description. |
| `describe_graph_type(graph_type, include_shared=false)` | The options of one graph type; the look-and-feel options shared by all graphs are summarised unless `include_shared`. |
| `list_samples()` | Bundled example datasets. |
| `list_styles()` | Built-in styles (theme sets) and, with a window connected, the styles you saved. |

**App control** (the app window must be open; tables and items are addressed by id or name)

| tool | what it does |
|---|---|
| `get_state()` | Tables with their columns, analyses, graphs, layouts, styles, selection. |
| `get_table(table, max_rows=50)` | Columns and first rows of a table, its kind and the columns analyses see. |
| `create_table(name, columns?, kind?, entry?, …)` | New table from values: `[{"name", "type"?, "values"}]`. `kind` (column, grouped, xy, contingency, survival, parts, variables, nested) gives it a layout; `entry` (`mean_sd_n`, `mean_sem_n`) takes summaries. Also `paired`, `row_factor`, `column_factor`, `y_title`, `data_sets`, `replicates`. See [Table types](user-guide.md#3-table-types) and [agent actions](agent-actions.md). |
| `import_text(text, name="")` | New table from CSV / TSV text. |
| `import_file(path, name="")` | Import a local CSV, TSV, Excel, SPSS, Stata, SAS, R, JSON or Parquet file (one table per sheet). |
| `load_sample(sample)` | Load a bundled example dataset. |
| `update_table(table, …)` | Rename, retype, add / delete columns, set cells. |
| `delete_table(table)` | Delete a table and what depends on it. |
| `add_analysis(table, analysis, options?, name?)` | Run an analysis; returns status and the results as text. |
| `add_graph(table, graph_type, options?, engine?, style?, name?)` | Create a graph (matplotlib or ggplot2). |
| `set_options(item, options?, engine?, name?)` | Patch the options of an analysis or graph (titles, colours, axes, error bars, …). |
| `get_item(item)` | Status, options and (for analyses) results of one item. |
| `exclude_values(table, cells, include)` | Leave values out of analyses and graphs without deleting them, or put them back. |
| `graph_from_analysis(item)` | Create the graph that matches an analysis, with the same test for its brackets. |
| `create_schematic(width_mm, height_mm, name, background, template)` | Create a canvas to draw a schematic on, empty or from a template. |
| `search_icons(query, category, limit)` | Search the built-in biology icon library for icon ids. |
| `get_figure(layout)` | Page size in element units and the free elements of a figure. |
| `add_figure_elements(layout, elements)` | Draw on a figure: free text, icons, arrows (attached to objects), shapes, own polygons and curves. |
| `update_figure_elements(layout, updates, remove)` | Change or remove free elements by index. |
| `set_image_display(layout, image, settings, channels, reset)` | Brightness, levels and colour of a microscopy or blot image (the file is not changed). |
| `delete_item(item)` | Delete an analysis or graph. |
| `apply_style(style, graphs?, set_default=false)` | Give some or all graphs the same look. |
| `save_style(name, from_graph)` | Save a graph's look as a reusable style. |
| `create_layout(graphs, template?, name?, title?, width?, panel_height?, labels?, cols?)` | Multi-panel figure: `grid`, `row`, `column`, `1+2`, `2+1`, `1\|2`, `2\|1`, `1+3`, `3+1`, `hero+grid`. |
| `update_layout(layout, …)` | Change a layout. |
| `select(id)` | Show a table, item or layout in the app window. |

**Images and export** (app window needed)

| tool | what it does |
|---|---|
| `get_graph_image(item, dpi=110)` | The graph as a PNG image Claude can look at. |
| `get_layout_image(layout, dpi=90)` | The whole multi-panel figure as a PNG image. |
| `export_graph(item, path, format="png", dpi=300, editable_text=false)` | Save a graph as PNG, SVG, PDF, TIFF or JPG. |
| `export_layout(layout, path, format="png", dpi=300)` | Save a layout. |

**Headless** (no app window needed; nothing is added to the project)

| tool | what it does |
|---|---|
| `run_analysis_on_data(analysis, columns, options?)` | Run an analysis on data passed in the call; results as text. |
| `render_graph_from_data(graph_type, columns, options?, engine="matplotlib", dpi=110)` | Draw a graph from data passed in the call; returns a PNG image. |
| `read_plate(path="", text="")` | What a plate-reader export contains: format, reads, value ranges. |
| `analyze_plate(layout, path or text, blank, normalise, …, create?)` | Blank subtraction, normalisation, replicate statistics and Z′ for a plate layout; optionally creates dose-response, standard-curve, summary, well or plate-shaped tables. |

Failures come back as plain sentences rather than protocol errors: "Analysis UI
is not running … call start_app", "No Analysis UI window is open … open
http://127.0.0.1:8765", or the app's own message ("There is no column called
…"). Long outputs are truncated with a note.

## Example

> **You:** Load `~/data/trial.xlsx`, compare the three arms and make me a
> publication-style figure.

A typical tool sequence:

1. `start_app()` → "Analysis UI is running at http://127.0.0.1:8765 … 1 app window connected"
2. `import_file("~/data/trial.xlsx")` → "Created table “Trial” (id t1): 45 rows × 3 columns — Placebo [continuous], Low dose [continuous], High dose [continuous]"
3. `list_analyses(search="anova")`, `describe_analysis("anova_oneway")`
4. `add_analysis("Trial", "anova_oneway", {"columns": ["Placebo", "Low dose", "High dose"]})` → ANOVA table, multiple comparisons and a summary sentence
5. `describe_graph_type("column_scatter")`, then `add_graph("Trial", "column_scatter", {"columns": [...], "y_label": "Response (%)"})`
6. `get_graph_image("Scatter dot plot")` → Claude sees the graph, then `set_options(...)` to adjust it
7. `apply_style("nature")`, `create_layout(["Scatter dot plot", "Bar graph"], template="row")`, `get_layout_image("Figure 1")`
8. `export_layout("Figure 1", "~/figures/figure1.pdf", format="pdf")`

Everything stays editable in the app afterwards.

## Limitations

* **The app window must be open** for app-control, image and export tools — the
  project lives in the browser tab. If several windows are open the most
  recently opened one is used. In a remote or headless environment `start_app`
  cannot open a browser; open the URL yourself. A tab the browser has put to
  sleep in the background may answer slowly.
* **Local, single user.** The server has no authentication; keep it on
  `127.0.0.1`. Programs running on your computer can use it. Web pages cannot:
  the API refuses requests that a browser sends for any page but the app's own
  (see [Who can call the server](#who-can-call-the-server)). `start_app` only
  starts servers on local addresses.
* `import_file`, `export_graph` and `export_layout` read and write files on the
  machine the MCP server runs on.
* The headless tools do not auto-fill options: pass the required column
  options (see `describe_analysis` / `describe_graph_type`).
* R analyses and the ggplot2 engine need R (`start_app` / `app_status` report
  whether it was found).
* The server started by `start_app` keeps running after the MCP client exits;
  stop it from the terminal or leave it for the next session.

## Who can call the server

The API has no sign-in. Your web browser runs on the same computer, so without
further checks any web site you visit could send requests to it. It therefore
refuses (HTTP 403), for everything under `/api/`:

* requests whose `Origin` is not the address the app itself was loaded from (or
  that the browser marks as coming from another site);
* on the loopback interface, requests addressed to a host name other than
  `localhost`, `127.0.0.1` or `::1` (this stops a web site that points its own
  domain name at your computer).

Programs that are not browsers (this MCP server, scripts, curl) send no
`Origin` and are not affected. The endpoints behind *Connect to Claude*, which
write into your home folder, additionally accept changes only from the app's
own page on the same computer.

| variable | meaning |
|---|---|
| `AUI_ALLOWED_HOSTS` | Further host names for a server behind a reverse proxy or a forwarded port (comma separated; `*` accepts any). |
| `AUI_ALLOWED_ORIGINS` | Other web apps (e.g. `http://localhost:3000`) that may call the API from a browser. |

A server opened to a network (`--host 0.0.0.0`, Docker) is open to everyone who
can reach it, as before; put it behind something that signs users in.
