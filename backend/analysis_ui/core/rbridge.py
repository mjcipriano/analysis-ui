"""A small pool of persistent R worker processes.

Each worker is ``Rscript r/worker.R``. Requests and replies travel through
temporary JSON files; only the file path and a sentinel line go over the
pipes, so chatter that R packages print can never corrupt a reply.
"""
from __future__ import annotations

import functools
import json
import logging
import os
import queue
import shutil
import subprocess
import tempfile
import threading
import uuid
from pathlib import Path
from typing import Any

from .errors import AnalysisError

log = logging.getLogger("analysis_ui.r")

R_DIR = Path(__file__).resolve().parent.parent / "r"
SHARED_DIR = Path(__file__).resolve().parent.parent / "shared"
DEFAULT_TIMEOUT = float(os.environ.get("AUI_R_TIMEOUT", "120"))
POOL_SIZE = int(os.environ.get("AUI_R_WORKERS", "2"))
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)      # Windows: no console window for a child of a GUI app


class RUnavailable(AnalysisError):
    pass


def app_dir() -> Path | None:
    """The folder of the desktop application (``AUI_APP_DIR``, or the folder of a frozen executable)."""
    import sys
    if os.environ.get("AUI_APP_DIR"):
        return Path(os.environ["AUI_APP_DIR"])
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return None


def _exe(platform: str) -> str:
    return "Rscript.exe" if platform.startswith("win") else "Rscript"


def bundled_r_home(app: Path | None, platform: str | None = None) -> Path | None:
    """The R that ships inside the desktop application (``<app>/R``; in a macOS bundle also ``Resources/R``)."""
    import sys
    platform = platform or sys.platform
    if app is None:
        return None
    for home in (Path(app) / "R", Path(app).parent / "Resources" / "R"):
        if (home / "bin" / _exe(platform)).is_file():
            return home
    return None


def _version_key(path: Path) -> tuple:
    import re
    return tuple(int(n) for n in re.findall(r"\d+", path.name))


def _windows_registry_homes() -> list[Path]:          # pragma: no cover  (Windows only)
    homes: list[Path] = []
    try:
        import winreg
    except ImportError:
        return homes
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for key in (r"SOFTWARE\R-core\R64", r"SOFTWARE\R-core\R"):
            try:
                with winreg.OpenKey(root, key) as k:
                    homes.append(Path(winreg.QueryValueEx(k, "InstallPath")[0]))
            except OSError:
                continue
    return homes


def standard_r_locations(platform: str | None = None, env: dict | None = None, root: Path | None = None) -> list[Path]:
    """Where R installers put ``Rscript`` on this platform, best candidate first. ``root`` replaces the file
    system root (tests)."""
    import sys
    platform = platform or sys.platform
    env = os.environ if env is None else env

    def at(p: str | Path) -> Path:
        p = Path(p)
        return p if root is None else Path(root) / str(p).replace(":", "").replace("\\", "/").lstrip("/")

    out: list[Path] = []
    if platform.startswith("win"):
        if root is None:
            out += [h / "bin" / "Rscript.exe" for h in _windows_registry_homes()]
        bases = [env.get("ProgramFiles") or r"C:\Program Files", env.get("ProgramW6432") or "",
                 str(Path(env.get("LOCALAPPDATA") or "") / "Programs") if env.get("LOCALAPPDATA") else ""]
        seen = set()
        for base in bases:
            if not base or base in seen:
                continue
            seen.add(base)
            try:
                homes = sorted((d for d in (at(base) / "R").glob("R-*") if d.is_dir()), key=_version_key, reverse=True)
            except OSError:
                homes = []
            out += [h / "bin" / "Rscript.exe" for h in homes]
    elif platform == "darwin":
        out += [at(p) for p in ("/Library/Frameworks/R.framework/Resources/bin/Rscript", "/opt/homebrew/bin/Rscript",
                                "/usr/local/bin/Rscript", "/opt/local/bin/Rscript")]
    else:
        out += [at(p) for p in ("/usr/bin/Rscript", "/usr/local/bin/Rscript", "/opt/R/current/bin/Rscript")]
    return out


