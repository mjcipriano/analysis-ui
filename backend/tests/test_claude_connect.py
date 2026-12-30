""""Connect to Claude": the merge into Claude Desktop's configuration, where that configuration is, the command of
this installation, the extension file, who may call the endpoints (and the rest of the API), and how the MCP
server finds the running desktop application."""
from __future__ import annotations

import io
import json
import os
import sys
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from analysis_ui import claude_connect as cc
from analysis_ui import desktop, security
from analysis_ui.app import app

COMMAND = {"command": "/opt/aui/analysis-ui-mcp", "args": [], "env": {}, "problem": None, "warning": None}
OTHER = {"command": "npx", "args": ["-y", "some-server"], "env": {"TOKEN": "s3cret ünïcode"}}


def linux_env(tmp_path) -> dict:
    return {"HOME": str(tmp_path)}


def config(tmp_path) -> Path:
    return tmp_path / ".config" / "Claude" / cc.CONFIG_NAME


def put(path: Path, content: str | bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content.encode("utf-8") if isinstance(content, str) else content)
    return path


def backups(path: Path) -> list[Path]:
    return sorted(path.parent.glob("*.backup-*.json"))


# ------------------------------------------------------------------ the merge
def test_missing_file_is_created(tmp_path):
    env = linux_env(tmp_path)
    done = cc.add_to_claude(COMMAND, env, "linux")
    path = config(tmp_path)
    assert done == {"written": [str(path)], "backups": []}
    assert json.loads(path.read_text(encoding="utf-8")) == {"mcpServers": {"analysis-ui": {"command": COMMAND["command"], "args": []}}}
    if os.name == "posix":
        assert path.stat().st_mode & 0o777 == 0o600          # it may hold other servers' keys later
    assert not list(path.parent.glob(".aui-*"))               # no temporary file left


def test_other_servers_and_the_style_of_the_file_are_kept(tmp_path):
    env = linux_env(tmp_path)
    original = json.dumps({"globalShortcut": "Ctrl+Space", "mcpServers": {"files": OTHER}, "z": [1, {"a": None}]},
                          indent=4, ensure_ascii=False).replace("\n", "\r\n") + "\r\n"
    path = put(config(tmp_path), b"\xef\xbb\xbf" + original.encode("utf-8"))        # Notepad writes a BOM
    if os.name == "posix":
        os.chmod(path, 0o640)
    done = cc.add_to_claude(COMMAND, env, "linux")
    text = path.read_bytes().decode("utf-8")
    data = json.loads(text)
    assert data["mcpServers"]["files"] == OTHER and data["globalShortcut"] == "Ctrl+Space" and data["z"] == [1, {"a": None}]
    assert list(data) == ["globalShortcut", "mcpServers", "z"] and list(data["mcpServers"]) == ["files", "analysis-ui"]
    assert '\r\n    "mcpServers"' in text and "s3cret ünïcode" in text and text.endswith("\r\n")
    [backup] = backups(path)
    assert str(backup) == done["backups"][0] and backup.read_bytes() == b"\xef\xbb\xbf" + original.encode("utf-8")
    if os.name == "posix":
        assert path.stat().st_mode & 0o777 == 0o640
    # adding again changes nothing and makes no further backup
    assert cc.add_to_claude(COMMAND, env, "linux") == {"written": [], "backups": []}
    assert len(backups(path)) == 1
    # an entry of another installation is replaced (with a backup)
    newer = dict(COMMAND, command="/elsewhere/analysis-ui-mcp", env={"AUI_DATA_DIR": "/d"})
    cc.add_to_claude(newer, env, "linux")
    assert json.loads(path.read_text(encoding="utf-8"))["mcpServers"]["analysis-ui"] == {
        "command": "/elsewhere/analysis-ui-mcp", "args": [], "env": {"AUI_DATA_DIR": "/d"}}
    assert len(backups(path)) == 2


@pytest.mark.parametrize("content", ['{"mcpServers": {"a": {}},}', "not json", "[1, 2]", '{"mcpServers": []}',
                                     '{"mcpServers": {"a": {"command": "x"}, "a": {"command": "y"}}}', b"\xff\xfe\x00"])
def test_a_file_that_cannot_be_merged_safely_is_left_alone(tmp_path, content):
    env = linux_env(tmp_path)
    path = put(config(tmp_path), content)
    before = path.read_bytes()
    for act in (lambda: cc.add_to_claude(COMMAND, env, "linux"), lambda: cc.remove_from_claude(env, "linux")):
        with pytest.raises(cc.ConfigError) as err:
            act()
        assert str(path) in str(err.value)
    assert path.read_bytes() == before and not backups(path)
    status = cc.status(COMMAND, env, "linux")
    assert not status["connected"] and status["targets"][0]["error"]


