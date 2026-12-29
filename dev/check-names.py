#!/usr/bin/env python3
"""Every `panel.X` in a view, and every `root.X` in shell.qml, must be something the shell has.

Qt's checker cannot see these: `panel` is a `var`. Giving it a type does not help much, because the checker loses the type
inside most nested items (tried on 2026-12-29: 4 of 16 misspellings were found).
"""
import re
import sys
from pathlib import Path

folder = Path(sys.argv[1])
shell = (folder / "shell.qml").read_text(encoding="utf-8")
MEMBER = re.compile(r"^    (?:(?:readonly |required |default )*property (?:alias |[\w<>]+ )|function |signal )(\w+)", re.MULTILINE)
members = set(MEMBER.findall(shell))
unknown = []
for path in sorted(folder.glob("*.qml")):
    owner = "root" if path.name == "shell.qml" else "panel"
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        code = re.sub(r"(?<!:)//.*", "", line)
        unknown += [f"{path.name}:{number} {owner}.{name}" for name in re.findall(rf"\b{owner}\.(\w+)", code) if name not in members]
if len(members) < 50:
    sys.exit("[fail] shell.qml is written in another way: check-names.py no longer finds its members")
if unknown:
    sys.exit("\n".join(unknown) + "\n[fail] the shell has nothing with these names")
print("[ok] names of the shell")
