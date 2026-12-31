#!/usr/bin/env python3
"""Looking back (docs/features/past.md): what the days held and how the goals glowed, with no totals."""
from __future__ import annotations

import contextlib
import io
import json
import tempfile
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from ai_system import home, past
from home_smoke import t, vault_in
from tasknotes_reader_smoke import NOW, digest
from today_smoke import note

TODAY = date(2026, 11, 28)
NOTE = "# Goals\n## French\n- [x] Pass B2\n- [ ] A first interview\n## Rest\n# Around the goals\n## Where I am going\n- I want to work in French.\n"


def back(tasks_: list[dict], **more) -> dict:
    given = {"note": NOTE, "links": {}, "planned": [], "caught": [], "today": TODAY, "direction": "Where I am going", **more}
    return past.look_back({"tasks": tasks_}, **given)


def task(title: str, *done: str, projects: tuple[str, ...] = (), **more) -> dict:
    return {"title": title, "path": f"{title}.md", "projects": list(projects), "completedDate": done[0] if done else None, **more}


def test_a_goal_glows_on_the_day_something_was_finished_and_fades_after():
    found = back([task("spoke", "2026-11-18", projects=("french",)), task("bike", "2026-11-26")])
    lanes = {lane["name"]: lane for lane in found["lanes"]}
    assert list(lanes) == ["French", "Rest", "Everything else"] and lanes["French"]["ahead"] == "A first interview", lanes
    assert lanes["French"]["glow"][-11:] == [4, 3, 2, 2, 2, 1, 1, 1, 1, 0, 0], lanes["French"]["glow"][-11:]
    assert lanes["Rest"]["glow"] == [0] * 365 and lanes["Everything else"]["glow"][-3:] == [4, 3, 2]
    assert found["direction"] == ["I want to work in French."] and found["spans"][-1]["days"] == len(lanes["French"]["glow"])


def test_days_hold_what_was_finished_caught_and_planned_but_nothing_from_outside():
    found = back([task("spoke", "2026-11-27", projects=("French",)), task("old", "2025-01-01"), task("claim", "2026-12-30"),
                  task("drill", complete_instances=["2026-11-26", "2026-11-27", "soon"]), task("open")],
                 planned=["2026-11-27", "2026-11-29", "nonsense"],
                 caught=[(TODAY, "id1", "Why is\nglass clear? " + "x" * 300), (TODAY + timedelta(days=1), "id2", "tomorrow")])
    assert set(found["days"]) == {"2026-11-26", "2026-11-27", "2026-11-28"}, found["days"]
    assert found["days"]["2026-11-27"] == {"done": [{"title": "spoke", "path": "spoke.md", "goals": ["French"]}, {"title": "drill", "path": "drill.md", "goals": []}],
                                           "caught": [], "planned": True}
    [star] = found["days"]["2026-11-28"]["caught"]
    assert not found["days"]["2026-11-26"]["planned"] and star["id"] == "id1" and len(star["text"]) <= past.MAX_TEXT
    assert back([])["lanes"][-1]["name"] == "Rest"  # nothing else was finished: no lane for it


def test_what_was_finished_before_the_year_still_fades_into_it():
    first = TODAY - timedelta(days=past.SPANS[-1][1] - 1)
    assert back([task("x", f"{first - timedelta(days=1)}", projects=("French",))])["lanes"][0]["glow"][:3] == [3, 2, 2]


def test_the_command_reads_everything_and_writes_nothing():
    with tempfile.TemporaryDirectory() as temp, mock.patch.dict("os.environ", {"XDG_STATE_HOME": f"{temp}/state"}):
        vault = vault_in(temp)
        t(vault, "spoke", status="done", projects=("French",), completed="2026-11-28")
        note(vault, "Perseverance/Goals.md", NOTE)
        before = digest(vault)

        def run() -> dict:
            out = io.StringIO()
            with contextlib.redirect_stdout(out), mock.patch.object(home.time, "time", NOW.timestamp):
                home.main(["--vault", str(vault), "--timezone", "UTC", "look-back"])
            return json.loads(out.getvalue())

        found = run()
        assert found["ok"] and found["today"] == "2026-11-28" and found["lanes"][0]["glow"][-1] == 4, found
        assert digest(vault) == before and [p.name for p in Path(temp, "state").rglob("*") if p.is_file()] == ["read.json"]
        Path(vault, "Tasks/broken.md").write_text("---\ntitle: [broken\n---\n")
        assert "full plan" in run()["error"]  # half a past would look like a quiet one


def main():
    for name, value in sorted(globals().items()):
        if name.startswith("test_") and callable(value):
            value()
            print(f"PASS {name}")
    print("ALL PASS (Looking back)")


if __name__ == "__main__":
    main()