def test_empty_file_counts_as_empty(tmp_path):
    path = put(config(tmp_path), "  \n")
    cc.add_to_claude(COMMAND, linux_env(tmp_path), "linux")
    assert json.loads(path.read_text(encoding="utf-8"))["mcpServers"]["analysis-ui"]


def test_remove_takes_only_our_entry(tmp_path):
    env = linux_env(tmp_path)
    assert cc.remove_from_claude(env, "linux") == {"written": [], "backups": []}
    path = put(config(tmp_path), json.dumps({"mcpServers": {"files": OTHER}, "k": 1}))
    cc.add_to_claude(COMMAND, env, "linux")
    # the uninstaller only removes the entry of its own installation
    assert cc.remove_from_claude(env, "linux", only_command="/another/analysis-ui-mcp")["written"] == []
    done = cc.remove_from_claude(env, "linux", only_command=COMMAND["command"])
    assert done["written"] == [str(path)] and done["backups"]
    assert json.loads(path.read_text(encoding="utf-8")) == {"mcpServers": {"files": OTHER}, "k": 1}


@pytest.mark.skipif(os.name != "posix", reason="symbolic links")
def test_a_linked_configuration_stays_a_link(tmp_path):
    real = put(tmp_path / "dotfiles" / "claude.json", "{}")
    path = config(tmp_path)
    path.parent.mkdir(parents=True)
    path.symlink_to(real)
    cc.add_to_claude(COMMAND, linux_env(tmp_path), "linux")
    assert path.is_symlink() and json.loads(real.read_text(encoding="utf-8"))["mcpServers"]["analysis-ui"]


# ------------------------------------------------- where it is on Windows
def windows_env(tmp_path) -> dict:
    return {"USERPROFILE": str(tmp_path), "APPDATA": str(tmp_path / "Roaming"), "LOCALAPPDATA": str(tmp_path / "Local")}


STANDARD = f"Roaming/Claude/{cc.CONFIG_NAME}"
PACKAGE = "Local/Packages/Claude_pzs8sxrjxfjjc"
STORE = f"{PACKAGE}/LocalCache/Roaming/Claude/{cc.CONFIG_NAME}"


def live(tmp_path) -> list[str]:
    return [t.path.relative_to(tmp_path).as_posix() for t in cc.config_targets(windows_env(tmp_path), "win32") if t.live]


def test_windows_nothing_installed_and_the_plain_installer(tmp_path):
    env = windows_env(tmp_path)
    assert live(tmp_path) == [STANDARD] and not cc.claude_found(env, "win32")
    (tmp_path / "Roaming" / "Claude").mkdir(parents=True)
    assert live(tmp_path) == [STANDARD] and cc.claude_found(env, "win32")


def test_windows_store_package_without_a_standard_folder(tmp_path):
    env = windows_env(tmp_path)
    (tmp_path / PACKAGE).mkdir(parents=True)
    (tmp_path / "Local" / "Packages" / "Microsoft.Other_8wekyb3d8bbwe").mkdir()
    (tmp_path / "Local" / "Packages" / "ClaudeHelper_abc").mkdir()
    assert live(tmp_path) == [STORE] and cc.claude_found(env, "win32")
    cc.add_to_claude(COMMAND, env, "win32")
    assert json.loads((tmp_path / STORE).read_text(encoding="utf-8"))["mcpServers"]["analysis-ui"]
    assert not (tmp_path / "Roaming").exists()


def test_windows_does_not_hide_the_real_folder_with_a_new_private_one(tmp_path):
    (tmp_path / PACKAGE).mkdir(parents=True)
    (tmp_path / "Roaming" / "Claude").mkdir(parents=True)
    assert live(tmp_path) == [STANDARD]


