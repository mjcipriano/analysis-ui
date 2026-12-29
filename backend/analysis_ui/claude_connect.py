"""Connecting Claude Desktop (signed in with the user's own Claude account) to this installation.

Claude Desktop starts local MCP servers that are listed in ``claude_desktop_config.json`` or installed as a
desktop extension (``.mcpb``). This module works out the command that starts the MCP server of *this*
installation, merges it into Claude Desktop's configuration without disturbing what else is there, and builds
the extension file. It imports without the ``mcp`` package and without the web server.

Where the configuration is (docs/mcp.md has the sources):

* Windows: ``%APPDATA%\\Claude``; an MSIX / Microsoft Store installation may read a private copy under
  ``%LOCALAPPDATA%\\Packages\\Claude_…\\LocalCache\\Roaming\\Claude`` or a folder under
  ``%LOCALAPPDATA%\\Claude-Data``. Which one a given version reads is not documented reliably, so every one of
  these that exists is kept up to date.
* macOS: ``~/Library/Application Support/Claude``
* Linux (beta): ``~/.config/Claude``
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import re
import shlex
import shutil
import sys
import tempfile
import time
import zipfile
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path, PurePosixPath
from typing import Mapping

from . import __version__

ENTRY = "analysis-ui"
CONFIG_NAME = "claude_desktop_config.json"
MCP_EXE = "analysis-ui-mcp"
_MSIX_PACKAGE = re.compile(r"^(AnthropicPBC\.)?Claude_[a-z0-9]+$", re.IGNORECASE)


class ConfigError(Exception):
    """The configuration cannot be changed safely; the text says why, and nothing was written."""


# ------------------------------------------------------------ where Claude is
def _platform(platform: str | None) -> str:
    platform = platform or sys.platform
    return "windows" if platform.startswith("win") else "mac" if platform == "darwin" else "linux"


def _home(env: Mapping[str, str], system: str) -> Path:
    first, second = ("USERPROFILE", "HOME") if system == "windows" else ("HOME", "USERPROFILE")
    return Path(env.get(first) or env.get(second) or os.path.expanduser("~"))


@dataclass(frozen=True)
class Target:
    path: Path          # the configuration file
    kind: str           # "standard", "store" (MSIX private copy), "claude-data", "local"
    live: bool          # Claude Desktop may read it: "Add" writes it


def _claude_dirs(folder: Path) -> list[Path]:
    try:
        return sorted(d for d in folder.iterdir() if d.is_dir() and _MSIX_PACKAGE.match(d.name))
    except OSError:
        return []


def config_targets(env: Mapping[str, str] | None = None, platform: str | None = None) -> list[Target]:
    """Every configuration file Claude Desktop may read on this computer; the standard one first."""
    env = os.environ if env is None else env
    system = _platform(platform)
    home = _home(env, system)
    if system == "mac":
        return [Target(home / "Library" / "Application Support" / "Claude" / CONFIG_NAME, "standard", True)]
    if system == "linux":
        base = Path(env.get("XDG_CONFIG_HOME") or home / ".config")
        return [Target(base / "Claude" / CONFIG_NAME, "standard", True)]
    roaming = Path(env.get("APPDATA") or home / "AppData" / "Roaming") / "Claude"
    local = Path(env.get("LOCALAPPDATA") or home / "AppData" / "Local")
    others: list[Target] = []
    for package in _claude_dirs(local / "Packages"):
        private = package / "LocalCache" / "Roaming" / "Claude"
        # Windows shows an MSIX application the real %APPDATA%\Claude unless it has a private folder: creating
        # one next to an existing real folder would hide the user's settings from Claude
        others.append(Target(private / CONFIG_NAME, "store", private.is_dir() or not roaming.is_dir()))
    for folder in _claude_dirs(local / "Claude-Data"):
        others.append(Target(folder / CONFIG_NAME, "claude-data", True))
    for folder, kind in ((local / "Claude-Data", "claude-data"), (local / "Claude", "local")):
        if (folder / CONFIG_NAME).is_file():
            others.append(Target(folder / CONFIG_NAME, kind, True))
    standard = Target(roaming / CONFIG_NAME, "standard", roaming.is_dir() or not any(t.live for t in others))
    return [standard, *others]


def claude_found(env: Mapping[str, str] | None = None, platform: str | None = None,
                 applications: Path = Path("/Applications")) -> bool:
    """Is there a sign of Claude Desktop on this computer?"""
    env = os.environ if env is None else env
    system = _platform(platform)
    home = _home(env, system)
    folders = [t.path.parent for t in config_targets(env, platform)]
    if any(d.is_dir() for d in folders):
        return True
    if system == "windows":
        local = Path(env.get("LOCALAPPDATA") or home / "AppData" / "Local")
        return bool(_claude_dirs(local / "Packages") or (local / "AnthropicClaude").is_dir())
    if system == "mac":
        return (applications / "Claude.app").is_dir() or (home / "Applications" / "Claude.app").is_dir()
    return shutil.which("claude-desktop", path=env.get("PATH", "")) is not None


# ------------------------------------------------------------ reading / writing
def _no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"the name “{key}” appears twice")
        out[key] = value
    return out


def read_config(path: Path) -> tuple[dict, str | None]:
    """``(settings, text of the file)``; a missing file is ``({}, None)``."""
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return {}, None
    except OSError as exc:
        raise ConfigError(f"{path} could not be read: {exc}") from None
    try:
        text = raw.decode("utf-8-sig")
        data = json.loads(text, object_pairs_hook=_no_duplicates) if text.strip() else {}
    except ValueError as exc:
        where = f" (line {exc.lineno}, column {exc.colno}: {exc.msg})" if isinstance(exc, json.JSONDecodeError) else f" ({exc})"
        raise ConfigError(f"{path} is not valid JSON{where}. Nothing was changed. Correct the file (or move it "
                          "away) and try again.") from None
    if not isinstance(data, dict) or not isinstance(data.get("mcpServers", {}), dict):
        raise ConfigError(f"{path} does not look like a Claude Desktop configuration (expected an object with "
                          "an object “mcpServers”). Nothing was changed.")
    return data, text


def _serialise(data: dict, like: str | None) -> str:
    """JSON in the style of the file it replaces: indentation, line endings, final newline."""
    indent: str | int = 2
    if like:
        found = re.search(r'\n([ \t]+)"', like)
        if found:
            indent = found.group(1)
    text = json.dumps(data, indent=indent, ensure_ascii=False)
    if like is None or like.endswith("\n"):
        text += "\n"
    return text.replace("\n", "\r\n") if like and "\r\n" in like else text


def _backup(path: Path) -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    for i in range(1, 1000):
        target = path.with_name(f"{path.stem}.backup-{stamp}{'' if i == 1 else f'-{i}'}.json")
        if not target.exists():
            shutil.copy2(path, target)
            return target
    raise ConfigError(f"No backup of {path} could be made. Nothing was changed.")


def _write_atomic(path: Path, text: str) -> None:
    real = Path(os.path.realpath(path))                # keep a symbolic link a link
    real.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=real.parent, prefix=".aui-", suffix=".tmp")        # readable by the user only
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(text.encode("utf-8"))
            fh.flush()
            os.fsync(fh.fileno())
        if real.exists():
            shutil.copymode(real, tmp)
        for attempt in range(5):
            try:
                os.replace(tmp, real)
                return
            except PermissionError:                    # Windows: the file is open for a moment
                if attempt == 4:
                    raise
                time.sleep(0.2)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _apply(changes: list[tuple[Path, dict, str | None]]) -> dict:
    written, backups = [], []
    for path, data, text in changes:
        try:
            if path.exists():
                backups.append(str(_backup(path)))
            _write_atomic(path, _serialise(data, text))
        except OSError as exc:
            done = f" (Already updated: {', '.join(written)}.)" if written else ""
            raise ConfigError(f"{path} could not be written: {exc}{done}") from None
        written.append(str(path))
    return {"written": written, "backups": backups}


def add_to_claude(command: dict, env: Mapping[str, str] | None = None, platform: str | None = None) -> dict:
    """Merge the ``analysis-ui`` entry into every configuration file Claude Desktop may read. Every file is
    checked before the first one is changed; other servers and settings are kept."""
    entry = config_entry(command)
    targets = config_targets(env, platform)
    existing = {t.path: read_config(t.path) for t in targets if t.live or t.path.is_file()}
    # a private copy that does not exist yet starts from the standard file, or Claude would lose what is in it
    seed = next((existing[t.path] for t in targets if existing.get(t.path, ({}, None))[1] is not None), ({}, None))
    changes = []
    for t in targets:
        if not t.live:
            continue
        data, text = existing[t.path] if existing[t.path][1] is not None else seed
        servers = dict(data.get("mcpServers", {}))
        if servers.get(ENTRY) == entry and t.path.is_file():
            continue
        servers[ENTRY] = entry
        changes.append((t.path, {**data, "mcpServers": servers}, text))
    return _apply(changes)


def remove_from_claude(env: Mapping[str, str] | None = None, platform: str | None = None,
                       only_command: str | None = None) -> dict:
    """Take the ``analysis-ui`` entry out again (with ``only_command``: only when it starts that program)."""
    changes = []
    for t in config_targets(env, platform):
        if not t.path.is_file():
            continue
        data, text = read_config(t.path)
        servers = dict(data.get("mcpServers", {}))
        entry = servers.get(ENTRY)
        if entry is None or (only_command and not (isinstance(entry, dict) and _same_path(entry.get("command"), only_command))):
            continue
        del servers[ENTRY]
        changes.append((t.path, {**data, "mcpServers": servers}, text))
    return _apply(changes)


# ------------------------------------------------- the command of this install
def _inside(path: str, folder: str) -> bool:
    path, folder = os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(folder))
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def _same_path(a, b) -> bool:
    return isinstance(a, str) and isinstance(b, str) and os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(b))


def _installed() -> bool:
    try:
        metadata.distribution("analysis-ui")
        return True
    except metadata.PackageNotFoundError:
        return False


def mcp_executable(executable: str, platform: str | None = None) -> Path:
    """The console program next to the desktop application that runs the MCP server."""
    path = Path(executable)
    return path.with_name(MCP_EXE + (".exe" if _platform(platform) == "windows" else ""))


def server_command(env: Mapping[str, str] | None = None, platform: str | None = None, frozen: bool | None = None,
                   executable: str | None = None, url: str | None = None, desktop: bool | None = None) -> dict:
    """How to start the MCP server of this installation: ``{"command", "args", "env", "problem", "warning"}``.
    ``url`` is where a server started from the command line answers (the desktop application is found through its
    lock file instead, because its port may change)."""
    env = os.environ if env is None else env
    system = _platform(platform)
    frozen = bool(getattr(sys, "frozen", False)) if frozen is None else frozen
    executable = executable or sys.executable
    desktop = bool(env.get("AUI_DESKTOP")) if desktop is None else desktop
    out: dict = {"args": [], "env": {}, "problem": None, "warning": None}
    if env.get("AUI_DATA_DIR"):
        out["env"]["AUI_DATA_DIR"] = os.path.abspath(env["AUI_DATA_DIR"])
    if frozen:
        appimage = env.get("APPIMAGE") if system == "linux" else None
        if appimage:                                   # the files inside an AppImage move at every start
            out.update(command=appimage, args=["--mcp"])
        else:
            exe = mcp_executable(executable, platform)
            out["command"] = str(exe)
            if not exe.is_file():
                out["problem"] = f"{exe.name} is missing from this installation. Install Analysis UI again."
            posix = PurePosixPath(executable.replace("\\", "/")).as_posix()
            if system == "mac" and ("/AppTranslocation/" in posix or posix.startswith("/Volumes/")):
                out["warning"] = ("Analysis UI is running from the disk image or a temporary copy. Drag it to the "
                                  "Applications folder, start it from there, then connect.")
            elif _inside(executable, env.get("TEMP") or env.get("TMPDIR") or tempfile.gettempdir()):
                out["warning"] = ("Analysis UI is running from a temporary folder (perhaps straight from a zip "
                                  "file). Unpack or install it first, or the connection will stop working.")
    else:
        python = executable
        if system == "windows" and os.path.basename(python).lower() == "pythonw.exe":
            python = os.path.join(os.path.dirname(python), "python.exe")
        out.update(command=python, args=["-m", "analysis_ui.mcp_server"])
        if not _installed():                           # run from a source folder
            out["env"]["PYTHONPATH"] = str(Path(__file__).resolve().parent.parent)
        if importlib.util.find_spec("mcp") is None:
            out["problem"] = "The “mcp” package is not installed. Run:  pip install \"analysis-ui[mcp]\""
        if desktop:
            out["env"]["AUI_MCP_APP"] = "desktop"      # start_app opens the desktop application
        elif url:
            out["env"]["AUI_URL"] = url
    return out


def config_entry(command: dict) -> dict:
    entry = {"command": command["command"], "args": list(command.get("args") or [])}
    if command.get("env"):
        entry["env"] = dict(command["env"])
    return entry


def claude_code_line(command: dict, platform: str | None = None) -> str:
    """The one-liner for Claude Code."""
    if _platform(platform) == "windows":
        quote = lambda s: f'"{s}"' if re.search(r'[\s&()^;,]', s) else s       # noqa: E731
    else:
        quote = shlex.quote
    parts = ["claude", "mcp", "add", ENTRY, "--scope", "user"]
    for key, value in (command.get("env") or {}).items():
        parts += ["--env", quote(f"{key}={value}")]
    parts += ["--", quote(command["command"]), *map(quote, command.get("args") or [])]
    return " ".join(parts)


def status(command: dict, env: Mapping[str, str] | None = None, platform: str | None = None) -> dict:
    entry = config_entry(command)
    targets = []
    for t in config_targets(env, platform):
        if not (t.live or t.path.is_file()):
            continue
        item = {"path": str(t.path), "kind": t.kind, "live": t.live, "exists": t.path.is_file(), "error": None,
                "entry": None, "current": False}
        try:
            data, _text = read_config(t.path)
        except ConfigError as exc:
            item["error"] = str(exc)
        else:
            found = data.get("mcpServers", {}).get(ENTRY)
            if isinstance(found, dict):
                item["entry"] = {"command": str(found.get("command", "")), "args": [str(a) for a in found.get("args") or []]}
                item["current"] = _same_path(found.get("command"), entry["command"]) and list(found.get("args") or []) == entry["args"]
        targets.append(item)
    live = [t for t in targets if t["live"]]
    return {
        "platform": _platform(platform),
        "claude_found": claude_found(env, platform),
        "connected": any(t["entry"] for t in live),
        "current": bool(live) and all(t["current"] for t in live),
        "targets": targets,
        "command": entry,
        "problem": command.get("problem"),
        "warning": command.get("warning"),
        "claude_code": claude_code_line(command, platform),
    }


# ------------------------------------------------------------ the .mcpb file
def manifest(command: dict, tools: list[dict] | None = None, platform: str | None = None, icon: bool = False) -> dict:
    """The manifest of a desktop extension that starts the program already installed here (MCPB spec 0.3)."""
    system = {"windows": "win32", "mac": "darwin", "linux": "linux"}[_platform(platform)]
    out = {
        "manifest_version": "0.3",
        "name": ENTRY,
        "display_name": "Analysis UI",
        "version": __version__,
        "description": "Statistics and publication-quality graphs: Claude works in the Analysis UI app on this computer.",
        "long_description": "Lets Claude load data into the Analysis UI application installed on this computer, run "
                            "analyses, draw and restyle graphs, build figures and look at them. This file starts that "
                            "installation; it only works on the computer it was made on.",
        "author": {"name": "Analysis UI contributors"},
        "license": "MIT",
        "server": {
            "type": "binary",
            "entry_point": "server/README.txt",
            "mcp_config": {"command": command["command"], "args": list(command.get("args") or []),
                           "env": dict(command.get("env") or {})},
        },
        "compatibility": {"platforms": [system]},
    }
    if tools:
        out["tools"] = tools
    if icon:
        out["icon"] = "icon.png"
    return out


def extension_bytes(command: dict, tools: list[dict] | None = None, platform: str | None = None,
                    icon: Path | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest(command, tools, platform, icon is not None), indent=2))
        z.writestr("server/README.txt",
                   "The MCP server is part of the Analysis UI installation on this computer:\n"
                   f"{command['command']}\nIf you move or reinstall Analysis UI, download the extension again.\n")
        if icon is not None:
            z.write(icon, "icon.png")
    return buf.getvalue()
