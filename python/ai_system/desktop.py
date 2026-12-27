"""Start's desktop actions on Hyprland (changes 0013, 0014), without a GUI toolkit.

argv only, never a shell. Every failure becomes RuntimeError so Start can list it and retry
just that step. Desktop entries and URI handlers come from Gio; windows are moved with hyprctl.
"""
from __future__ import annotations

import json
import re
import subprocess

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

APP_NAME = "Perseverance"


def launch_uri(uri: str) -> None:
    """Open a URI with its default handler; raises RuntimeError when the desktop refuses it."""
    try:
        if not Gio.AppInfo.launch_default_for_uri(uri, None):
            raise RuntimeError("open failed")
    except GLib.Error as error:
        raise RuntimeError("open failed") from error


class HyprDesktop:
    """The `today.Desktop` protocol on Hyprland."""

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

    def handler_for(self, scheme: str) -> str | None:
        info = Gio.AppInfo.get_default_for_uri_scheme(scheme)
        return info.get_id() if info is not None else None

    def _app(self, app_id: str) -> Gio.DesktopAppInfo:
        try:
            info = Gio.DesktopAppInfo.new(app_id)
        except TypeError as error:  # PyGObject raises when the constructor returns NULL
            raise RuntimeError(f"not installed: {app_id}") from error
        if info is None:
            raise RuntimeError(f"not installed: {app_id}")
        return info

    def bring(self, app_id: str, workspace: str) -> None:
        """Move this app's existing windows (and only these) to the task workspace (decision A1)."""
        wm_class = (self._app(app_id).get_startup_wm_class() or app_id.removesuffix(".desktop")).casefold()
        try:
            clients = json.loads(self._hyprctl("clients", "-j"))
        except ValueError as error:
            raise RuntimeError("bad clients list") from error
        for client in clients if isinstance(clients, list) else []:
            address = str(client.get("address", ""))
            if str(client.get("class", "")).casefold() == wm_class and re.fullmatch(r"0x[0-9a-f]+", address) \
                    and str(client.get("workspace", {}).get("id")) != workspace:
                self._dispatch(f'hl.dsp.window.move({{ workspace = "{int(workspace)}", follow = false, '
                               f'window = "address:{address}" }})')

    def open_uri(self, uri: str, app_id: str | None) -> None:
        if not app_id:
            launch_uri(uri)
            return
        try:
            self._app(app_id).launch_uris([uri], None)
        except GLib.Error as error:
            raise RuntimeError("open failed") from error

    def launch_app(self, app_id: str) -> None:
        try:
            self._app(app_id).launch([], None)
        except GLib.Error as error:
            raise RuntimeError("launch failed") from error

    def notify(self, text: str) -> None:
        self._run(["notify-send", f"--app-name={APP_NAME}", APP_NAME, text])
