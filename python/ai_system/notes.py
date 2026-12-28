"""Notes in the vault: which paths are allowed, their headings, and the links that open them in Obsidian."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Iterator
from urllib.parse import quote

from .files import Refused

MAX_PATH_CHARS = 1024
# Characters Obsidian treats as link syntax cannot address a heading.
LINK_SYNTAX = re.compile(r"[#|^\[\]]")


_HEADING = re.compile(r" {0,3}(#{1,6})[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*")
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")


@dataclass(frozen=True)
class Target:
    """An approved destination: a vault-relative note, optionally one heading."""
    relative_note: str
    heading: str | None = None


def valid_relative(relative: Any) -> bool:
    if not isinstance(relative, str) or not relative or len(relative) > MAX_PATH_CHARS:
        return False
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in relative) or "\\" in relative:
        return False
    parts = PurePosixPath(relative).parts
    return (not relative.startswith("/") and relative.endswith(".md") and len(relative) > 3
            and all(part not in ("", ".", "..") for part in parts)
            and "/".join(parts) == relative)


def resolve_note(vault: Path, relative: str) -> Path | None:
    """Return the note's resolved path, or None when it is missing or not allowed."""
    if not valid_relative(relative):
        return None
    try:
        root = Path(vault).resolve(strict=True)
        resolved = (root / relative).resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if not resolved.is_relative_to(root) or not resolved.is_file():
        return None
    return resolved


def vault_uri(vault: Path) -> str:
    return f"obsidian://open?vault={quote(Path(vault).name, safe='')}"


def target_uri(vault: Path, target: Target) -> str:
    """Obsidian URI from typed parts; the heading separator is percent-encoded."""
    if not valid_relative(target.relative_note):
        raise ValueError("invalid note path")
    file = target.relative_note[:-3]
    if target.heading is not None:
        if not target.heading or LINK_SYNTAX.search(target.heading):
            raise ValueError("invalid heading")
        file += "#" + target.heading
    return f"{vault_uri(vault)}&file={quote(file, safe='')}"


def ensure_inside(vault: Path, path: Path) -> None:
    root = vault.resolve()
    parent = path.parent
    while not parent.exists():
        parent = parent.parent
    if not parent.resolve().is_relative_to(root):
        raise Refused("unsafe_path")


def outline(text: str) -> Iterator[tuple[str, int, str]]:
    """Each line with its heading level and name. Level 0 is other text; -1 is frontmatter and code, where `#` and
    `- [ ]` mean nothing."""
    lines, start, fence = text.splitlines(), 0, ""
    if lines and lines[0].strip() == "---":
        start = next((n + 1 for n, line in enumerate(lines[1:], 1) if line.strip() in ("---", "...")), 0)
    for number, line in enumerate(lines):
        marker = _FENCE.fullmatch(line) if number >= start else None
        if number < start or fence or marker:
            if marker and not fence:
                fence = marker[1]
            elif marker and marker[1].startswith(fence) and not marker[2].strip():
                fence = ""
            yield line, -1, ""
        else:
            heading = _HEADING.fullmatch(line)
            yield line, len(heading[1]) if heading else 0, heading[2] if heading else ""


def note_headings(path: Path) -> list[str]:
    """The headings a link can point to."""
    found = [name for _, level, name in outline(path.read_text(encoding="utf-8", errors="replace")) if level > 0]
    return list(dict.fromkeys(name for name in found if name and not LINK_SYNTAX.search(name)))
