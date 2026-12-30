# -*- mode: python ; coding: utf-8 -*-
# PyInstaller build of the Analysis UI desktop application (one folder, windowed).
#
#   cd <repository>
#   (cd frontend && npm ci && npm run build)                   # the web app goes into backend/analysis_ui/static
#   pip install "./backend[office,export,desktop]" pyinstaller  # + "[embed]" for UMAP
#   pyinstaller packaging/analysis-ui.spec --noconfirm          # -> dist/analysis-ui/  (macOS: dist/Analysis UI.app)
#
# Switches (environment variables):
#   AUI_BUNDLE_UMAP=1    include umap-learn + numba + llvmlite (about 150 MB larger)
#   AUI_CAIRO_DIR=<dir>  Windows: folder with libcairo-2.dll and the DLLs it needs (packaging/windows/collect_cairo.py)
#   AUI_CAIRO_LIB=<file> macOS: libcairo.2.dylib to bundle (default: the Homebrew one)
import os
import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

ROOT = Path(SPECPATH).resolve().parent
PKG = ROOT / "backend" / "analysis_ui"
VERSION = re.search(r'__version__ = "([^"]+)"', (PKG / "__init__.py").read_text(encoding="utf-8")).group(1)
UMAP = os.environ.get("AUI_BUNDLE_UMAP") == "1"
print(f"[analysis-ui.spec] version {VERSION}, platform {sys.platform}, UMAP {'included' if UMAP else 'left out'}")

if not (PKG / "static" / "index.html").is_file():
    raise SystemExit("The web app has not been built: run `npm ci && npm run build` in frontend/ first.")

# ---- the files of the package: web app, help, icons, themes, sample data, R scripts, fonts
datas = []
for sub in ("static", "help", "icons", "shared", "sample_data", "r", "fonts"):
    for f in sorted((PKG / sub).rglob("*")):
        if f.is_file() and f.suffix not in (".py", ".pyc") and "__pycache__" not in f.parts:
            datas.append((str(f), str(Path("analysis_ui") / f.parent.relative_to(PKG))))
datas += [(str(ROOT / "packaging" / "icon.png"), "."),
          (str(ROOT / "scripts" / "install_r_packages.R"), "."),
          (str(ROOT / "LICENSE"), "."),
          (str(ROOT / "packaging" / "THIRD-PARTY-NOTICES.txt"), ".")]
# python-pptx and python-docx open "<package folder>/../templates/x.xml": on Linux and macOS that needs the folder
# itself on disk, and their Python modules are inside the program's archive (PowerPoint export failed without this)
datas += [(str(ROOT / "packaging" / "keep_folder.txt"), folder) for folder in ("pptx/oxml", "docx/parts")]
# kaleido drives an installed browser through choreographer; its helper script is started as a file name
datas += collect_data_files("choreographer") + collect_data_files("logistro")
datas += collect_data_files("plotly", includes=["package_data/plotly.min.js"])
if UMAP:
    datas += copy_metadata("umap-learn") + copy_metadata("pynndescent")
# the MCP server ("Connect to Claude"): the SDK reads its own version and loads parts through entry points
mcp_datas = copy_metadata("mcp") + copy_metadata("opentelemetry-api")
datas += mcp_datas

# ---- native libraries that no hook finds
binaries = []
if sys.platform == "win32":
    cairo_dir = os.environ.get("AUI_CAIRO_DIR")
    if cairo_dir and Path(cairo_dir).is_dir():
        dlls = sorted(Path(cairo_dir).glob("*.dll"))
        print(f"[analysis-ui.spec] cairo: {len(dlls)} DLLs from {cairo_dir}")
        binaries += [(str(f), "cairo") for f in dlls]
    else:
        print("[analysis-ui.spec] WARNING: AUI_CAIRO_DIR is not set: figures with icons will only export as SVG")
elif sys.platform == "darwin":
    candidates = [os.environ.get("AUI_CAIRO_LIB"), "/opt/homebrew/lib/libcairo.2.dylib", "/usr/local/lib/libcairo.2.dylib"]
    lib = next((c for c in candidates if c and Path(c).is_file()), None)
    if lib:
        print(f"[analysis-ui.spec] cairo: {lib}")
        binaries.append((os.path.realpath(lib), "."))      # PyInstaller collects and relocates what it links to
    else:
        print("[analysis-ui.spec] WARNING: libcairo.2.dylib not found (brew install cairo)")
