# Desktop application

Analysis UI can be installed like any other program: download one file, start it, and it opens in its own
window. No Docker, no Python, nothing to configure. The downloads are attached to every
[release](https://github.com/mjcipriano/analysis-ui/releases/latest).

## Which file?

| Your computer | Download | What is inside |
|---|---|---|
| Windows 10 / 11 (64-bit) | `AnalysisUI-<version>-Windows-Full-Setup.exe` | **Everything**, including R and all R packages the app uses. Recommended. |
| Windows, smaller download | `AnalysisUI-<version>-Windows-Lite-Setup.exe` | The app without R and without UMAP. Uses an R that is already installed, otherwise the R-only features are switched off (see [below](#r-features)). |
| Windows, no installation | `AnalysisUI-<version>-Windows-Lite-Portable.zip` | The Lite app as a folder: unzip anywhere, start `analysis-ui.exe`. |
| macOS, Apple Silicon (M1 and later) | `AnalysisUI-<version>-macOS-arm64.dmg` | The app with UMAP, without R. Uses an R that is installed. |
| Linux x86-64 | `AnalysisUI-<version>-Linux-x86_64.AppImage` (or the `.tar.gz` of the same folder) | The app with UMAP, without R. Uses an R that is installed. |

What works in which build:

| | Windows Full | Windows Lite | macOS | Linux |
|---|---|---|---|---|
| Data, Python analyses, matplotlib and interactive graphs, figures, icons, all exports | ✓ | ✓ | ✓ | ✓ |
| R analyses (ANOVA family, mixed models, regression models …) and ggplot2 graphs | ✓ built in | with your own R | with your own R | with your own R |
| UMAP (t-SNE works everywhere) | ✓ | – | ✓ | ✓ |
| Static export (PNG, PDF …) of *interactive* (Plotly) graphs | ✓ | ✓ | ✓ | ✓ |
| Window of its own | ✓ | ✓ | ✓ | opens in your browser, see [Linux](#linux) |

There is no Intel Mac build at present; on an Intel Mac use `pip` (see the README).

## First start

The installers are not signed with a paid developer certificate, so Windows and macOS ask once whether you
really want to run them.

### Windows

1. Run the `…-Setup.exe`. Windows SmartScreen may show **“Windows protected your PC”**: click **More info**,
   then **Run anyway**.
2. The installer needs no administrator rights: it installs for the current user (you can choose “for all
   users” in the first dialog). It adds a Start-menu entry, optionally a desktop icon, and an uninstaller
   (*Settings → Apps*).
3. Start **Analysis UI** from the Start menu.

The window uses the Microsoft Edge WebView2 component that is part of Windows 11 and of every up-to-date
Windows 10. Where it is missing, the app opens in your default browser instead and shows a small window with
**Open in browser** and **Quit** (install the
[WebView2 runtime](https://developer.microsoft.com/microsoft-edge/webview2/) to get the app's own window).

`analysis-ui-console.exe` in the installation folder is the same program with a console window: use it to see
messages when something does not start, or for the commands below.

### macOS

1. Open the `.dmg` and drag **Analysis UI** to **Applications**.
2. The first time, **right-click** (or Control-click) the app and choose **Open**, then **Open** again in the
   dialog. (A double-click only says that the app “cannot be opened because the developer cannot be
   verified”.) On macOS 15 and later: try to open it once, then go to *System Settings → Privacy & Security*,
   scroll down and click **Open Anyway**.
3. If macOS says the app “is damaged and can’t be opened”, the download was quarantined; remove the mark in
   Terminal: `xattr -dr com.apple.quarantine "/Applications/Analysis UI.app"`.

### Linux

```bash
chmod +x AnalysisUI-*-Linux-x86_64.AppImage
./AnalysisUI-*-Linux-x86_64.AppImage
```

A native window on Linux would need GTK/WebKit or Qt, which cannot sensibly be put into the package, so the
Linux build shows the app **in your default browser**. Started from a file manager or menu, a small launcher
window (**Open in browser** / **Quit**) keeps it running; started from a terminal, it runs until you press
Ctrl+C. Without FUSE (some containers) add `--appimage-extract-and-run`, or use the `.tar.gz`: unpack it and
start `analysis-ui` in the folder.

## Using it

* **One instance.** Starting the application again while it runs brings the running one to the front (and
  opens the file you started it with) instead of starting a second copy.
* **Opening files.** `analysis-ui --open project.aui.json` (or just the file name) opens a project or a data
  file. On Windows the installer associates `.aui` files with the app. Projects are saved as
  `<name>.aui.json`; Windows and macOS decide by the last part of the name (`.json`), which usually belongs
  to another program, so the app only adds itself to the **Open with** list for `.json` files. Drag-and-drop
  onto the window and **File → Open** work everywhere.
* **Saving and exporting.** In the app's own window every export and *Save project* opens the system's
  **Save as** dialog. In the browser the file goes to your downloads folder as usual.
* **Closing the window quits the app** and stops its R processes.
* **Zoom.** **Ctrl+0** (macOS: ⌘0) returns to actual size; **Ctrl+plus** and **Ctrl+minus** (and Ctrl with the
  mouse wheel) zoom in and out. Whenever the window is zoomed, a small control at the bottom left shows the
  percentage with **−**, **+** and **Actual size**; the same entries are in the **File** menu. Pinch zoom (touch
  screen gestures) is switched off in the Windows window. When the app runs in a browser (Linux), use the
  browser's own zoom (the same keys).
* **Alt and F10.** In the Windows window a tap of one of these does not open the window's system menu
  (Alt+F4 and other combinations work as usual).

## Use it with your Claude account

With [Claude Desktop](https://claude.com/download) signed in to your Claude account, Claude can work in this app
for you — no API key, no files to edit:

1. **File → Connect to Claude… → Add to Claude Desktop.**
2. Quit Claude Desktop completely (Windows: its icon next to the clock → **Quit**) and open it again.
3. Ask, for example: “Open Analysis UI, load the Treatment groups example, compare the groups and make a graph.”

Claude works in the app's window, so you see everything it does; when the app is closed Claude can open it. What
Claude reads from your tables and graphs is sent to Anthropic as part of the conversation. Details, the other
ways to connect (desktop extension, Claude Code) and troubleshooting:
[MCP server → Use it with your Claude account](mcp.md#use-it-with-your-claude-account).

The connection starts the program `analysis-ui-mcp` in the installation folder. Install or unpack the app before
connecting (on macOS: in **Applications**), connect again if you move it, and quit Claude Desktop before
installing an update.

## Where your data lives

The app runs entirely on your computer and listens on `127.0.0.1` only (normally port 18765), so other
computers cannot reach it.

| | Folder |
|---|---|
| Windows | `%LOCALAPPDATA%\AnalysisUI` |
| macOS | `~/Library/Application Support/Analysis UI` |
| Linux | `~/.local/share/analysis-ui` (or `$XDG_DATA_HOME/analysis-ui`) |

It holds the profile of the app's window (`webview/`: the auto-saved session, recent projects, your style
library and settings), a log (`logs/analysis-ui.log`) and caches. Uninstalling the app does not delete this
folder; delete it yourself to start from scratch. Set `AUI_DATA_DIR` to use another folder.

The auto-saved session belongs to the address the app runs at. If port 18765 is taken by another program the
app uses the next free port, and the session of the usual port is not shown until that port is free again —
your project files (`.aui.json`) are never affected. When the app runs in a browser (Linux, or Windows
without WebView2) the session is kept by that browser.

## R features

Analyses and graphs that use R are found in this order:

1. the `AUI_RSCRIPT` setting (full path of `Rscript`), if you set it;
2. the R **inside the application** (`R\` in the installation folder — the Full Windows installer). It only
   uses its own package library: an R of your own and its library are neither needed nor changed;
3. `Rscript` on the `PATH`;
4. the usual installation folders: on Windows the registry and `C:\Program Files\R\R-x.y.z` (newest first),
   on macOS `/Library/Frameworks/R.framework` and Homebrew (`/opt/homebrew/bin`, `/usr/local/bin`), on Linux
   `/usr/bin` and `/usr/local/bin`.

Without R the app works, the **R** indicator in the title bar is grey, and R analyses say that R is missing.

**To add the R features to a Lite installation:**

1. Install R from <https://cran.r-project.org> (Windows and macOS: the standard installer; Linux: your
   package manager).
2. Install the R packages the app uses — once:
   * Windows: Start menu → **Install R packages for Analysis UI** (or run
     `analysis-ui-console.exe --install-r-packages` in the installation folder);
   * macOS: `"/Applications/Analysis UI.app/Contents/MacOS/analysis-ui" --install-r-packages` in Terminal;
   * Linux: `./AnalysisUI-*.AppImage --install-r-packages`.

   This runs the list in `install_r_packages.R` with your R and installs into your personal R library. On
   Linux, compiling the packages needs the usual build tools; the distribution's `r-cran-*` packages are a
   faster way (see the `apt-get` line in the [Dockerfile](../Dockerfile)).
3. Restart Analysis UI.

On Windows the simplest way is to install the **Full** installer over the Lite one.

## Exporting interactive graphs

The app window draws the static copy (PNG, PDF, SVG …) of an interactive (Plotly) graph itself, for exports
and for figure layouts, so no separate browser is needed. Only when no window is open (the self-test, scripts)
does the app start an installed Chrome-family browser for it; `AUI_BROWSER_PATH` chooses a specific one. That
step has a time limit (`AUI_EXPORT_TIMEOUT`, 45 seconds) and ends in an error rather than waiting.

## Fonts

Inter, IBM Plex (Sans, Serif, Mono), Montserrat and Liberation (Sans, Serif, Mono — metric-compatible with
Arial, Times New Roman and Courier New) ship with the app, so themes that name them look the same on every
computer. Other fonts in the font list are the ones installed on your system.

## Sizes

Measured for version 0.8.1 on Linux; the Windows and macOS builds contain the same Python packages and
should be of similar size (the R part of the Full installer is an estimate until the first build).

| | Installed | Download |
|---|---|---|
| Lite (no UMAP, no R) | 460 MB | 170 MB (AppImage), 185 MB (.tar.gz) |
| With UMAP (macOS, Linux; Windows Full without its R) | 640 MB | 230 MB (AppImage), 250 MB (.tar.gz) |
| R with its packages (Windows Full only, in addition) | about 300–400 MB | about 100–150 MB |

The MCP server for Claude adds about 10 MB installed (measured on Linux, version 0.10.0).

The scientific Python stack accounts for most of it (pyarrow 95 MB, SciPy 70 MB, the Python runtime, NumPy,
pandas, scikit-learn, matplotlib …); UMAP adds numba and LLVM (about 180 MB).

## Testing the window

Every Windows Full build installs its own setup program and drives the installed application's real window
(`tests/e2e/desktop_e2e.py`, see the [developer guide](developing.md#testing-the-desktop-application)). A release
is created as a draft and published only when that build succeeded.

`AUI_DEBUG_PORT=<port>` opens the Chrome DevTools protocol of the app's window (Windows) on that port of this
computer, which is how the test drives it. It is off unless the variable is set. Do not set it otherwise: any
program on the computer that can reach the port controls the app.

## Building the installers yourself

The builds are made by GitHub Actions (`.github/workflows/build-desktop.yml`): automatically when there is a
new version to release, or by hand under *Actions → Build desktop apps → Run workflow* (optionally with the tag of
a release to attach the files to). To build on your own machine:

```bash
(cd frontend && npm ci && npm run build)                         # the web app
python -m venv backend/.venv && . backend/.venv/bin/activate     # Windows: backend\.venv\Scripts\activate
pip install -e "./backend[office,export,desktop,embed]" pyinstaller   # leave out ",embed" for a build without UMAP
AUI_BUNDLE_UMAP=1 pyinstaller packaging/analysis-ui.spec --noconfirm  # -> dist/analysis-ui  (macOS: dist/Analysis UI.app)
dist/analysis-ui/analysis-ui --smoke-test                        # tests the frozen program, prints a JSON report
```

Then, per platform:

* **Linux:** `packaging/linux/build_appimage.sh dist/analysis-ui 0.8.1 artifacts` (needs `libcairo2` on the
  build machine; it is copied into the package).
* **macOS:** `brew install cairo`, build, then
  `packaging/macos/build_dmg.sh "dist/Analysis UI.app" 0.8.1 artifacts` (ad-hoc signature + `.dmg`).
* **Windows:** cairo comes from MSYS2 — `pacman -S mingw-w64-ucrt-x86_64-cairo`, then
  `python packaging\windows\collect_cairo.py C:\msys64\ucrt64\bin build\cairo` and set
  `AUI_CAIRO_DIR=build\cairo` before running PyInstaller. For the Full edition
  `packaging\windows\prepare_r.ps1 -Version 4.5.2 -Dest build\R` downloads R, installs the packages and trims
  it; copy `build\R` to `dist\analysis-ui\R`. The installer is made with [Inno Setup](https://jrsoftware.org/isinfo.php):
  `iscc /DAppVersion=0.8.1 /DSourceDir=<full path>\dist\analysis-ui /DOutputDir=<full path>\artifacts /DEdition=Full packaging\windows\analysis-ui.iss`.

`analysis-ui --smoke-test` starts the server without a window and checks the web app, the sample data, the
fonts, a Python analysis, a matplotlib graph, a figure with an icon exported as PNG and PDF (cairo), a
PowerPoint and a Word export, t-SNE,
UMAP, an interactive graph and its static export, the MCP server (`analysis-ui-mcp` started over stdio:
initialize, the list of tools, one call) and — when R is found — an R analysis and a ggplot2 graph.
`--expect-r`, `--expect-umap` and `--expect-plotly-export` turn “not available” into a failure.

From a source checkout the same launcher runs with `pip install -e "./backend[desktop]"` and
`analysis-ui-desktop` (without the `desktop` extra it uses the browser).

## Licences

Analysis UI is MIT-licensed. The packages contain other programs under their own licences, listed in
`THIRD-PARTY-NOTICES.txt` in the installation folder (`_internal`). In particular the Full Windows installer
contains an unmodified copy of **R** and of CRAN packages (GPL-2 | GPL-3 and others): they are separate
programs that Analysis UI starts as a separate process; their licence files are in the `R` folder
(`R\COPYING`, `R\BUNDLED-VERSIONS.txt` lists every package, version and licence), and their source code is
available from CRAN. The bundled fonts are under the SIL Open Font License.
