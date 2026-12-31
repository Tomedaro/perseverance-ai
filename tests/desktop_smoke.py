#!/usr/bin/env python3
"""What START tells Hyprland, against a stand-in `hyprctl`, with real desktop entries in a scratch folder.

The dispatch lines were seen to work on the user's version of Hyprland (evidence of changes 0013 and 0024).
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from unittest import mock

SCRATCH = tempfile.TemporaryDirectory()
HOME, SYSTEM = Path(SCRATCH.name) / "home", Path(SCRATCH.name) / "system"
os.environ.update(XDG_DATA_HOME=str(HOME), XDG_DATA_DIRS=str(SYSTEM))  # Gio reads them once, when it is loaded
for entry, lines in {HOME / "anki": "Name=Anki\nStartupWMClass=Anki\nSingleMainWindow=true", HOME / "hidden": "Name=Hidden\nNoDisplay=true",
                     SYSTEM / "anki": "Name=Shadowed", SYSTEM / "hidden": "Name=Hidden later", SYSTEM / "zen": "Name=Zen",
                     SYSTEM / "notes": "Name=Notes"}.items():
    path = entry.parent / "applications" / f"{entry.name}.desktop"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"[Desktop Entry]\nType=Application\n{lines}\nExec=sh %U\n[Desktop Action new]\nName=No\nExec=sh\n", encoding="utf-8")

from ai_system import desktop, start  # noqa: E402
from ai_system.desktop import HyprDesktop, installed_apps  # noqa: E402
from ai_system.kits import DesktopApp, Kit, Step  # noqa: E402
from today_smoke import FakeDesktop  # noqa: E402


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
    asked = {name for name in vars(start.Desktop) if not name.startswith("_")}
    assert asked <= set(dir(HyprDesktop)), asked - set(dir(HyprDesktop))
    assert asked - {"classes_on"} <= set(dir(FakeDesktop)), asked - set(dir(FakeDesktop))


def test_windows_come_latest_first_and_only_of_that_application() -> None:
    desktop, _ = hyprland({"clients": json.dumps(CLIENTS)})
    assert desktop.windows("zen.desktop") == [start.Window("0xa2", "2"), start.Window("0xa1", "5")]
    assert desktop.windows("anki.desktop") == [start.Window("0xb1", "2"), start.Window("0xb2", "2")]
    assert desktop.classes_on("2") == ["anki", "zen"] and desktop.classes_on("9") == []
    assert desktop.single_window("anki.desktop") and not desktop.single_window("zen.desktop")


def test_a_window_on_the_scratchpad_does_not_hide_the_others() -> None:
    """Hyprland 0.57 gives a special workspace no id. One such window made every START fail (31 December 2026)."""
    special = {"address": "special:special", "type": "special", "name": "special:special"}
    desktop, sent = hyprland({"clients": json.dumps([{**client("chatgpt", 0, "0xc1", 0), "workspace": special}, *CLIENTS, {**client("notes", 0, "0xd1", 5), "workspace": special}])})
    assert desktop.windows("zen.desktop") == [start.Window("0xa2", "2"), start.Window("0xa1", "5")] and desktop.classes_on("2") == ["anki", "zen"]
    session = start.Session(Kit(("French",), (Step("app", "notes.desktop", "Notes"),), workspace=4), desktop)
    session.enter()
    assert session.run_steps(session.kit.steps) == () and sent[-1] == \
        'hl.dsp.window.move({ workspace = "4", follow = false, window = "address:0xd1" })', sent  # it comes to the task from there


def test_applications_are_those_of_a_menu_and_the_users_own_entry_wins() -> None:
    found = installed_apps()  # Nixpkgs' Gio adds the machine's own applications
    assert found["anki.desktop"] == DesktopApp("anki.desktop", "Anki", "Anki") and found["zen.desktop"].name == "Zen", found
    assert "hidden.desktop" not in found


def test_moves_and_jumps() -> None:
    desktop, sent = hyprland({"activeworkspace": '{"id": 7}'})
    assert desktop.enter_empty_workspace() == "7"
    desktop.go_to("4")
    desktop.focus("0xa1")
    desktop.move("0xa1", "4")
    assert sent == ['hl.dsp.focus({ workspace = "empty" })', "hl.dsp.focus({ workspace = 4 })", 'hl.dsp.focus({ window = "address:0xa1" })',
                    'hl.dsp.window.move({ workspace = "4", follow = false, window = "address:0xa1" })'], sent


def test_a_note_is_opened_and_gone_to() -> None:
    """Hyprland leaves him where he is when Obsidian opens something on another workspace."""
    handler = mock.Mock(get_id=lambda: "notes.desktop")
    for clients, focused in (([client("notes", 6, "0xd1", 1)], ['hl.dsp.focus({ window = "address:0xd1" })']), ([], []), ("broken", [])):
        stand_in, sent = hyprland({"clients": json.dumps(clients)})
        opened: list[str] = []
        with mock.patch.object(desktop, "HyprDesktop", lambda stand_in=stand_in: stand_in), mock.patch.object(desktop, "launch_uri", opened.append), \
                mock.patch.object(desktop.Gio.AppInfo, "get_default_for_uri_scheme", lambda scheme: handler if scheme == "obsidian" else None):
            desktop.show_uri("obsidian://open?vault=V&file=N")
            desktop.show_uri("https://a.example")
        assert (opened, sent) == (["obsidian://open?vault=V&file=N", "https://a.example"], focused), (opened, sent)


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
