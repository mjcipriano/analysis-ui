"""The desktop launcher: port choice, single-instance lock, where R and a browser are looked for, the file
hand-over and "Save as" endpoints, argument parsing, and the smoke test run in-process (no window)."""
import base64
import json
import os
import socket
import sys
from pathlib import Path

import pytest

from analysis_ui import desktop
from analysis_ui.core import rbridge
from analysis_ui.graphs.plotly_engine import export as plotly_export


# ---------------------------------------------------------------------- ports
def test_port_choice_prefers_the_usual_port_and_avoids_busy_ones():
    base = desktop.choose_port(base=0, tries=1)                 # some free port to play with
    assert desktop.choose_port(preferred=base, base=0, tries=1) == base
    busy = desktop.bind_socket(preferred=base, base=0, tries=1)
    try:
        assert busy.getsockname() == (desktop.HOST, base)
        assert not desktop.port_is_free(base)
        other = desktop.choose_port(preferred=base, base=base, tries=3)      # preferred and base are taken
        assert other != base and other in (base + 1, base + 2) or other > 1024
    finally:
        busy.close()


def test_server_socket_listens_on_this_computer_only():
    s = desktop.bind_socket(base=0, tries=1)
    try:
        assert s.getsockname()[0] == "127.0.0.1" and s.family == socket.AF_INET
    finally:
        s.close()


# ------------------------------------------------------------ single instance
def test_lock_file_roundtrip_and_stale_lock(tmp_path):
    assert desktop.read_lock(tmp_path) is None
    path = desktop.write_lock(tmp_path, 4321, "tok")
    lock = desktop.read_lock(tmp_path)
    assert lock["port"] == 4321 and lock["token"] == "tok" and lock["pid"] == os.getpid()
    assert desktop.running_instance(tmp_path) is None             # our own lock is not "another instance"
    # the lock of a process that is gone: nothing answers on its port
    free = desktop.choose_port(base=0, tries=1)
    path.write_text(json.dumps({"pid": 999999, "port": free, "token": "x"}), encoding="utf-8")
    assert desktop.running_instance(tmp_path, timeout=0.5) is None
    desktop.remove_lock(tmp_path)                                 # not ours: stays
    assert path.exists()
    desktop.write_lock(tmp_path, 4321, "tok")
    desktop.remove_lock(tmp_path)
    assert not path.exists()
    path.write_text("not json", encoding="utf-8")
    assert desktop.read_lock(tmp_path) is None


def test_user_data_dir_per_platform(tmp_path):
    assert desktop.user_data_dir({"AUI_DATA_DIR": str(tmp_path)}) == tmp_path
    assert desktop.user_data_dir({"LOCALAPPDATA": r"C:\Users\me\AppData\Local", "USERPROFILE": r"C:\Users\me"}, "win32").name == "AnalysisUI"
    assert desktop.user_data_dir({"HOME": "/Users/me"}, "darwin").as_posix() == "/Users/me/Library/Application Support/Analysis UI"
    assert desktop.user_data_dir({"HOME": "/home/me"}, "linux").as_posix() == "/home/me/.local/share/analysis-ui"
    assert desktop.user_data_dir({"HOME": "/home/me", "XDG_DATA_HOME": "/data"}, "linux").as_posix() == "/data/analysis-ui"


# ------------------------------------------------------------------ arguments
def test_arguments():
    a = desktop.parse_args([])
    assert a.open == [] and not a.smoke_test and not a.browser and a.port == 0
    a = desktop.parse_args(["--open", "a.aui.json", "b.csv", "--open", "c d.aui.json"])
    assert a.open == ["a.aui.json", "c d.aui.json", "b.csv"]
    a = desktop.parse_args(["-psn_0_12345", "project.aui.json"])          # macOS Finder
    assert a.open == ["project.aui.json"]
    a = desktop.parse_args(["--smoke-test", "--expect-r", "--expect-umap", "--report", "r.json", "--port", "9123"])
    assert a.smoke_test and a.expect_r and a.expect_umap and not a.expect_plotly_export and a.report == "r.json" and a.port == 9123
    assert desktop.parse_args(["--browser"]).browser and desktop.parse_args(["--install-r-packages"]).install_r_packages