# Linux: the cairocffi hook of PyInstaller collects the system's libcairo.so.2 and what it links to

# ---- modules that are imported by name at run time
hiddenimports = collect_submodules("analysis_ui")
# the server side of the MCP SDK (not its client or command line tool)
mcp_hidden = collect_submodules("mcp", filter=lambda m: not m.startswith(("mcp.cli", "mcp.client")))
mcp_hidden += collect_submodules("opentelemetry.context") + ["analysis_ui.mcp_server"]
hiddenimports += mcp_hidden
hiddenimports += collect_submodules("uvicorn")
hiddenimports += [
    "matplotlib.backends.backend_agg", "matplotlib.backends.backend_svg", "matplotlib.backends.backend_pdf",
    "matplotlib.backends.backend_ps", "matplotlib.backends.backend_pgf",
    "scipy.special.cython_special",
    "sklearn.manifold", "sklearn.decomposition", "sklearn.cluster", "sklearn.utils._cython_blas",
    "statsmodels.api", "statsmodels.formula.api", "statsmodels.stats.multicomp", "statsmodels.stats.power",
    "lifelines", "scikit_posthocs", "seaborn", "patsy",
    "pyreadstat", "pyreadstat._readstat_writer", "pyreadstat.worker", "pyarrow", "pyarrow.parquet", "openpyxl",
    "pptx", "docx", "pypdf", "pypdfium2", "cairosvg", "cairocffi", "PIL.TiffImagePlugin", "PIL.PdfImagePlugin",
    "kaleido", "choreographer", "choreographer.browsers._unix_pipe_chromium_wrapper", "logistro",
    "multipart", "python_multipart", "webview",
]
if UMAP:
    hiddenimports += ["umap", "pynndescent"] + collect_submodules("umap") + collect_submodules("pynndescent")
if sys.platform == "win32":
    hiddenimports += ["clr", "webview.platforms.winforms", "webview.platforms.edgechromium"]
elif sys.platform == "darwin":
    hiddenimports += ["webview.platforms.cocoa"]

# ---- what the desktop application cannot use
excludes = [
    "PyQt5", "PyQt6", "PySide2", "PySide6", "qtpy", "wx", "gi", "cefpython3",
    "IPython", "ipykernel", "ipywidgets", "jupyter", "jupyter_client", "jupyter_core", "notebook", "nbformat", "nbconvert",
    "pytest", "_pytest", "sphinx", "docutils", "setuptools", "pip", "wheel", "pkg_resources",
    "matplotlib.backends.backend_qt5agg", "matplotlib.backends.backend_qtagg", "matplotlib.backends.backend_gtk3agg",
    "matplotlib.backends.backend_gtk4agg", "matplotlib.backends.backend_wxagg", "matplotlib.backends.backend_tkagg",
    "matplotlib.backends.backend_webagg", "matplotlib.backends.backend_nbagg", "matplotlib.backends.backend_macosx",
    "matplotlib.tests", "numpy.tests", "scipy.tests", "pandas.tests", "sklearn.tests", "statsmodels.tests",
    # the app builds Plotly figures as plain JSON; of the Python package only plotly.min.js (for kaleido) is needed
    "plotly.graph_objs", "plotly.graph_objects", "plotly.validators", "plotly.express", "plotly.figure_factory",
    "plotly.matplotlylib", "plotly.data", "plotly.subplots",
    # extras of uvicorn[standard] that a local single-user server does not need
    "uvloop", "watchfiles", "yaml",
    "torch", "tensorflow", "dask", "distributed", "cupy", "jax", "sympy", "xarray", "bokeh", "panel", "pyarrow.tests",
]
if not UMAP:
    excludes += ["umap", "pynndescent", "numba", "llvmlite"]

