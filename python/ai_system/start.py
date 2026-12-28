"""START: a workspace for the task, and its kit opened there. Opening things is all it does; no outcome is recorded."""
from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol

from .kits import HINTS, Kit, Step
from .notes import Target, note_headings, resolve_note, target_uri

WINDOW_WAIT_SECONDS = 6  # for a new browser window, before a page is opened in it
BUSY_PASSES = 5  # settle passes before an application that opened no new window gives its latest one


@dataclass(frozen=True)
class Window:
    address: str
    workspace: str


class Desktop(Protocol):
    """What Start may do on the desktop; implementations raise RuntimeError on failure."""

    def active_workspace(self) -> str: ...

    def enter_empty_workspace(self) -> str: ...

    def go_to(self, workspace: str) -> None: ...

    def focus(self, address: str) -> None: ...

    def handler_for(self, scheme: str) -> str | None: ...

    def windows(self, app_id: str) -> list[Window]: ...  # the most recently used first

    def classes_on(self, workspace: str) -> list[str]: ...

    def single_window(self, app_id: str) -> bool: ...  # the application says it has one main window

    def move(self, address: str, workspace: str) -> None: ...

    def open_uri(self, uri: str, app_id: str | None) -> None: ...

    def launch_app(self, app_id: str) -> None: ...

    def notify(self, text: str) -> None: ...


class Session:
    """One START of one kit.

    An application that is open elsewhere with one window is moved to the task. With several, they stay where they are
    and a new one is opened (change 0024). Obsidian and applications with one main window are moved whole.
    """

    def __init__(self, vault: Path, kit: Kit, desktop: Desktop, sleep: Callable[[float], None] = time.sleep):
        self.vault = vault
        self.kit = kit
        self.desktop = desktop
        self.sleep = sleep
        self.workspace: str | None = None
        self._known: dict[str, set[str]] = {}  # by application: windows it had before, or that were moved already
        self._busy: set[str] = set()  # applications whose windows stayed elsewhere and that owe a new one
        self._opening: set[str] = set()  # applications that were closed until a page was opened in them
        self._pages: set[str] = set()  # applications that a page of this kit opens anyway
        self._passes = 0

    def enter(self) -> bool:
        """The kit's workspace or a fresh one. When that fails, the kit is opened where the user is."""
        try:
            if self.kit.workspace:
                self.desktop.go_to(str(self.kit.workspace))
                self.workspace = str(self.kit.workspace)
            else:
                self.workspace = self.desktop.enter_empty_workspace()
        except RuntimeError:
            return False
        return True

    def _gather(self, app_id: str, *, whole: bool = False) -> str:
        """ "here": the application is on the task's workspace now; "closed": it has no window; "busy": it needs a new one."""
        windows = self.desktop.windows(app_id)
        self._known.setdefault(app_id, set()).update(w.address for w in windows)
        if not windows:
            return "closed"
        if any(w.workspace == self.workspace for w in windows):
            return "here"
        if not whole and len(windows) > 1 and not self.desktop.single_window(app_id):
            self._busy.add(app_id)
            return "busy"
        for window in windows:
            self.desktop.move(window.address, self.workspace)
        return "here"

    def _fetch_new(self, app_id: str) -> bool:
        """Pull windows that appeared since to the task's workspace, each once: later the user may move them."""
        new = [w for w in self.desktop.windows(app_id) if w.address not in self._known[app_id]]
        for window in new:
            if window.workspace != self.workspace:
                self.desktop.move(window.address, self.workspace)
            self._known[app_id].add(window.address)
        if new:
            self._busy.discard(app_id)
            self._opening.discard(app_id)
        return bool(new)

    def _await_window(self, app_id: str) -> None:
        for _ in range(WINDOW_WAIT_SECONDS * 5):
            if self._fetch_new(app_id):
                return
            self.sleep(0.2)

    def settle(self) -> None:
        """After Start, pull late windows of the kit's apps to the task workspace.

        Hyprland's initial-workspace tracking puts a newly started app's first window on the
        workspace the launcher ran from, often seconds after launch; the caller repeats this
        briefly. Best effort: a refused move is retried by the next pass.
        """
        if not self.workspace:
            return
        self._passes += 1
        for app_id in self._known:
            try:
                if not self._fetch_new(app_id) and app_id in self._busy and self._passes >= BUSY_PASSES:
                    self.desktop.move(self.desktop.windows(app_id)[0].address, self.workspace)
                    self._busy.discard(app_id)
            except (RuntimeError, IndexError):
                continue

    def run_steps(self, steps: tuple[Step, ...]) -> tuple[Step, ...]:
        """Run steps (hints last); returns the failed ones so only those can be retried."""
        self._pages = {self._browser(s) for s in steps if s.kind == "link"} - {None}
        failed = []
        for step in sorted(steps, key=lambda s: s.kind == "hint"):
            try:
                self._run(step)
            except (RuntimeError, ValueError, OSError):
                failed.append(step)
        return tuple(failed)

    def _browser(self, step: Step) -> str | None:
        return step.via or self.desktop.handler_for("https")

    def _use_own_window(self, app_id: str) -> None:
        """On a workspace the user chose, the browser may have been there already, and used elsewhere since."""
        windows = self.desktop.windows(app_id)
        if windows and windows[0].workspace != self.workspace:
            self.desktop.focus(next(w.address for w in windows if w.workspace == self.workspace))
            self.sleep(0.2)  # for the browser to notice

    def _run(self, step: Step) -> None:
        desktop, workspace = self.desktop, self.workspace
        if step.kind == "note":
            note = resolve_note(self.vault, step.target)
            if note is None or (step.heading and step.heading not in note_headings(note)):
                raise ValueError("note or heading missing")
            handler = desktop.handler_for("obsidian")
            if handler and workspace:
                self._gather(handler, whole=True)
            desktop.open_uri(target_uri(self.vault, Target(step.target, step.heading)), None)
        elif step.kind == "app":
            if step.target in self._pages or (workspace and self._gather(step.target) == "here"):
                return
            desktop.launch_app(step.target)
        elif step.kind == "link":
            app_id = self._browser(step)
            if app_id and workspace:
                # A page goes to the browser's latest window, so the task's own window has to exist and be the latest.
                if app_id in self._opening:
                    self._await_window(app_id)
                found = self._gather(app_id)
                if found == "busy":
                    desktop.launch_app(app_id)
                    self._await_window(app_id)
                elif found == "closed":
                    self._opening.add(app_id)
                else:
                    self._use_own_window(app_id)
            desktop.open_uri(step.target, step.via)
        else:
            desktop.notify(HINTS[step.target])