def test_windows_both_the_standard_and_the_private_copy_are_written(tmp_path):
    env = windows_env(tmp_path)
    put(tmp_path / STANDARD, json.dumps({"mcpServers": {"files": OTHER}}))
    (tmp_path / STORE).parent.mkdir(parents=True)
    assert live(tmp_path) == [STANDARD, STORE]
    cc.add_to_claude(COMMAND, env, "win32")
    for name in (STANDARD, STORE):       # the new private copy starts from the standard file, not from nothing
        servers = json.loads((tmp_path / name).read_text(encoding="utf-8"))["mcpServers"]
        assert set(servers) == {"files", "analysis-ui"}
    status = cc.status(COMMAND, env, "win32")
    assert status["connected"] and status["current"] and [t["kind"] for t in status["targets"]] == ["standard", "store"]
    # one of the two changed by somebody: not "current" any more
    put(tmp_path / STORE, "{}")
    status = cc.status(COMMAND, env, "win32")
    assert status["connected"] and not status["current"]
    cc.remove_from_claude(env, "win32")
    assert json.loads((tmp_path / STANDARD).read_text(encoding="utf-8")) == {"mcpServers": {"files": OTHER}}


def test_windows_one_broken_file_means_nothing_is_written(tmp_path):
    env = windows_env(tmp_path)
    put(tmp_path / STANDARD, '{"mcpServers": {}}')
    put(tmp_path / STORE, "{broken")
    with pytest.raises(cc.ConfigError):
        cc.add_to_claude(COMMAND, env, "win32")
    assert (tmp_path / STANDARD).read_text(encoding="utf-8") == '{"mcpServers": {}}' and not backups(tmp_path / STANDARD)


def test_windows_claude_data_folders(tmp_path):
    (tmp_path / "Local" / "Claude-Data" / "claude_pzs8sxrjxfjjc").mkdir(parents=True)
    (tmp_path / "Local" / "Claude").mkdir()                        # only logs there: not written
    assert live(tmp_path) == [f"Local/Claude-Data/claude_pzs8sxrjxfjjc/{cc.CONFIG_NAME}"]
    put(tmp_path / "Local" / "Claude" / cc.CONFIG_NAME, "{}")
    assert f"Local/Claude/{cc.CONFIG_NAME}" in live(tmp_path)


def test_mac_and_linux_locations(tmp_path):
    [mac] = cc.config_targets({"HOME": "/Users/me"}, "darwin")
    assert mac.path.as_posix() == f"/Users/me/Library/Application Support/Claude/{cc.CONFIG_NAME}"
    [linux] = cc.config_targets({"HOME": "/home/me"}, "linux")
    assert linux.path.as_posix() == f"/home/me/.config/Claude/{cc.CONFIG_NAME}"
    [xdg] = cc.config_targets({"HOME": "/home/me", "XDG_CONFIG_HOME": "/x"}, "linux")
    assert xdg.path.as_posix() == f"/x/Claude/{cc.CONFIG_NAME}"
    apps = tmp_path / "Applications"
    assert not cc.claude_found({"HOME": str(tmp_path)}, "darwin", applications=apps)
    (apps / "Claude.app").mkdir(parents=True)
    assert cc.claude_found({"HOME": str(tmp_path)}, "darwin", applications=apps)


# ------------------------------------------------- the command of this install
def test_command_of_the_installed_application(tmp_path):
    for name in ("analysis-ui.exe", "analysis-ui-mcp.exe", "analysis-ui-mcp"):
        put(tmp_path / "app" / name, "x")
    exe = str(tmp_path / "app" / "analysis-ui.exe")
    cmd = cc.server_command({"TEMP": str(tmp_path / "tmp")}, "win32", True, exe, desktop=True)
    assert cmd["command"] == str(tmp_path / "app" / "analysis-ui-mcp.exe") and cmd["args"] == [] and cmd["env"] == {}
    assert cmd["problem"] is None and cmd["warning"] is None
    zipped = cc.server_command({"TEMP": str(tmp_path)}, "win32", True, exe)
    assert "temporary folder" in zipped["warning"]
    missing = cc.server_command({"TEMP": "/nowhere"}, "linux", True, str(tmp_path / "other" / "analysis-ui"))
    assert "missing" in missing["problem"]
    image = cc.server_command({"APPIMAGE": "/home/me/AnalysisUI.AppImage", "AUI_DATA_DIR": str(tmp_path)}, "linux", True,
                              "/tmp/.mount_x/usr/lib/analysis-ui/analysis-ui")
    assert (image["command"], image["args"]) == ("/home/me/AnalysisUI.AppImage", ["--mcp"])
    assert image["env"] == {"AUI_DATA_DIR": str(tmp_path)} and image["warning"] is None
    moved = cc.server_command({}, "darwin", True,
                              "/private/var/folders/a/AppTranslocation/B/d/Analysis UI.app/Contents/MacOS/analysis-ui")
    assert "Applications folder" in moved["warning"]