def find_rscript(app: Path | None = None, env: dict | None = None, platform: str | None = None,
                 root: Path | None = None, which=shutil.which) -> tuple[str | None, str]:
    """``(path of Rscript, where it was found)``. Order: the ``AUI_RSCRIPT`` setting, the R bundled with the
    desktop application, ``Rscript`` on the PATH, the standard install locations of the platform."""
    import sys
    env = os.environ if env is None else env
    platform = platform or sys.platform
    if env.get("AUI_RSCRIPT"):
        return env["AUI_RSCRIPT"], "setting"
    home = bundled_r_home(app, platform)
    if home is not None:
        return str(home / "bin" / _exe(platform)), "bundled"
    if env.get("AUI_NO_SYSTEM_R"):                     # tests and the smoke test of a build without R
        return None, "none"
    found = which("Rscript")
    if found:
        return found, "path"
    for cand in standard_r_locations(platform, env, root):
        if cand.is_file():
            return str(cand), "standard"
    return None, "none"


@functools.lru_cache(maxsize=1)
def _located() -> tuple[str | None, str]:
    return find_rscript(app_dir())


def rscript_path() -> str | None:
    if os.environ.get("AUI_RSCRIPT"):                  # the setting is read every time (tests change it)
        return os.environ["AUI_RSCRIPT"]
    return _located()[0]


def r_source() -> str:
    """Where the R in use was found: ``setting``, ``bundled``, ``path``, ``standard`` or ``none``."""
    return "setting" if os.environ.get("AUI_RSCRIPT") else _located()[1]


def r_environment(base: dict | None = None) -> dict:
    """The environment of an R process. A bundled R only ever sees its own library (the user's R library is
    neither needed nor touched); an R of the system does not inherit the library path of a frozen application."""
    import sys
    env = dict(os.environ if base is None else base)
    if getattr(sys, "frozen", False):                  # PyInstaller points these at its own folder
        for var in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):
            orig = env.pop(var + "_ORIG", None)
            if orig:
                env[var] = orig
            else:
                env.pop(var, None)
    home = bundled_r_home(app_dir()) if r_source() == "bundled" else None
    if home is not None:
        env["R_HOME"] = str(home)
        env["R_LIBS"] = str(home / "library")
        env["R_LIBS_USER"] = "NULL"                    # R >= 4.2: no user library
        env["R_LIBS_SITE"] = "NULL"
        for var in ("R_PROFILE_USER", "R_ENVIRON_USER", "R_PROFILE", "R_ENVIRON"):
            env.pop(var, None)
    fonts = Path(__file__).resolve().parent.parent / "fonts"
    if fonts.is_dir():
        env["AUI_FONT_DIR"] = str(fonts)
    import matplotlib                                  # DejaVu, offered as a graph font, comes with it
    env["AUI_DEJAVU_DIR"] = str(Path(matplotlib.get_data_path()) / "fonts" / "ttf")
    return env


def r_missing_hint() -> str:
    """For the desktop application: how to get the R features (empty elsewhere)."""
    if not os.environ.get("AUI_DESKTOP"):
        return ""
    import sys
    full = " or use the “Full” Windows installer, which includes R" if sys.platform.startswith("win") else ""
    return ("To add them, install R (https://cran.r-project.org) and run the “install_r_packages” helper "
            f"that comes with the application{full}; then restart Analysis UI.")


