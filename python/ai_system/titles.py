"""The title of a page he caught (ADR 0023): one visit, only to read what the page calls itself.

The site sees the visit, as when he opens it himself, but no cookie and no name. Only addresses on the open internet are
asked: a link to a router or another device at home stays a link. Nothing but the title is kept.
"""
from __future__ import annotations

import html
import http.client
import ipaddress
import re
import socket
import ssl
import time
import unicodedata
from urllib.parse import urljoin, urlsplit

from .files import Refused, one_line

MAX_BYTES = 1024 * 1024
MAX_TITLE = 160
MAX_HOPS = 5
SECONDS = 10       # for one answer
ALL_SECONDS = 25   # for the whole visit, however slowly it drips
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; Perseverance; reads one title)", "Accept": "text/html",
           "Accept-Language": "en", "Accept-Encoding": "identity", "Connection": "close"}
_TITLE = re.compile(rb"<title[^>]*>(.*?)</title", re.IGNORECASE | re.DOTALL)
_CHARSET = re.compile(rb"<meta[^>]+charset=[\"']?([\w-]+)", re.IGNORECASE)


def _open_address(host: str, port: int) -> str:
    """An address of the host, when all it has are public. The connection then goes to this one and no other."""
    try:
        found = {info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    except (OSError, UnicodeError) as error:
        raise Refused("page_unreachable") from error
    if not found or not all(ipaddress.ip_address(a.partition("%")[0]).is_global for a in found):
        raise Refused("page_not_public")
    return sorted(found, key=lambda a: ":" in a)[0]  # IPv4 first: not every connection has the other


def _ask(url: str, until: float) -> tuple[int, str, str, bytes]:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.port not in (None, 80, 443):
        raise Refused("page_not_public")
    secure = parts.scheme == "https"
    port = parts.port or (443 if secure else 80)
    plain = socket.create_connection((_open_address(parts.hostname, port), port), timeout=SECONDS)
    try:
        connection = http.client.HTTPConnection(parts.hostname, port, timeout=SECONDS)
        connection.sock = ssl.create_default_context().wrap_socket(plain, server_hostname=parts.hostname) if secure else plain
        connection.request("GET", (parts.path or "/") + (f"?{parts.query}" if parts.query else ""), headers=HEADERS)
        reply = connection.getresponse()
        body = b""
        while reply.status == 200 and len(body) < MAX_BYTES and not _TITLE.search(body) and (part := reply.read1(32 * 1024)):
            body += part
            if time.monotonic() > until:
                raise TimeoutError
        return reply.status, reply.headers.get("Location", ""), reply.headers.get("Content-Type", ""), body
    finally:
        plain.close()


def read_title(body: bytes, kind: str) -> str:
    match = _TITLE.search(body)
    if not match:
        return ""
    named = re.search(r"charset=[\"']?([\w-]+)", kind) or _CHARSET.search(body[:4096])
    charset = (named[1] if isinstance(named[1], str) else named[1].decode("ascii")) if named else "utf-8"
    try:
        text = match[1].decode(charset, "replace")
    except LookupError:
        text = match[1].decode("utf-8", "replace")
    # A page chooses its title: no character that reorders or hides what stands beside it.
    text = "".join(" " if c.isspace() else c for c in html.unescape(text) if c.isspace() or unicodedata.category(c)[0] != "C")
    return one_line(text, MAX_TITLE)


def fetch(url: str) -> str:
    """The title, or "" for a page without one. `Refused` when it could not be asked."""
    until = time.monotonic() + ALL_SECONDS
    try:
        for _ in range(MAX_HOPS):
            status, there, kind, body = _ask(url, until)
            if status in (301, 302, 303, 307, 308) and there:
                url = urljoin(url, there)
                continue
            if status != 200 or not kind.startswith(("text/html", "application/xhtml")):
                raise Refused("page_without_title")
            return read_title(body, kind)
    except (OSError, http.client.HTTPException, ValueError) as error:
        raise Refused("page_unreachable") from error
    raise Refused("page_without_title")
