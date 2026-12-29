#!/usr/bin/env python3
"""Gives the phone the present pages and scripts, through the synced vault: the phone takes them by itself (ADR 0028).

  publish.py [VAULT]     nothing is written when nothing changed

`Perseverance/Phone/app/release` is signed: whoever can write into the vault still cannot make Tasker run something. The key
stays on this laptop, in the private state folder. Without it a new one is made, which needs one more import on the phone.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import build

sys.path.insert(0, str(build.HERE.parent / "python"))
from ai_system import settings  # noqa: E402
from ai_system.files import replace_file  # noqa: E402

PUBLIC = build.HERE / "key.pub"


def openssl(*args: str, given: bytes = b"") -> bytes:
    return subprocess.run(["openssl", *args], input=given, stdout=subprocess.PIPE, check=True).stdout


def key(state: Path) -> Path:
    path = state / "phone-key.pem"
    if not path.is_file():
        state.mkdir(parents=True, exist_ok=True, mode=0o700)
        made = openssl("genrsa", "2048")
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as file:
            file.write(made)
    return path


def public(path: Path) -> str:
    return openssl("rsa", "-in", str(path), "-noout", "-modulus").decode().strip().partition("=")[2].lower()


def signed(files: list[str], version: int, private: Path) -> str:
    body = "\n".join([json.dumps({"version": version, "shell": build.SHELL}), *files])
    return openssl("dgst", "-sha256", "-sign", str(private), given=body.encode("ascii")).hex() + "\n" + body + "\n"


def publish(vault: Path, private: Path, version: int) -> bool:
    folder, setup = vault / "Perseverance/Phone/app", vault / "Workshop/Phone setup"
    project = build.project()
    if not (setup / build.PROJECT.name).is_file() or (setup / build.PROJECT.name).read_bytes() != project:
        replace_file(setup / build.PROJECT.name, project.decode())
    files = build.release(json.loads((setup / "Obsidian/folders.json").read_text(encoding="utf-8")))
    old = (folder / "release").read_text().splitlines()[1:] if (folder / "release").is_file() else []
    if old and old[1:] == files and json.loads(old[0])["shell"] == build.SHELL:
        return False
    replace_file(folder / "release", signed(files, version, private))
    replace_file(folder / "latest", f"{version}\n")
    return True


def main() -> int:
    vault = Path(sys.argv[1]) if sys.argv[1:] else settings.VAULT
    private = key(settings.state_dir())
    if not PUBLIC.is_file() or PUBLIC.read_text().strip() != public(private):
        print("phone-catch/key.pub is not the key of this laptop. To take the one of this laptop:\n"
              f"  openssl rsa -in {private} -noout -modulus | cut -d= -f2 | tr A-F a-f > {PUBLIC}\nthen build.py, and one import on the phone.", file=sys.stderr)
        return 1
    if build.shell_mark() != build.SHELL_MARK:
        print("Tasker's own part changed: raise SHELL in build.py.", file=sys.stderr)
        return 1
    print("Published." if publish(vault, private, int(time.time())) else "The phone has this already, or gets it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