def test_command_of_a_pip_installation():
    web = cc.server_command({}, "linux", False, "/venv/bin/python", url="http://127.0.0.1:9000", desktop=False)
    assert (web["command"], web["args"]) == ("/venv/bin/python", ["-m", "analysis_ui.mcp_server"])
    assert web["env"]["AUI_URL"] == "http://127.0.0.1:9000" and "AUI_MCP_APP" not in web["env"]
    own_window = cc.server_command({}, "linux", False, "/venv/bin/python", url="http://127.0.0.1:18765", desktop=True)
    assert own_window["env"]["AUI_MCP_APP"] == "desktop" and "AUI_URL" not in own_window["env"]


def test_claude_code_one_liner():
    assert cc.claude_code_line(COMMAND, "linux") == "claude mcp add analysis-ui --scope user -- /opt/aui/analysis-ui-mcp"
    windows = cc.claude_code_line({"command": r"C:\Users\A B\Analysis UI\analysis-ui-mcp.exe", "args": [],
                                   "env": {"AUI_URL": "http://127.0.0.1:8765"}}, "win32")
    assert windows == ('claude mcp add analysis-ui --scope user --env AUI_URL=http://127.0.0.1:8765 -- '
                       r'"C:\Users\A B\Analysis UI\analysis-ui-mcp.exe"')


def test_extension_file(tmp_path):
    icon = put(tmp_path / "icon.png", b"\x89PNG")
    body = cc.extension_bytes(dict(COMMAND, env={"A": "1"}), [{"name": "start_app", "description": "d"}], "win32", icon)
    z = zipfile.ZipFile(io.BytesIO(body))
    manifest = json.loads(z.read("manifest.json"))
    assert {"manifest.json", "icon.png", manifest["server"]["entry_point"]} == set(z.namelist())
    assert manifest["manifest_version"] == "0.3" and manifest["name"] == "analysis-ui" and manifest["author"]["name"]
    assert manifest["server"]["type"] == "binary" and manifest["compatibility"]["platforms"] == ["win32"]
    assert manifest["server"]["mcp_config"] == {"command": COMMAND["command"], "args": [], "env": {"A": "1"}}


# ------------------------------------------------------ who may call the API
BASE = "http://127.0.0.1:8765"
EVIL = {"Origin": "https://evil.example"}
SAME = {"Origin": BASE}


def client(base: str = BASE, address: str = "127.0.0.1") -> TestClient:
    return TestClient(app, base_url=base, client=(address, 50000))


@pytest.fixture(autouse=True)
def no_extra_origins(monkeypatch):
    monkeypatch.delenv("AUI_ALLOWED_HOSTS", raising=False)
    monkeypatch.delenv("AUI_ALLOWED_ORIGINS", raising=False)


