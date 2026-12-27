#!/usr/bin/env python3
"""What START tells Hyprland, against a stand-in `hyprctl` (change 0026).

The dispatch lines were seen to work on the user's version of Hyprland (evidence of changes 0013 and 0024). Gio, which
finds applications, is replaced: the development shell does not have it.
"""
from __future__ import annotations

import json
import sys
import types
from unittest import mock

from ai_system import today
from today_smoke import FakeDesktop

APPS = {"anki.desktop": ("anki", True), "zen.desktop": (None, False)}


class DesktopAppInfo:
    def __init__(self, app_id: str) -> None:
        self.wm_class, self.single = APPS[app_id]

    @classmethod
    def new(cls, app_id: str) -> DesktopAppInfo | None:
        return cls(app_id) if app_id in APPS else None

    def get_startup_wm_class(self) -> str | None:
        return self.wm_class

    def get_boolean(self, key: str) -> bool:
        return self.single and key == "SingleMainWindow"


repository = types.SimpleNamespace(Gio=types.SimpleNamespace(DesktopAppInfo=DesktopAppInfo), GLib=types.SimpleNamespace(Error=OSError))
with mock.patch.dict(sys.modules, {"gi": types.SimpleNamespace(require_version=lambda *_: None, repository=repository), "gi.repository": repository}):
    from ai_system.desktop import HyprDesktop


def client(wm_class: str, workspace: int, address: str, used: int) -> dict:
    return {"class": wm_class, "workspace": {"id": workspace}, "address": address, "focusHistoryID": used, "title": "private"}


CLIENTS = [client("zen", 5, "0xa1", 3), client("Zen", 2, "0xa2", 1), client("anki", 2, "0xb1", 0), client("anki", 2, "0xb2", 2), client("zen", 2, "x; exec", 4)]


def hyprland(answers: dict[str, str]) -> tuple[HyprDesktop, list[str]]:
    desktop, sent = HyprDesktop(), []

    def run(argv: list[str]) -> str:
        assert argv[0] == "hyprctl"
        if argv[1] == "dispatch":
            sent.append(argv[2])
        return answers.get(argv[1], "ok\n")

    desktop._run = run
    return desktop, sent


def test_every_desktop_can_do_what_start_asks() -> None:
    asked = {name for name in vars(today.Desktop) if not name.startswith("_")}
    assert asked <= set(dir(HyprDesktop)), asked - set(dir(HyprDesktop))
    assert asked - {"classes_on"} <= set(dir(FakeDesktop)), asked - set(dir(FakeDesktop))


def test_windows_come_latest_first_and_only_of_that_application() -> None:
    desktop, _ = hyprland({"clients": json.dumps(CLIENTS)})
    assert desktop.windows("zen.desktop") == [today.Window("0xa2", "2"), today.Window("0xa1", "5")]
    assert desktop.windows("anki.desktop") == [today.Window("0xb1", "2"), today.Window("0xb2", "2")]
    assert desktop.classes_on("2") == ["anki", "zen"] and desktop.classes_on("9") == []
    assert desktop.single_window("anki.desktop") and not desktop.single_window("zen.desktop")


def test_moves_and_jumps() -> None:
    desktop, sent = hyprland({"activeworkspace": '{"id": 7}'})
    assert desktop.enter_empty_workspace() == "7"
    desktop.go_to("4")
    desktop.focus("0xa1")
    desktop.move("0xa1", "4")
    assert sent == ['hl.dsp.focus({ workspace = "empty" })', "hl.dsp.focus({ workspace = 4 })", 'hl.dsp.focus({ window = "address:0xa1" })',
                    'hl.dsp.window.move({ workspace = "4", follow = false, window = "address:0xa1" })'], sent


def test_refusals_can_be_shown_to_the_user() -> None:
    refusing, _ = hyprland({"dispatch": "error: no such workspace"})
    broken, _ = hyprland({"clients": "not json", "activeworkspace": "{}"})
    for refused in (lambda: refusing.go_to("4"), broken.active_workspace, lambda: broken.classes_on("2"), lambda: broken.windows("gone.desktop")):
        try:
            refused()
        except RuntimeError:
            continue
        raise AssertionError("a failure went unnoticed")


def main() -> None:
    for name, value in sorted(globals().items()):
        if name.startswith("test_") and callable(value):
            value()
            print(f"PASS {name}")


if __name__ == "__main__":
    main()
