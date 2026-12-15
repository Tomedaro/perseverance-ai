"""GTK 4 window for the Today view (changes 0010, 0011, 0013).

A thin shell over `ai_system.today`: it renders the chosen state, reads the plan
off the UI thread, dispatches Obsidian URIs and runs Start kits on Hyprland. Its
only write is the remembered-note pointer, and only on an explicit Remember.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from . import today  # noqa: E402
from .planning import local_zone_name  # noqa: E402
from .planning_cli import DEFAULT_VAULT  # noqa: E402

APP_ID = "ai.perseverance.Today"
SETTLE_PASSES = 12  # one per second after Start; see Session.settle
CSS = b"""
window.today, window.today > box { background-color: #20212C; background-image: none; color: #F5F2EE; }
.kicker { font-family: "IBM Plex Mono", monospace; font-size: 13px; color: #BABCCC; letter-spacing: 1px; }
.headline { font-size: 34px; font-weight: 600; }
.time { font-family: "IBM Plex Mono", monospace; color: #C4B8FF; font-size: 15px; }
.body { font-size: 18px; color: #BABCCC; }
.error { color: #FFB5B5; }
.hint { font-family: "IBM Plex Mono", monospace; font-size: 13px; color: #BABCCC; }
button { border-radius: 9px; min-height: 46px; padding: 0 16px; background-image: none; }
button.primary { background-color: #FFCAAB; color: #30201D; font-weight: 600; }
list { background: transparent; }
row { min-height: 48px; padding: 0 8px; border-radius: 9px; }
row:selected { background: #383A48; }
.footer { border-top: 1px solid #383A48; padding-top: 12px; }
"""

TITLES = {
    "incomplete": "COULDN'T READ THE PLAN",
    "now": "PLANNED NOW",
    "choose": "SEVERAL THINGS ARE PLANNED NOW",
    "today": "FOR TODAY",
    "empty": "TODAY",
}


FOOTERS = {
    "now": "Enter Open    Ctrl+P Plan    Esc Close",
    "choose": "↑↓ or 1–9 Select    Enter Open    Ctrl+P Plan    Esc Close",
    "today": "↑↓ or 1–9 Select    Enter Open    Ctrl+P Plan    Esc Close",
    "empty": "Tab Move    Enter Activate    Ctrl+P Plan    Esc Close",
}
DEFAULT_FOOTER = "Ctrl+P Plan    Esc Close"


def launch_uri(uri: str) -> None:
    Gio.AppInfo.launch_default_for_uri(uri, None)


class HyprDesktop:
    """Start's desktop actions on Hyprland (argv only); every failure becomes RuntimeError."""

    def __init__(self, app: Gtk.Application):
        self.app = app

    def _hyprctl(self, *args: str) -> str:
        try:
            done = subprocess.run(["hyprctl", *args], capture_output=True, text=True, timeout=5, check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise RuntimeError("hyprctl unavailable") from error
        if done.returncode != 0:
            raise RuntimeError("hyprctl failed")
        return done.stdout

    def _dispatch(self, lua: str) -> None:
        if self._hyprctl("dispatch", lua).strip() != "ok":
            raise RuntimeError("dispatch refused")

    def enter_empty_workspace(self) -> str:
        self._dispatch('hl.dsp.focus({ workspace = "empty" })')
        try:
            return str(int(json.loads(self._hyprctl("activeworkspace", "-j"))["id"]))
        except (ValueError, KeyError, TypeError) as error:
            raise RuntimeError("no workspace id") from error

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
        try:
            if app_id:
                self._app(app_id).launch_uris([uri], None)
            else:
                Gio.AppInfo.launch_default_for_uri(uri, None)
        except GLib.Error as error:
            raise RuntimeError("open failed") from error

    def launch_app(self, app_id: str) -> None:
        try:
            self._app(app_id).launch([], None)
        except GLib.Error as error:
            raise RuntimeError("launch failed") from error

    def notify(self, text: str) -> None:
        notification = Gio.Notification.new("Perseverance")
        notification.set_body(text)
        self.app.send_notification(None, notification)


class TodayWindow(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application, vault: Path, zone: str, state_dir: Path, plan_command: str):
        super().__init__(application=app, title="Perseverance")
        self.vault, self.zone, self.state_dir = vault, zone, state_dir
        self.plan_command = plan_command
        self.generation = 0
        self.session: today.Session | None = None
        self.picked: str | None = None
        self._default: Gtk.Button | None = None
        self._settling = False
        self.add_css_class("today")
        self.set_default_size(768, -1)
        self.set_resizable(False)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                        margin_top=28, margin_bottom=20, margin_start=36, margin_end=36)
        self.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.status = Gtk.Label(xalign=0, wrap=True)
        self.status.add_css_class("error")
        self.footer = Gtk.Label(label=DEFAULT_FOOTER, xalign=0, hexpand=True)
        self.footer.add_css_class("hint")
        self.plan_button = Gtk.Button(label="Plan")
        self.plan_button.connect("clicked", lambda _b: self._plan())
        footer_row = Gtk.Box(spacing=8)
        footer_row.add_css_class("footer")
        footer_row.append(self.footer)
        footer_row.append(self.plan_button)
        outer.append(self.content)
        outer.append(self.status)
        outer.append(footer_row)
        self.set_child(outer)

        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)
        self.refresh()

    # --- reading -------------------------------------------------------------

    def refresh(self) -> None:
        self.generation += 1
        generation = self.generation
        self.session = None
        self._clear()
        self._kicker("TODAY")
        self._text("Reading today's plan…", "body")
        self.status.set_text("")
        self.footer.set_text(DEFAULT_FOOTER)
        self.plan_button.set_visible(True)

        def work() -> None:
            try:
                view = today.read_today(self.vault, as_of_epoch=int(time.time()),
                                        timezone_name=self.zone, state_dir=self.state_dir)
            except Exception:  # noqa: BLE001 - any read failure is shown as Incomplete
                view = None
            GLib.idle_add(self._show, generation, view)

        threading.Thread(target=work, daemon=True).start()

    def _show(self, generation: int, view: today.TodayView | None) -> bool:
        if generation != self.generation:
            return False  # a newer request owns the window
        if view is None:
            view = today.TodayView("incomplete", (), 0, None, today.PointerState("none"), ())
        self.session = today.Session(self.vault, view, launch_uri, desktop=HyprDesktop(self.get_application()))
        self._render(view)
        return False

    # --- rendering -----------------------------------------------------------

    def _clear(self) -> None:
        while (child := self.content.get_first_child()) is not None:
            self.content.remove(child)

    def _kicker(self, text: str) -> None:
        self._text(text, "kicker")

    def _text(self, text: str, css: str) -> Gtk.Label:
        label = Gtk.Label(label=text, xalign=0, wrap=True)
        label.add_css_class(css)
        self.content.append(label)
        return label

    def _buttons(self, *specs: tuple[str, object, bool]) -> Gtk.Box:
        box = Gtk.Box(spacing=8)
        for text, callback, primary in specs:
            button = Gtk.Button(label=text)
            if primary:
                button.add_css_class("primary")
                if self._default is None:
                    self._default = button
            button.connect("clicked", lambda _b, cb=callback: cb())
            box.append(button)
        self.content.append(box)
        return box

    def _render(self, view: today.TodayView) -> None:
        """Build the state, then focus its labelled default (never Plan): the first
        highlighted button, or the unselected list so Enter opens nothing yet."""
        self._default = None
        self._build(view)
        if self._default is not None:
            self._default.grab_focus()
        elif view.state in ("choose", "today"):
            self.rows.grab_focus()

    def _build(self, view: today.TodayView) -> None:
        self._clear()
        self._kicker(TITLES[view.state])
        self.footer.set_text(FOOTERS.get(view.state, DEFAULT_FOOTER))
        if view.state == "incomplete":
            self._text("I couldn't read the full plan.", "body")
            self._buttons(("Retry", self.refresh, True), ("Open vault", self._open_vault, False),
                          ("Close", self.close, False))
            return
        if view.state == "now":
            row = view.rows[0]
            self._text(row.label, "headline")
            self._text(row.when, "time")
            if row.kit is not None:
                self._text(f"Opens: {row.kit.opens}", "hint")
                self.footer.set_text("Enter Start    Ctrl+P Plan    Esc Close")
                self._buttons(("Start  Enter", self._activate, True),
                              (row.open_label, lambda: self._open(row.target), False))
            else:
                self._buttons((f"{row.open_label}  Enter", self._activate, True))
        elif view.state in ("choose", "today"):
            self._list(view)
        else:
            self._text("Nothing scheduled.", "body")
            remembered = view.pointer.status == "valid"
            if remembered:
                # The note the user chose to remember is the Enter default on an empty day.
                self._pointer(view.pointer, primary=True)
            specs = [("Choose a note", self._choose_note, view.goals is None and not remembered)]
            if view.goals is not None:
                specs.insert(0, ("Open goals", lambda: self._open(view.goals), not remembered))
            self._buttons(*specs)
            if remembered:
                return
        self._pointer(view.pointer)

    def _list(self, view: today.TodayView) -> None:
        self.rows = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.rows.set_activate_on_single_click(True)
        for index, row in enumerate(view.rows):
            line = Gtk.Box(spacing=16)
            number = Gtk.Label(label=str(index + 1) if index < 9 else " ")
            number.add_css_class("hint")
            when = Gtk.Label(label=row.when, xalign=0, width_chars=12)
            when.add_css_class("time")
            label = Gtk.Label(label=row.label, xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
            line.append(number)
            line.append(when)
            line.append(label)
            if row.kit is not None:
                start = Gtk.Label(label="Start")
                start.add_css_class("hint")
                line.append(start)
            self.rows.append(line)
        self.rows.unselect_all()
        self.rows.connect("row-selected", self._on_row_selected)
        self.rows.connect("row-activated", lambda _l, r: self._select_and_open(r.get_index()))
        self.content.append(self.rows)
        self.opens = Gtk.Label(xalign=0, wrap=True)
        self.opens.add_css_class("hint")
        self.content.append(self.opens)
        if any(row.kit for row in view.rows):
            self._buttons(("Open task note", self._open_selected_note, False))
        if view.more:
            self._text(f"+{view.more} more in TaskNotes", "hint")

    def _pointer(self, state: today.PointerState, *, primary: bool = False) -> None:
        pointer = state.pointer
        if state.status == "valid":
            name = pointer.label + (f" · {pointer.target.heading}" if pointer.target.heading else "")
            self._text(f"Remembered {pointer.saved_at[:10]}", "hint")
            self._buttons((f"Open {name}", lambda: self._open(pointer.target), primary),
                          ("Forget", self._forget, False))
        elif state.status == "note_missing":
            self._text("The saved note moved.", "body")
            self._buttons(("Choose again", self._choose_note, False), ("Forget", self._forget, False))
        elif state.status == "heading_missing":
            self._text("The saved section moved.", "body")
            self._buttons(("Open note", lambda: self._open(today.Target(pointer.target.relative_note)), False),
                          ("Choose again", self._choose_note, False), ("Forget", self._forget, False))
        elif state.status == "invalid":
            self._text("The saved note can't be read.", "body")
            self._buttons(("Choose again", self._choose_note, False), ("Forget", self._forget, False))

    # --- actions -------------------------------------------------------------

    def _on_row_selected(self, _list, row) -> None:
        if self.session is None:
            return
        self.session.select(row.get_index() if row is not None else None)
        kit = self.session.view.rows[row.get_index()].kit if row is not None else None
        self.opens.set_text(f"Enter starts: {kit.opens}" if kit else "")

    def _select_and_open(self, index: int) -> None:
        if self.session is not None:
            self.session.select(index)
            self._activate()

    def _open_selected_note(self) -> None:
        if self.session is not None and self.session.selected is not None:
            self._open(self.session.view.rows[self.session.selected].target)

    def _activate(self) -> None:
        if self.session is None:
            return
        try:
            result = self.session.activate()
        except (GLib.Error, ValueError):
            self._failed(self._activate)
            return
        if isinstance(result, today.StartResult):
            self._started(result)
        elif result is not None:
            self.close()

    def _started(self, result: today.StartResult) -> None:
        """Close when everything opened; otherwise list what failed and offer Retry for just that."""
        if not result.ran:
            return  # a repeated press: Start already ran
        self._settle()
        if not result.failed and not result.workspace_failed:
            self.close()
            return
        self._default = None
        self._clear()
        self._kicker("STARTED, WITH PROBLEMS")
        self.footer.set_text("Enter Retry    Esc Close" if result.failed else "Esc Close")
        if result.workspace_failed:
            self._text("Couldn't switch to a fresh workspace; opened here instead.", "body")
        for step in result.failed:
            self._text(f"Couldn't open {step.label}", "error")
        retry = [("Retry", lambda: self._started(today.StartResult(True, self.session.run_steps(result.failed))),
                  True)] if result.failed else []
        self._buttons(*retry, ("Close", self.close, not retry))
        if self._default is not None:
            self._default.grab_focus()

    def _settle(self) -> None:
        """Stay alive briefly after Start (the window may already be closed) to place late kit windows."""
        if self._settling or self.session is None:
            return
        self._settling = True
        app, session, passes = self.get_application(), self.session, [SETTLE_PASSES]
        app.hold()

        def tick() -> bool:
            session.settle()
            passes[0] -= 1
            if passes[0] > 0:
                return True
            app.release()
            return False

        GLib.timeout_add_seconds(1, tick)

    def _open(self, target: today.Target) -> None:
        try:
            launch_uri(today.target_uri(self.vault, target))
            self.close()
        except (GLib.Error, ValueError):
            self._failed(lambda: self._open(target))

    def _open_vault(self) -> None:
        try:
            launch_uri(today.vault_uri(self.vault))
            self.close()
        except GLib.Error:
            self._failed(self._open_vault)

    def _failed(self, retry, message: str = "Couldn't open Obsidian.") -> None:
        self.status.set_text(message)
        self._buttons(("Retry", retry, False))

    def _plan(self) -> None:
        """Hand over to the existing planner; argv only, no shell."""
        try:
            Gio.Subprocess.new([self.plan_command], Gio.SubprocessFlags.NONE)
        except GLib.Error:
            self._failed(self._plan, "Couldn't open the planner.")
            return
        self.close()

    def _forget(self) -> None:
        today.forget_pointer(self.state_dir)
        self.refresh()

    def _choose_note(self) -> None:
        dialog = Gtk.FileDialog(title="Choose a note", modal=True)
        dialog.set_initial_folder(Gio.File.new_for_path(str(self.vault)))
        notes = Gtk.FileFilter(name="Notes")
        notes.add_suffix("md")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(notes)
        dialog.set_filters(filters)
        dialog.open(self, None, self._picked)

    def _picked(self, dialog, result) -> None:
        try:
            file = dialog.open_finish(result)
        except GLib.Error:
            return  # cancelled
        try:
            relative = today.relative_from_picked(self.vault, file.get_path())
            headings = today.note_headings(today.resolve_note(self.vault, relative))
        except (today.NoteRejected, OSError, TypeError):
            self.status.set_text("Choose a Markdown note inside the vault.")
            return
        self.picked = relative
        self.session = None
        self.generation += 1  # a late plan read must not replace the chooser
        self.plan_button.set_visible(False)
        self.footer.set_text("Esc Back")
        self._clear()
        self._kicker("CHOOSE A SECTION")
        self._text(relative[:-3], "body")
        self.sections = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        for text in ("Whole note", *headings):
            self.sections.append(Gtk.Label(label=text, xalign=0))
        self.sections.select_row(self.sections.get_row_at_index(0))
        self.content.append(self.sections)
        self._buttons(("Open", lambda: self._open(self._chosen()), False),
                      ("Remember and open", self._remember, True),
                      ("Back", self.refresh, False))
        self.status.set_text("")

    def _chosen(self) -> today.Target:
        row = self.sections.get_selected_row()
        index = row.get_index() if row is not None else 0
        heading = None if index == 0 else row.get_child().get_label()
        return today.Target(self.picked, heading)

    def _remember(self) -> None:
        target = self._chosen()
        try:
            today.save_pointer(self.state_dir, self.vault, target, now=datetime.now().astimezone())
        except (today.NoteRejected, ValueError, OSError):
            self.status.set_text("Couldn't remember that note.")
            return
        self._open(target)

    def _on_key(self, _controller, keyval, _code, state) -> bool:
        choosing_note = self.picked is not None and self.session is None
        if keyval == Gdk.KEY_Escape:
            if choosing_note:
                self.picked = None
                self.refresh()
            else:
                self.close()
            return True
        if keyval in (Gdk.KEY_p, Gdk.KEY_P) and state & Gdk.ModifierType.CONTROL_MASK:
            if not choosing_note:
                self._plan()
            return True
        if self.session is None or state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK):
            return False
        view = self.session.view
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and view.state in ("now", "choose", "today"):
            if isinstance(self.get_focus(), Gtk.Button):
                return False  # a focused button activates natively
            self._activate()  # Enter opens the selected row; with none selected, nothing happens
            return True
        if view.state in ("choose", "today") and Gdk.KEY_1 <= keyval <= Gdk.KEY_9:
            index = keyval - Gdk.KEY_1
            if index < len(view.rows):
                self.rows.select_row(self.rows.get_row_at_index(index))
            return True
        return False


class TodayApp(Gtk.Application):
    def __init__(self, vault: Path, zone: str, state_dir: Path, plan_command: str):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.vault, self.zone, self.state_dir = vault, zone, state_dir
        self.plan_command = plan_command

    def do_startup(self) -> None:
        Gtk.Application.do_startup(self)
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def do_activate(self) -> None:
        window = self.get_active_window()
        if window is None:
            window = TodayWindow(self, self.vault, self.zone, self.state_dir, self.plan_command)
        window.present()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="perseverance-today",
                                     description="Read-only Today view: open what is planned")
    parser.add_argument("--vault", type=Path, default=DEFAULT_VAULT)
    parser.add_argument("--timezone", default=None, help="IANA zone (default: system)")
    parser.add_argument("--plan-command", default="perseverance-open",
                        help="program started by Plan / Ctrl+P (default: perseverance-open)")
    args = parser.parse_args(argv)
    Gtk.init_check()
    if Gdk.Display.get_default() is None:
        # No usable display: fail so `perseverance-launch` falls back to the planner.
        print("perseverance-today: cannot open a display", file=sys.stderr)
        return 1
    app = TodayApp(args.vault.expanduser(), args.timezone or local_zone_name(), today.default_state_dir(),
                   args.plan_command)
    return app.run([sys.argv[0]])


if __name__ == "__main__":
    raise SystemExit(main())