def test_other_web_sites_cannot_use_the_api(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    c = client()
    preflight = c.options("/api/agent/call", headers={**EVIL, "Access-Control-Request-Method": "POST"})
    assert preflight.status_code == 403 and "access-control-allow-origin" not in preflight.headers
    formula = {"data": {"columns": [{"name": "a", "type": "continuous", "values": [1]}]}, "op": "formula",
               "formula": 'a.to_csv("written-by-a-web-page.csv")'}
    for method, path, body in (("post", "/api/agent/call", {"action": "get_state"}), ("get", "/api/agent/status", None),
                               ("get", "/api/agent/events", None), ("post", "/api/agent/result", {"id": "c1", "ok": True}),
                               ("post", "/api/transform", formula), ("post", "/api/ai/chat", {"messages": []}),
                               ("get", "/api/catalog", None)):
        for headers in (EVIL, {"Origin": "null"}, {"Origin": "http://127.0.0.1:3000"}, {"Sec-Fetch-Site": "cross-site"},
                        {"Sec-Fetch-Site": "same-site"}):
            res = c.request(method, path, json=body, headers=headers)
            assert res.status_code == 403 and "access-control-allow-origin" not in res.headers, (path, headers)
    assert not (tmp_path / "written-by-a-web-page.csv").exists()


def test_the_app_itself_and_programs_are_let_through():
    c = client()
    assert c.get("/api/agent/status", headers=SAME).status_code == 200
    assert c.get("/api/agent/status", headers={"Sec-Fetch-Site": "same-origin"}).status_code == 200
    assert c.get("/api/agent/status").status_code == 200                              # MCP server, curl, scripts
    assert client("http://localhost:8765").post("/api/agent/call", json={"action": "x"},
                                                headers={"Origin": "http://localhost:8765"}).status_code == 200
    assert client("http://[::1]:8765", "::1").get("/api/health", headers={"Origin": "http://[::1]:8765"}).status_code == 200


def test_a_domain_pointed_at_this_computer_is_refused():
    headers = {"Host": "rebind.evil.example:8765", "Origin": "http://rebind.evil.example:8765"}
    assert client().get("/api/agent/status", headers=headers).status_code == 403
    assert client().get("/api/agent/status", headers={"Host": "rebind.evil.example"}).status_code == 403


def test_extra_hosts_and_origins(monkeypatch):
    headers = {"Host": "stats.lab.example", "Origin": "https://stats.lab.example"}
    assert client().get("/api/health", headers=headers).status_code == 403
    monkeypatch.setenv("AUI_ALLOWED_HOSTS", "stats.lab.example")
    assert client().get("/api/health", headers=headers).status_code == 200
    monkeypatch.delenv("AUI_ALLOWED_HOSTS")
    monkeypatch.setenv("AUI_ALLOWED_ORIGINS", "http://127.0.0.1:5000/")
    assert client().get("/api/health", headers={"Origin": "http://127.0.0.1:5000"}).status_code == 200


def test_rules_of_the_guard():
    # a connection that did not arrive on the loopback interface (Docker, a LAN server) may use any name
    assert security.refusal({"host": "box.lab:8765", "origin": "http://box.lab:8765"}, "172.17.0.2", {}) is None
    assert security.refusal({"host": "box.lab:8765", "origin": "http://evil.example"}, "172.17.0.2", {}) == "origin"
    assert security.refusal({"host": "127.0.0.1:8765", "x-forwarded-host": "pub.example",
                             "origin": "https://pub.example"}, "127.0.0.1", {}) is None
    assert security.refusal({"host": "evil.example"}, "::ffff:127.0.0.1", {}) == "host"


# ------------------------------------------------------ the connect endpoints
@pytest.fixture()
def claude_home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    for var, value in {"HOME": home, "USERPROFILE": home, "APPDATA": home / "Roaming", "LOCALAPPDATA": home / "Local",
                       "XDG_CONFIG_HOME": home / ".config"}.items():
        monkeypatch.setenv(var, str(value))
    monkeypatch.delenv("AUI_DESKTOP", raising=False)
    monkeypatch.delenv("AUI_DATA_DIR", raising=False)
    return home


def test_add_status_remove_and_download(claude_home):
    pytest.importorskip("mcp")
    c = client()
    first = c.get("/api/claude/status").json()
    assert first["status"] == "ok" and not first["connected"] and first["command"]["args"] == ["-m", "analysis_ui.mcp_server"]
    assert first["command"]["env"]["AUI_URL"] == BASE and first["claude_code"].startswith("claude mcp add analysis-ui ")
    added = c.post("/api/claude/add", json={}, headers=SAME).json()
    assert added["status"] == "ok" and added["connected"] and added["current"] and len(added["written"]) == 1
    path = Path(added["written"][0])
    assert claude_home in path.parents and json.loads(path.read_text(encoding="utf-8"))["mcpServers"]["analysis-ui"] == added["command"]
    ext = c.get("/api/claude/extension")
    assert ext.status_code == 200 and "analysis-ui.mcpb" in ext.headers["content-disposition"]
    manifest = json.loads(zipfile.ZipFile(io.BytesIO(ext.content)).read("manifest.json"))
    assert manifest["server"]["mcp_config"]["command"] == sys.executable and len(manifest["tools"]) == 42
    removed = c.post("/api/claude/remove", json={}, headers=SAME).json()
    assert removed["status"] == "ok" and not removed["connected"]
    put(path, "{oops")
    broken = c.post("/api/claude/add", json={}, headers=SAME).json()
    assert broken["status"] == "error" and "not valid JSON" in broken["message"] and path.read_text(encoding="utf-8") == "{oops"


def test_connect_endpoints_only_answer_the_app_on_this_computer(claude_home, monkeypatch):
    c = client()
    for path in ("/api/claude/add", "/api/claude/remove"):
        for headers in ({}, EVIL, {"Origin": "null"}, {**SAME, "Sec-Fetch-Site": "cross-site"}):
            assert c.post(path, json={}, headers=headers).status_code == 403, (path, headers)
    for path in ("/api/claude/status", "/api/claude/extension"):
        for headers in (EVIL, {"Sec-Fetch-Site": "cross-site"}, {"Host": "rebind.evil.example"}):
            assert c.get(path, headers=headers).status_code == 403, (path, headers)
    # another computer, even when the server is open to the network and says it accepts any name
    monkeypatch.setenv("AUI_ALLOWED_HOSTS", "*")
    monkeypatch.setenv("AUI_ALLOWED_ORIGINS", "https://evil.example")
    remote = client("http://box.lab:8765", "192.168.1.20")
    assert remote.post("/api/claude/add", json={}, headers={"Origin": "http://box.lab:8765"}).status_code == 403
    assert "computer that runs" in remote.get("/api/claude/status").json()["message"]
    assert c.post("/api/claude/add", json={}, headers=EVIL).status_code == 403        # an allowed origin is not enough
    assert not list(claude_home.rglob(cc.CONFIG_NAME))


# --------------------------------------------- finding the running application
class _Ping(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"app": "analysis-ui", "status": "ok"}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture()
def mcp(tmp_path, monkeypatch):
    pytest.importorskip("mcp")
    from analysis_ui import mcp_server
    monkeypatch.delenv("AUI_URL", raising=False)
    monkeypatch.delenv("AUI_MCP_APP", raising=False)
    monkeypatch.setenv("AUI_DATA_DIR", str(tmp_path / "data"))
    return mcp_server


@pytest.fixture()
def running_app(tmp_path):
    """Something that answers like the desktop application, with its lock file."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Ping)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    data = tmp_path / "data"
    data.mkdir(exist_ok=True)
    (data / desktop.LOCK_NAME).write_text(json.dumps({"pid": 999999, "port": port, "token": "t"}))
    yield port
    server.shutdown()
    server.server_close()


def test_port_of_the_running_application_comes_from_its_lock(mcp, running_app, monkeypatch):
    assert mcp.base_url() == f"http://127.0.0.1:{running_app}" and mcp._desktop_install()
    monkeypatch.setenv("AUI_URL", "http://127.0.0.1:1234/")
    assert mcp.base_url() == "http://127.0.0.1:1234"                     # AUI_URL wins


def test_a_stale_lock_is_ignored(mcp, tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    (data / desktop.LOCK_NAME).write_text(json.dumps({"pid": 999999, "port": desktop.choose_port(base=0, tries=1)}))
    assert mcp.base_url() == mcp.DEFAULT_URL and not mcp._desktop_install()


def test_start_app_opens_the_desktop_application(mcp, monkeypatch):
    monkeypatch.setenv("AUI_MCP_APP", "desktop")
    monkeypatch.setattr(mcp, "DEFAULT_URL", f"http://127.0.0.1:{desktop.choose_port(base=0, tries=1)}")
    assert "Call start_app to open it" in mcp.app_status()
    launched = []
    monkeypatch.setattr(mcp, "_launch_desktop", lambda port=None: launched.append(port))
    monkeypatch.setattr(mcp, "DESKTOP_WAIT", 0.5)
    text = mcp.start_app()
    assert launched == [None] and "not ready yet" in text
    assert mcp._desktop_command() == [mcp._desktop_command()[0], "-m", "analysis_ui.desktop"]


def test_the_frozen_server_starts_the_program_next_to_it(mcp, tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "analysis-ui-mcp"))
    monkeypatch.delenv("APPIMAGE", raising=False)
    assert mcp._desktop_install()
    name = "analysis-ui.exe" if os.name == "nt" else "analysis-ui"
    assert mcp._desktop_command() == [str(tmp_path / name)]


def test_disconnect_used_by_the_uninstaller(claude_home, capsys):
    mine = cc.server_command()
    cc.add_to_claude(mine)
    assert desktop.disconnect_claude() == 0 and "Removed from" in capsys.readouterr().out
    assert not cc.status(mine)["connected"]
    assert desktop.parse_args(["--disconnect-claude"]).disconnect_claude and desktop.parse_args(["--mcp"]).mcp


def test_smoke_check_rejects_noise_on_stdout():
    # flush: Python holds print() back on a pipe unless PYTHONUNBUFFERED is set, and this child then waits for input
    noisy = [sys.executable, "-c", "print('hello', flush=True); import sys; sys.stdin.read()"]
    with pytest.raises(AssertionError, match="not the protocol"):
        desktop.check_mcp_stdio(noisy, BASE, {"a"}, timeout=20)
    with pytest.raises(AssertionError, match="exited with code 3"):
        desktop.check_mcp_stdio([sys.executable, "-c", "import sys; sys.exit(3)"], BASE, {"a"}, timeout=20)
