"""Which web pages may call the HTTP API.

The server has no sign-in, so what protects it is that only this computer can reach it — but the user's web
browser is on this computer too, and any web site it shows can send requests to ``127.0.0.1``. Two rules keep
such pages out of everything under ``/api/``:

* A request a browser sends on behalf of a page names that page in ``Origin`` (or says in ``Sec-Fetch-Site``
  that it comes from somewhere else). Only the app's own page is accepted. Programs that are not browsers
  (the MCP server, scripts, curl) send neither header and are not affected.
* A site can point its own domain name at ``127.0.0.1`` ("DNS rebinding") and then counts as the same origin,
  so a connection that arrives on the loopback interface must also name this computer in ``Host``.

``AUI_ALLOWED_HOSTS`` (comma separated; ``*`` = any) adds names for a server behind a reverse proxy or a
forwarded port; ``AUI_ALLOWED_ORIGINS`` adds other web apps that may call the API.
"""
from __future__ import annotations

import ipaddress
import json
import os
from typing import Mapping
from urllib.parse import urlsplit

LOOPBACK_NAMES = frozenset({"127.0.0.1", "localhost", "::1"})
DENIED = "Not allowed: this request did not come from the Analysis UI app itself."


def _listed(name: str, env: Mapping[str, str]) -> set[str]:
    return {v.strip().lower().rstrip("/") for v in (env.get(name) or "").split(",") if v.strip()}


def allowed_origins(env: Mapping[str, str] | None = None) -> set[str]:
    return _listed("AUI_ALLOWED_ORIGINS", os.environ if env is None else env)


def host_name(host: str) -> str:
    """``localhost:8765`` -> ``localhost``, ``[::1]:80`` -> ``::1``."""
    host = (host or "").strip().lower()
    if host.startswith("["):
        return host[1:].split("]", 1)[0]
    return host.rsplit(":", 1)[0] if host.count(":") == 1 else host


def is_loopback(address: str | None) -> bool:
    if not address:
        return False
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address.lower() == "localhost"
    mapped = getattr(ip, "ipv4_mapped", None)
    return (mapped or ip).is_loopback


def _same_origin(origin: str, headers: Mapping[str, str]) -> bool:
    parts = urlsplit(origin)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return False
    netloc = parts.netloc.lower()
    # a reverse proxy may rewrite Host; a browser page cannot add X-Forwarded-Host without a (refused) preflight
    names = [headers.get("host", ""), headers.get("x-forwarded-host", "").split(",")[0]]
    return netloc in {n.strip().lower() for n in names if n.strip()}


def refusal(headers: Mapping[str, str], server_address: str | None, env: Mapping[str, str] | None = None) -> str | None:
    """Why a request to the API is refused, or None when it is allowed. ``headers`` has lower-case names;
    ``server_address`` is the local address the connection arrived on."""
    env = os.environ if env is None else env
    hosts = _listed("AUI_ALLOWED_HOSTS", env)
    if "*" not in hosts and (hosts or is_loopback(server_address)):
        if host_name(headers.get("host", "")) not in LOOPBACK_NAMES | {host_name(h) for h in hosts}:
            return "host"
    origin = headers.get("origin")
    if origin is not None:
        origin = origin.strip().lower()
        if origin in allowed_origins(env):
            return None
        return None if _same_origin(origin, headers) else "origin"
    # no Origin: a plain GET of a page (an <img>, a link …) on another site still says where it comes from
    if headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
        return "fetch-site"
    return None


def local_app_refusal(headers: Mapping[str, str], client_address: str | None, write: bool) -> str | None:
    """The stricter rule of the endpoints that change files in the user's home folder: the request must come from
    this computer, address it by a loopback name and — when it changes something — be sent by a page of the app
    itself (a browser names the page in ``Origin`` on every POST). No setting loosens this."""
    if not is_loopback(client_address):
        return "remote"
    if host_name(headers.get("host", "")) not in LOOPBACK_NAMES:
        return "host"
    origin = headers.get("origin")
    if origin is not None:
        if not _same_origin(origin.strip().lower(), headers):
            return "origin"
    elif write:
        return "origin"
    if headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
        return "fetch-site"
    return None


class OriginGuard:
    """ASGI middleware that applies :func:`refusal` to ``/api/``. (Plain ASGI, so that the event stream of the
    agent bridge is passed through untouched.)"""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            path = scope.get("path", "")
            root = scope.get("root_path", "")
            if root and path.startswith(root):
                path = path[len(root):]
            if path.startswith("/api/"):
                headers: dict[str, str] = {}
                for k, v in scope.get("headers") or []:
                    name = k.decode("latin-1").lower()
                    # a repeated header cannot be trusted: join, so that it matches nothing
                    headers[name] = (headers[name] + ", " if name in headers else "") + v.decode("latin-1")
                server = scope.get("server") or (None, None)
                if refusal(headers, server[0]):
                    if scope["type"] == "websocket":
                        await send({"type": "websocket.close", "code": 1008})
                        return
                    body = json.dumps({"status": "error", "message": DENIED}).encode("utf-8")
                    await send({"type": "http.response.start", "status": 403,
                                "headers": [(b"content-type", b"application/json"),
                                            (b"content-length", str(len(body)).encode())]})
                    await send({"type": "http.response.body", "body": body})
                    return
        await self.app(scope, receive, send)