a = Analysis(
    [str(ROOT / "packaging" / "launcher.py")],
    pathex=[str(ROOT / "backend")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

# ---- trim: parts of pyarrow the app never uses (cloud file systems, Flight, Substrait: about 95 MB), C headers
_DROP = re.compile(
    r"(^|/)pyarrow/((lib)?arrow_(flight|s3|gcs|azure)[^/]*|_(flight|s3fs|gcsfs|azurefs|hdfs)\.[^/]*|include/.*|src/.*)$"
    r"|(^|/)plotly/validators/.*$"
    r"|(^|/)(numpy|scipy|pandas|sklearn|statsmodels|matplotlib)/(.*/)?tests/.*$")


def _keep(toc):
    kept = [e for e in toc if not _DROP.search(e[0].replace("\\", "/"))]
    print(f"[analysis-ui.spec] trimmed {len(toc) - len(kept)} files")
    return kept


a.binaries = _keep(a.binaries)
a.datas = _keep(a.datas)
pyz = PYZ(a.pure)

icon = {"win32": str(ROOT / "packaging" / "icon.ico"), "darwin": str(ROOT / "packaging" / "icon.icns")}.get(sys.platform)
common = dict(exclude_binaries=True, bootloader_ignore_signals=False, strip=False, upx=False,
              disable_windowed_traceback=False, target_arch=None, codesign_identity=None, entitlements_file=None)
exe = EXE(pyz, a.scripts, [], name="analysis-ui", console=False, icon=icon,
          argv_emulation=(sys.platform == "darwin"),      # macOS: a double-clicked project file arrives as an argument
          **common)

# ---- analysis-ui-mcp: the MCP server that Claude Desktop starts, a small console program in the same folder that
# shares the libraries above. (A windowed program cannot be relied on for stdin/stdout on Windows.)
mcp_a = Analysis(
    [str(ROOT / "packaging" / "mcp_launcher.py")],
    pathex=[str(ROOT / "backend")],
    datas=mcp_datas,
    hiddenimports=mcp_hidden,
    # it only talks to the running app over HTTP: none of the app itself (PyInstaller would follow the imports
    # inside functions of analysis_ui.desktop into all of it)
    excludes=excludes + [f"analysis_ui.{m}" for m in ("app", "core", "graphs", "analyses", "desktop_api", "claude_api")]
    + ["numpy", "pandas", "scipy", "matplotlib", "sklearn", "statsmodels", "pyarrow", "PIL", "webview", "fastapi",
       "seaborn", "lifelines", "formulaic", "narwhals", "plotly", "kaleido", "choreographer", "logistro", "fontTools",
       "openpyxl", "xlsxwriter", "pptx", "docx", "pypdf", "pypdfium2", "cairosvg", "cairocffi", "websockets",
       "pygments", "pydoc_data", "tkinter"],
    noarchive=False,
)
mcp_a.binaries = _keep(mcp_a.binaries)
mcp_a.datas = _keep(mcp_a.datas)
mcp_exe = EXE(PYZ(mcp_a.pure), mcp_a.scripts, [], name="analysis-ui-mcp", console=True, icon=icon,
              # Windows: should the client give it a console window of its own, hide it
              **({"hide_console": "hide-early"} if sys.platform == "win32" else {}), **common)
exes = [exe, mcp_exe]                  # the first one is the program of the macOS bundle
if sys.platform == "win32":
    # the same program with a console: `--smoke-test`, `--install-r-packages`, and messages when something goes wrong
    exes.append(EXE(pyz, a.scripts, [], name="analysis-ui-console", console=True, icon=icon, **common))

coll = COLLECT(*exes, a.binaries, a.datas, mcp_a.binaries, mcp_a.datas, strip=False, upx=False, name="analysis-ui")

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Analysis UI.app",
        icon=icon,
        bundle_identifier="io.github.mjcipriano.analysisui",
        version=VERSION,
        info_plist={
            "CFBundleName": "Analysis UI",
            "CFBundleDisplayName": "Analysis UI",
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "NSHighResolutionCapable": True,
            "LSBackgroundOnly": False,      # PyInstaller would set it because a console program is collected too
            "LSMinimumSystemVersion": "11.0",
            "LSApplicationCategoryType": "public.app-category.education",
            "NSHumanReadableCopyright": "MIT License",
            "NSAppTransportSecurity": {"NSAllowsLocalNetworking": True},      # the app talks to http://127.0.0.1
            "CFBundleDocumentTypes": [
                {"CFBundleTypeName": "Analysis UI project", "CFBundleTypeRole": "Editor", "LSHandlerRank": "Owner",
                 "CFBundleTypeExtensions": ["aui"]},
                {"CFBundleTypeName": "Analysis UI project (JSON)", "CFBundleTypeRole": "Editor", "LSHandlerRank": "Alternate",
                 "CFBundleTypeExtensions": ["json"]},
            ],
        },
    )