class _Worker:
    def __init__(self):
        exe = rscript_path()
        if not exe:
            raise RUnavailable(
                ("R is not installed (Rscript was not found), so analyses and "
                 "graphs that use the R engine are unavailable. " + r_missing_hint()).strip())
        self.tmp = Path(tempfile.mkdtemp(prefix="aui-r-"))
        env = r_environment()
        env["AUI_R_DIR"] = str(R_DIR)
        env["AUI_SHARED_DIR"] = str(SHARED_DIR)
        # a UTF-8 locale so that µ, ρ, − ... survive in labels and tables
        if os.name != "nt" and "UTF-8" not in (env.get("LC_ALL") or env.get("LC_CTYPE") or env.get("LANG") or "").upper().replace("UTF8", "UTF-8"):
            env["LC_ALL"] = "C.UTF-8"
        self.proc = subprocess.Popen(
            [exe, "--vanilla", str(R_DIR / "worker.R")],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace", bufsize=1, env=env, cwd=str(self.tmp),
            creationflags=NO_WINDOW)
        self.lines: "queue.Queue[str | None]" = queue.Queue()
        self.stderr_tail: list[str] = []
        threading.Thread(target=self._pump_out, daemon=True).start()
        threading.Thread(target=self._pump_err, daemon=True).start()

    def _pump_out(self):
        assert self.proc.stdout
        for line in self.proc.stdout:
            self.lines.put(line.rstrip("\n"))
        self.lines.put(None)

    def _pump_err(self):
        assert self.proc.stderr
        for line in self.proc.stderr:
            self.stderr_tail.append(line.rstrip("\n"))
            del self.stderr_tail[:-40]

    def alive(self) -> bool:
        return self.proc.poll() is None

    def kill(self):
        try:
            self.proc.kill()
        except Exception:  # pragma: no cover
            pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    def call(self, request: dict, timeout: float) -> dict:
        rid = uuid.uuid4().hex
        req_path = self.tmp / f"{rid}.req.json"
        out_path = self.tmp / f"{rid}.out.json"
        request = dict(request, id=rid, out=str(out_path))
        req_path.write_text(json.dumps(request, allow_nan=False), encoding="utf-8")
        try:
            assert self.proc.stdin
            self.proc.stdin.write(str(req_path) + "\n")
            self.proc.stdin.flush()
            sentinel = f"@@AUI-DONE {rid}"
            while True:
                try:
                    line = self.lines.get(timeout=timeout)
                except queue.Empty:
                    self.kill()
                    raise AnalysisError(
                        f"The R engine did not finish within {int(timeout)} seconds and was stopped.")
                if line is None:
                    tail = "\n".join(self.stderr_tail[-8:])
                    raise AnalysisError("The R engine stopped unexpectedly.\n" + tail)
                if line == sentinel:
                    break
            return json.loads(out_path.read_text(encoding="utf-8"))
        finally:
            for p in (req_path, out_path):
                try:
                    p.unlink()
                except OSError:
                    pass


class RPool:
    def __init__(self, size: int = POOL_SIZE):
        self.size = max(1, size)
        self._idle: "queue.LifoQueue[_Worker]" = queue.LifoQueue()
        self._count = 0
        self._lock = threading.Lock()

    def _acquire(self) -> _Worker:
        while True:
            try:
                w = self._idle.get_nowait()
            except queue.Empty:
                break
            if w.alive():
                return w
            with self._lock:
                self._count -= 1
        with self._lock:
            if self._count < self.size:
                self._count += 1
                create = True
            else:
                create = False
        if create:
            try:
                return _Worker()
            except Exception:
                with self._lock:
                    self._count -= 1
                raise
        w = self._idle.get()
        if not w.alive():
            with self._lock:
                self._count -= 1
            return self._acquire()
        return w

    def _release(self, w: _Worker):
        if w.alive():
            self._idle.put(w)
        else:
            with self._lock:
                self._count -= 1

    def call(self, request: dict, timeout: float | None = None) -> Any:
        w = self._acquire()
        try:
            reply = w.call(request, timeout or DEFAULT_TIMEOUT)
        finally:
            self._release(w)
        if reply.get("status") != "ok":
            msg = reply.get("message") or "Unknown R error"
            if isinstance(msg, list):
                msg = "\n".join(str(m) for m in msg)
            raise AnalysisError(str(msg).strip())
        result = reply.get("result")
        if request.get("kind") == "analysis":
            from ..graphs.svgtext import outline_results      # plots drawn without cairo
            outline_results(result)
        return result

    def warm(self):
        """Start one worker in the background so the first request is fast."""
        def _go():
            try:
                self.call({"kind": "ping"}, timeout=60)
            except Exception as exc:  # pragma: no cover
                log.info("R warm-up failed: %s", exc)
        threading.Thread(target=_go, daemon=True).start()

    def shutdown(self):
        while True:
            try:
                self._idle.get_nowait().kill()
            except queue.Empty:
                break


_pool: RPool | None = None
_info: dict | None = None


def pool() -> RPool:
    global _pool
    if _pool is None:
        import atexit
        _pool = RPool()
        atexit.register(_pool.shutdown)
    return _pool


def r_info() -> dict:
    """``{"available": bool, "version": str, "packages": {name: bool}}``"""
    global _info
    if _info is None:
        if not rscript_path():
            _info = {"available": False, "version": None, "packages": {}}
        else:
            try:
                _info = dict(pool().call({"kind": "info"}, timeout=90), available=True)
            except Exception as exc:
                log.warning("R is installed but the worker failed: %s", exc)
                _info = {"available": False, "version": None, "packages": {}, "error": str(exc)}
    return _info


def r_has(*packages: str) -> bool:
    info = r_info()
    return bool(info["available"]) and all(info["packages"].get(p) for p in packages)