# ------------------------------------------------------------------ finding R
def _touch(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("", encoding="utf-8")
    return path


def test_r_discovery_order(tmp_path):
    app = tmp_path / "app"
    bundled = _touch(app / "R" / "bin" / "Rscript.exe")
    on_path = str(tmp_path / "bin" / "Rscript")
    which = lambda name: on_path                                     # noqa: E731
    nothing = lambda name: None                                      # noqa: E731
    env = {"ProgramFiles": r"C:\Program Files"}
    root = tmp_path / "root"
    old = _touch(root / "C" / "Program Files" / "R" / "R-4.3.3" / "bin" / "Rscript.exe")
    new = _touch(root / "C" / "Program Files" / "R" / "R-4.10.1" / "bin" / "Rscript.exe")

    # 1. the setting wins over everything
    assert rbridge.find_rscript(app, {"AUI_RSCRIPT": "/custom/Rscript", **env}, "win32", root, which) == ("/custom/Rscript", "setting")
    # 2. the R inside the application
    assert rbridge.find_rscript(app, env, "win32", root, which) == (str(bundled), "bundled")
    # 3. the PATH
    assert rbridge.find_rscript(tmp_path / "no-app", env, "win32", root, which) == (on_path, "path")
    assert rbridge.find_rscript(None, env, "win32", root, which) == (on_path, "path")
    # 4. the standard folders, newest version first (4.10 is newer than 4.3)
    assert rbridge.find_rscript(None, env, "win32", root, nothing) == (str(new), "standard")
    new.unlink()
    assert rbridge.find_rscript(None, env, "win32", root, nothing) == (str(old), "standard")
    old.unlink()
    assert rbridge.find_rscript(None, env, "win32", root, nothing) == (None, "none")
    # a build that must not use the system's R (smoke test of the Lite build)
    assert rbridge.find_rscript(None, {"AUI_NO_SYSTEM_R": "1"}, "linux", root, which) == (None, "none")


def test_r_discovery_macos_and_linux(tmp_path):
    nothing = lambda name: None                                      # noqa: E731
    root = tmp_path
    brew = _touch(root / "opt" / "homebrew" / "bin" / "Rscript")
    assert rbridge.find_rscript(None, {}, "darwin", root, nothing) == (str(brew), "standard")
    framework = _touch(root / "Library" / "Frameworks" / "R.framework" / "Resources" / "bin" / "Rscript")
    assert rbridge.find_rscript(None, {}, "darwin", root, nothing) == (str(framework), "standard")
    assert rbridge.find_rscript(None, {}, "linux", root, nothing) == (None, "none")
    usr = _touch(root / "usr" / "bin" / "Rscript")
    assert rbridge.find_rscript(None, {}, "linux", root, nothing) == (str(usr), "standard")
    # a macOS application bundle keeps its R in Contents/Resources
    app = tmp_path / "Analysis UI.app" / "Contents" / "MacOS"
    app.mkdir(parents=True)
    inside = _touch(app.parent / "Resources" / "R" / "bin" / "Rscript")
    assert rbridge.find_rscript(app, {}, "darwin", root, nothing) == (str(inside), "bundled")


def test_bundled_r_uses_only_its_own_library(tmp_path, monkeypatch):
    app = tmp_path / "app"
    _touch(app / "R" / "bin" / ("Rscript.exe" if sys.platform.startswith("win") else "Rscript"))
    monkeypatch.setenv("AUI_APP_DIR", str(app))
    monkeypatch.delenv("AUI_RSCRIPT", raising=False)
    rbridge._located.cache_clear()
    try:
        assert rbridge.r_source() == "bundled"
        env = rbridge.r_environment({"R_LIBS_USER": "/home/me/R/library", "R_PROFILE_USER": "/home/me/.Rprofile", "PATH": "/bin"})
        assert env["R_HOME"] == str(app / "R") and env["R_LIBS"] == str(app / "R" / "library")
        assert env["R_LIBS_USER"] == "NULL" and env["R_LIBS_SITE"] == "NULL" and "R_PROFILE_USER" not in env
        assert env["PATH"] == "/bin" and env["AUI_FONT_DIR"].endswith("fonts")
    finally:
        rbridge._located.cache_clear()
    # an R of the system keeps the user's settings
    monkeypatch.delenv("AUI_APP_DIR")
    env = rbridge.r_environment({"R_LIBS_USER": "/home/me/R/library"})
    assert env["R_LIBS_USER"] == "/home/me/R/library" and "R_HOME" not in env
    rbridge._located.cache_clear()


def test_missing_r_hint_only_in_the_desktop_app(monkeypatch):
    monkeypatch.delenv("AUI_DESKTOP", raising=False)
    assert rbridge.r_missing_hint() == ""
    monkeypatch.setenv("AUI_DESKTOP", "native")
    assert "install_r_packages" in rbridge.r_missing_hint() and "cran.r-project.org" in rbridge.r_missing_hint()


# ----------------------------------------- the browser for static Plotly export
def test_browser_discovery_windows(tmp_path):
    env = {"ProgramFiles(x86)": r"C:\Program Files (x86)", "ProgramFiles": r"C:\Program Files", "LOCALAPPDATA": r"C:\Users\me\AppData\Local"}
    nothing = lambda name: None                                      # noqa: E731
    cands = plotly_export.browser_candidates("win32", env, tmp_path, nothing)
    assert Path(cands[0]).as_posix().endswith("Program Files (x86)/Microsoft/Edge/Application/msedge.exe")      # Edge first, then Chrome
    assert [Path(c).name for c in cands[:6]] == ["msedge.exe"] * 3 + ["chrome.exe"] * 3
    assert plotly_export.find_browser("win32", env, tmp_path, nothing) is None
    chrome = _touch(tmp_path / "C" / "Users" / "me" / "AppData" / "Local" / "Google" / "Chrome" / "Application" / "chrome.exe")
    assert plotly_export.find_browser("win32", env, tmp_path, nothing) == str(chrome)
    edge = _touch(tmp_path / "C" / "Program Files" / "Microsoft" / "Edge" / "Application" / "msedge.exe")
    assert plotly_export.find_browser("win32", env, tmp_path, nothing) == str(edge)
    # the settings come first: ours, then kaleido's own
    assert plotly_export.find_browser("win32", {**env, "BROWSER_PATH": "k.exe"}, tmp_path, nothing) == "k.exe"
    assert plotly_export.find_browser("win32", {**env, "BROWSER_PATH": "k.exe", "AUI_BROWSER_PATH": "mine.exe"}, tmp_path, nothing) == "mine.exe"


def test_browser_discovery_macos_and_linux(tmp_path):
    nothing = lambda name: None                                      # noqa: E731
    env = {"HOME": "/Users/me"}
    assert plotly_export.find_browser("darwin", env, tmp_path, nothing) is None
    brave = _touch(tmp_path / "Applications" / "Brave Browser.app" / "Contents" / "MacOS" / "Brave Browser")
    assert plotly_export.find_browser("darwin", env, tmp_path, nothing) == str(brave)
    edge = _touch(tmp_path / "Users" / "me" / "Applications" / "Microsoft Edge.app" / "Contents" / "MacOS" / "Microsoft Edge")
    assert plotly_export.find_browser("darwin", env, tmp_path, nothing) == str(edge)
    chrome = _touch(tmp_path / "Applications" / "Google Chrome.app" / "Contents" / "MacOS" / "Google Chrome")
    assert plotly_export.find_browser("darwin", env, tmp_path, nothing) == str(chrome)
    assert not any("Safari" in c for c in plotly_export.browser_candidates("darwin", env, tmp_path, nothing))

    # Linux: names on the PATH in order of preference, then the Chromium that Playwright downloaded
    chromium = _touch(tmp_path / "bin" / "chromium")
    edge = _touch(tmp_path / "bin" / "microsoft-edge")
    which = lambda name: {"chromium": str(chromium), "microsoft-edge": str(edge)}.get(name)      # noqa: E731
    assert plotly_export.browser_candidates("linux", {}, tmp_path, which) == [str(chromium), str(edge)]
    assert plotly_export.find_browser("linux", {}, tmp_path, which) == str(chromium)
    pw_old = _touch(tmp_path / "home" / "me" / ".cache" / "ms-playwright" / "chromium-1100" / "chrome-linux" / "chrome")
    pw_new = _touch(tmp_path / "home" / "me" / ".cache" / "ms-playwright" / "chromium-1243" / "chrome-linux64" / "chrome")
    assert plotly_export.browser_candidates("linux", {"HOME": "/home/me"}, tmp_path, nothing) == [str(pw_new), str(pw_old)]
    assert plotly_export.find_browser("linux", {"HOME": "/home/me"}, tmp_path, nothing) == str(pw_new)
    assert plotly_export.find_browser("linux", {}, tmp_path, nothing) is None          # kaleido then searches itself


def test_no_browser_message_for_the_desktop_app(monkeypatch):
    monkeypatch.delenv("AUI_DESKTOP", raising=False)
    assert "pip install kaleido" in plotly_export._help()
    monkeypatch.setenv("AUI_DESKTOP", "native")
    assert "install Chrome or Edge" in plotly_export._help() and "matplotlib/ggplot2" in plotly_export._help()


# ------------------------------------------------- fonts that ship with the app
def test_shipped_fonts_are_complete_and_listed():
    from analysis_ui import elements, fonts
    for family in fonts.FAMILIES:
        assert len(fonts.files(family)) == 4, family
    assert (fonts.FONT_DIR / "OFL.txt").read_text(encoding="utf-8").count("SIL OPEN FONT LICENSE") >= 1
    listed = set(elements.families())
    assert {"Liberation Sans", "Inter", "IBM Plex Sans", "IBM Plex Serif", "IBM Plex Mono", "Montserrat"} <= listed
    assert elements.font_file("Inter", bold=True)


# ---------------------------------------------- endpoints of the desktop app
@pytest.fixture()
def desktop_client(monkeypatch, tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from analysis_ui import desktop_api
    monkeypatch.setenv("AUI_DESKTOP", "browser")
    app = FastAPI()
    app.include_router(desktop_api.router)
    desktop_api.state.take_pending()
    yield TestClient(app), desktop_api
    desktop_api.state.take_pending()
    desktop_api.state.save_dialog = desktop_api.state.on_activate = desktop_api.state.on_quit = desktop_api.state.zoom = None


def test_open_file_is_handed_to_the_web_app_once(desktop_client, tmp_path):
    client, api = desktop_client
    project = tmp_path / "My project.aui.json"
    project.write_text(json.dumps({"format": "analysis-ui-project", "name": "My project"}), encoding="utf-8")
    assert api.state.queue_file(project) is None
    assert "does not exist" in api.state.queue_file(tmp_path / "missing.aui.json")
    files = client.get("/api/desktop/pending").json()["files"]
    assert [f["name"] for f in files] == ["My project.aui.json"]
    assert json.loads(base64.b64decode(files[0]["data"]))["name"] == "My project"
    assert client.get("/api/desktop/pending").json()["files"] == []
    # a page of another site may not read it
    api.state.queue_file(project)
    assert client.get("/api/desktop/pending", headers={"Origin": "https://example.com"}).status_code == 403
    assert len(client.get("/api/desktop/pending", headers={"Origin": "http://testserver"}).json()["files"]) == 1


def test_second_start_activates_the_running_app(desktop_client, tmp_path):
    client, api = desktop_client
    seen = []
    api.state.on_activate = lambda: seen.append("activated")
    data = tmp_path / "data.csv"
    data.write_text("a,b\n1,2\n", encoding="utf-8")
    assert client.post("/api/desktop/activate", json={"token": "wrong", "open": [str(data)]}).status_code == 403
    assert seen == [] and api.state.take_pending() == []
    r = client.post("/api/desktop/activate", json={"token": api.state.token, "open": [str(data), str(tmp_path / "nope.csv")]}).json()
    assert r["status"] == "ok" and len(r["errors"]) == 1 and seen == ["activated"]
    assert [f["name"] for f in api.state.take_pending()] == ["data.csv"]
    assert client.get("/api/desktop/ping").json()["app"] == "analysis-ui"
    assert client.post("/api/desktop/quit", json={"token": "wrong"}).status_code == 403


def test_save_through_the_native_dialog(desktop_client, tmp_path, monkeypatch):
    client, api = desktop_client
    monkeypatch.delenv("AUI_DESKTOP_SAVE_DIR", raising=False)
    assert api.info() == {"native": False, "save_dialog": False, "zoom": False}
    assert client.post("/api/desktop/save?name=fig.png", content=b"PNG").json()["status"] == "unavailable"      # → browser download
    asked = []
    api.state.save_dialog = lambda name: asked.append(name) or str(tmp_path / "chosen" / name)
    monkeypatch.setenv("AUI_DESKTOP", "native")
    assert api.info() == {"native": True, "save_dialog": True, "zoom": False}
    r = client.post("/api/desktop/save?name=Figure%201.png", content=b"\x89PNG data").json()
    assert r["status"] == "ok" and asked == ["Figure 1.png"] and (tmp_path / "chosen" / "Figure 1.png").read_bytes() == b"\x89PNG data"
    api.state.save_dialog = lambda name: None                                  # the user cancelled
    assert client.post("/api/desktop/save?name=a.pdf", content=b"x").json()["status"] == "cancelled"
    assert client.post("/api/desktop/save?name=a.pdf", content=b"x", headers={"Origin": "https://example.com"}).status_code == 403
    # a fixed folder (tests): no dialog, no overwriting, no path tricks
    monkeypatch.setenv("AUI_DESKTOP_SAVE_DIR", str(tmp_path / "out"))
    a = client.post("/api/desktop/save?name=../../evil.aui.json", content=b"1").json()
    b = client.post("/api/desktop/save?name=evil.aui.json", content=b"2").json()
    assert a["name"] == "evil.aui.json" and b["name"] == "evil (2).aui.json"
    assert (tmp_path / "out" / "evil (2).aui.json").read_bytes() == b"2"


def test_catalog_tells_the_web_app_about_the_desktop(monkeypatch):
    from fastapi.testclient import TestClient

    from analysis_ui.app import app
    monkeypatch.delenv("AUI_DESKTOP", raising=False)
    cat = TestClient(app).get("/api/catalog").json()
    assert cat["desktop"] is None and cat["engines"]["r_hint"] == ""
    monkeypatch.setenv("AUI_DESKTOP", "browser")
    assert TestClient(app).get("/api/catalog").json()["desktop"]["native"] is False


# ----------------------------------------------- zoom, and the debugging port
def test_zoom_steps():
    z = desktop.next_zoom
    assert z(1.0, "in") == 1.1 and z(1.1, "in") == 1.25 and z(1.0, "out") == 0.9 and z(2.7, "reset") == 1.0
    assert z(1.37, "in") == 1.5 and z(1.37, "out") == 1.25                  # a factor left by Ctrl+wheel
    assert z(5.0, "in") == 5.0 and z(0.25, "out") == 0.25 and z(1.23, "get") == 1.23
    assert z(1.0999999, "in") == 1.25                                       # floating point noise is not a step
    with pytest.raises(ValueError):
        z(1.0, "bigger")


def test_zoom_endpoint(desktop_client):
    client, api = desktop_client
    assert client.post("/api/desktop/zoom", json={"action": "reset"}).json() == {"status": "unavailable"}
    factor = [2.0]

    def zoom(action):
        factor[0] = desktop.next_zoom(factor[0], action)
        return factor[0]

    api.state.zoom = zoom
    assert api.info()["zoom"] is True
    assert client.post("/api/desktop/zoom", json={"action": "get"}).json() == {"status": "ok", "zoom": 2.0}
    assert client.post("/api/desktop/zoom", json={"action": "reset"}).json()["zoom"] == 1.0
    assert client.post("/api/desktop/zoom", json={"action": "huge"}).status_code == 422
    assert client.post("/api/desktop/zoom", json={"action": "in"}, headers={"Origin": "https://example.com"}).status_code == 403
    assert factor[0] == 1.0

    def broken(action):
        raise RuntimeError("the window is gone")

    api.state.zoom = broken
    assert client.post("/api/desktop/zoom", json={"action": "in"}).json()["status"] == "error"


def test_window_zoom_per_platform():
    window = object()                                                       # only used when it is called
    assert callable(desktop.window_zoom(window, "win32")) and callable(desktop.window_zoom(window, "darwin"))
    assert desktop.window_zoom(window, "linux") is None


def test_debug_port_is_off_unless_asked_for():
    assert desktop.debug_port({}) is None
    assert desktop.debug_port({"AUI_DEBUG_PORT": "9222"}) == 9222
    for bad in ("", "no", "80", "70000", "9222 --remote-allow-origins=*"):
        assert desktop.debug_port({"AUI_DEBUG_PORT": bad}) is None, bad


def test_alt_and_f10_alone_do_not_open_the_window_menu():
    from types import SimpleNamespace as Key

    def handled(value, control=False, shift=False):
        event = Key(KeyValue=value, Control=control, Shift=shift, Handled=False)
        desktop.keep_menu_closed(None, event)
        return event.Handled

    assert handled(0x12) and handled(0x79)                                  # Alt, F10
    assert not handled(0x12, control=True)                                  # AltGr is Ctrl+Alt
    assert not handled(0x12, shift=True) and not handled(0x79, shift=True)  # Shift+F10 is the context menu
    assert not handled(0x73) and not handled(ord("A"))                      # Alt+F4, any other key


def test_web_view_is_configured_once(monkeypatch):
    """``configure_webview2`` against a stand-in for pywebview's WebView2 backend: no pinch zoom, no window menu."""
    import types

    calls = []

    class EdgeChrome:
        def on_webview_ready(self, sender, args):
            calls.append("pywebview")

    backend = types.ModuleType("webview.platforms.edgechromium")
    backend.EdgeChrome = EdgeChrome
    platforms = types.ModuleType("webview.platforms")
    platforms.edgechromium = backend
    monkeypatch.setitem(sys.modules, "webview", types.ModuleType("webview"))
    monkeypatch.setitem(sys.modules, "webview.platforms", platforms)
    monkeypatch.setitem(sys.modules, "webview.platforms.edgechromium", backend)
    desktop.configure_webview2()
    desktop.configure_webview2()                                            # a second call changes nothing
    settings = types.SimpleNamespace(IsPinchZoomEnabled=True)
    class Event(list):                                                      # a .NET event: "+=" subscribes
        def __iadd__(self, handler):
            self.append(handler)
            return self

    sender = types.SimpleNamespace(CoreWebView2=types.SimpleNamespace(Settings=settings), KeyDown=Event(), KeyUp=Event())
    EdgeChrome().on_webview_ready(sender, types.SimpleNamespace(IsSuccess=True))
    assert calls == ["pywebview"] and settings.IsPinchZoomEnabled is False
    assert sender.KeyDown == [desktop.keep_menu_closed] and sender.KeyUp == [desktop.keep_menu_closed]


# ------------------------------------------------------------- the smoke test
def test_smoke_test_in_process(tmp_path, monkeypatch):
    """The checks of ``--smoke-test`` against a real server on a free port (no window, no pywebview)."""
    monkeypatch.setenv("MPLCONFIGDIR", os.environ.get("MPLCONFIGDIR", str(tmp_path)))
    server = desktop.Server(desktop.bind_socket(base=0, tries=1))
    server.start(timeout=120)
    try:
        assert server.url.startswith("http://127.0.0.1:")
        report = desktop.smoke_test(server.url, require_frontend=False, skip=("UMAP",))      # numba's first run takes a minute
    finally:
        server._server.should_exit = True
        server._thread.join(timeout=8)
    failed = [c for c in report["checks"] if c["status"] == "failed"]
    assert report["ok"] and not failed, failed
    by_name = {c["name"]: c for c in report["checks"]}
    assert by_name["figure with icon to PNG and PDF"]["status"] == "ok"
    assert "UMAP" not in by_name and by_name["t-SNE"]["status"] == "ok"
    assert by_name["Plotly graph and static export"]["status"] in ("ok", "skipped-no-browser")
    assert by_name["R analysis"]["status"] in ("ok", "skipped-no-r")
    json.dumps(report)                                             # the report is printed as JSON


def test_smoke_test_fails_when_something_expected_is_missing(monkeypatch):
    checks = []

    def fake_smoke(base, **kw):
        checks.append(kw)
        return {"ok": False, "checks": []}

    monkeypatch.setattr(desktop, "smoke_test", fake_smoke)
    monkeypatch.setattr(desktop.Server, "start", lambda self, timeout=0: None)
    monkeypatch.setattr(desktop.Server, "stop", lambda self: None)
    args = desktop.parse_args(["--smoke-test", "--expect-r"])
    assert desktop.run_smoke_test(args) == 1
    assert checks[0]["expect_r"] is True and checks[0]["expect_umap"] is False


def test_windows_brings_the_window_forward_on_its_own_thread(monkeypatch):
    """Setting TopMost from a server thread deadlocked the app: everything goes through BeginInvoke."""
    import sys
    import types

    class Form:
        WindowState, queued, touched = "Minimized", [], []

        def BeginInvoke(self, fn):
            self.queued.append(fn)

        def Show(self):
            self.touched.append("show")

        def Activate(self):
            self.touched.append("activate")

    system = types.ModuleType("System")
    system.Object = object
    system.Func = type("Func", (), {"__class_getitem__": classmethod(lambda cls, t: lambda fn: fn)})
    forms = types.ModuleType("System.Windows.Forms")
    forms.FormWindowState = types.SimpleNamespace(Minimized="Minimized", Normal="Normal")
    for name, module in (("System", system), ("System.Windows", types.ModuleType("System.Windows")),
                         ("System.Windows.Forms", forms)):
        monkeypatch.setitem(sys.modules, name, module)
    form = Form()
    desktop.window_activate(types.SimpleNamespace(native=form), "win32")()
    assert not form.touched and len(form.queued) == 1          # nothing happens on the calling thread
    form.queued[0]()
    assert form.touched == ["show", "activate"] and form.WindowState == "Normal"

