"""Start's desktop actions on Hyprland (changes 0013, 0014, 0024), without a GUI toolkit.

argv only, never a shell. Every failure becomes RuntimeError so Start can list it and retry
just that step. Desktop entries and URI handlers come from Gio; windows are moved with hyprctl.
Of a window only its class, workspace and address are used, never its title.
"""
from __future__ import annotations

import contextlib
import json
import re
import subprocess

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

from .kits import MAX_KIT_NAME, DesktopApp  # noqa: E402
from .start import Window  # noqa: E402


def launch_uri(uri: str) -> None:
    """Open a URI with its default handler; raises RuntimeError when the desktop refuses it."""
    try:
        if not Gio.AppInfo.launch_default_for_uri(uri, None):
            raise RuntimeError("open failed")
    except GLib.Error as error:
        raise RuntimeError("open failed") from error


def show_uri(uri: str) -> None:
    """Open a URI and go to where it opened. Hyprland leaves him where he is when an application on another workspace shows
    something, so a press on NOTE seemed to do nothing."""
    desktop, info = HyprDesktop(), Gio.AppInfo.get_default_for_uri_scheme(uri.partition(":")[0])
    try:
        windows = desktop.windows(info.get_id()) if info is not None and info.get_id() else []
    except RuntimeError:
        windows = []  # it opens all the same
    launch_uri(uri)
    if windows:  # one that starts only now appears here by itself
        with contextlib.suppress(RuntimeError):
            desktop.focus(windows[0].address)


def installed_apps() -> dict[str, DesktopApp]:
    """The applications a menu would show, by desktop-entry ID."""
    return {app.get_id(): DesktopApp(app.get_id(), app.get_name()[:MAX_KIT_NAME], app.get_startup_wm_class() or "")
            for app in Gio.AppInfo.get_all() if app.should_show()}


class HyprDesktop:
    """The `start.Desktop` protocol on Hyprland."""

    def _run(self, argv: list[str]) -> str:
        try:
            done = subprocess.run(argv, capture_output=True, text=True, timeout=5, check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise RuntimeError(f"{argv[0]} unavailable") from error
        if done.returncode != 0:
            raise RuntimeError(f"{argv[0]} failed")
        return done.stdout

    def _hyprctl(self, *args: str) -> str:
        return self._run(["hyprctl", *args])

    def _dispatch(self, lua: str) -> None:
        if self._hyprctl("dispatch", lua).strip() != "ok":
            raise RuntimeError("dispatch refused")

    def active_workspace(self) -> str:
        try:
            return str(int(json.loads(self._hyprctl("activeworkspace", "-j"))["id"]))
        except (ValueError, KeyError, TypeError) as error:
            raise RuntimeError("no workspace id") from error

    def enter_empty_workspace(self) -> str:
        self._dispatch('hl.dsp.focus({ workspace = "empty" })')
        return self.active_workspace()

    def go_to(self, workspace: str) -> None:
        self._dispatch(f"hl.dsp.focus({{ workspace = {int(workspace)} }})")

    def focus(self, address: str) -> None:
        self._dispatch(f'hl.dsp.focus({{ window = "address:{address}" }})')

    def browser(self) -> str | None:
        info = Gio.AppInfo.get_default_for_uri_scheme("https")
        return info.get_id() if info is not None else None

    def _app(self, app_id: str) -> Gio.DesktopAppInfo:
        try:
            info = Gio.DesktopAppInfo.new(app_id)
        except TypeError as error:  # PyGObject raises when the constructor returns NULL
            raise RuntimeError(f"not installed: {app_id}") from error
        if info is None:
            raise RuntimeError(f"not installed: {app_id}")
        return info

    def _clients(self) -> list[dict]:
        """Open windows, the most recently used first."""
        try:
            clients = json.loads(self._hyprctl("clients", "-j"))
            # The scratchpad has a name and no number.
            found = [{"class": str(c["class"]).casefold(), "workspace": str(c["workspace"].get("id") or c["workspace"]["name"]),
                      "address": str(c["address"]), "used": int(c.get("focusHistoryID", 0))} for c in clients]
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            raise RuntimeError("bad clients list") from error
        return sorted((c for c in found if re.fullmatch(r"0x[0-9a-f]+", c["address"])), key=lambda c: c["used"])

    def windows(self, app_id: str) -> list[Window]:
        wm_class = (self._app(app_id).get_startup_wm_class() or app_id.removesuffix(".desktop")).casefold()
        return [Window(c["address"], c["workspace"]) for c in self._clients() if c["class"] == wm_class]

    def classes_on(self, workspace: str) -> list[str]:
        """The window classes on one workspace, casefolded."""
        return list(dict.fromkeys(c["class"] for c in self._clients() if c["workspace"] == workspace))

    def single_window(self, app_id: str) -> bool:
        return self._app(app_id).get_boolean("SingleMainWindow")

    def move(self, address: str, workspace: str) -> None:
        """Move one window without following it (decision A1 of change 0013)."""
        self._dispatch(f'hl.dsp.window.move({{ workspace = "{int(workspace)}", follow = false, '
                       f'window = "address:{address}" }})')

    def open_uri(self, uri: str) -> None:
        launch_uri(uri)

    def launch_app(self, app_id: str) -> None:
        try:
            self._app(app_id).launch([], None)
        except GLib.Error as error:
            raise RuntimeError("launch failed") from error
