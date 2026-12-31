#!/usr/bin/env python3
"""Letters to himself (docs/features/letters.md): sealed until their day, asked about once, and never lost."""
from __future__ import annotations

import contextlib
import io
import json
import stat
import tempfile
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from ai_system import home, letters
from ai_system.files import Told
from home_smoke import vault_in
from tasknotes_reader_smoke import NOW, digest

TODAY = date(2026, 12, 24)
WEEK = TODAY + timedelta(days=7)


@contextlib.contextmanager
def folder():
    with tempfile.TemporaryDirectory() as temp:
        yield Path(temp) / "home"


def seal(state: Path, text="It rains on Sunday", sure=2, day=WEEK, today=TODAY) -> dict:
    return letters.seal(state, {"text": text, "sure": sure, "day": day.isoformat()}, today)


def refused(call, *words) -> None:
    try:
        call()
    except Told as error:
        assert all(word in str(error) for word in words), error
    else:
        raise AssertionError("not refused")


def test_the_words_are_shown_on_the_day_and_not_before():
    with folder() as state:
        assert seal(state)["said"] == "Sealed until 31 December."
        assert stat.S_IMODE((state / "letters.json").stat().st_mode) == 0o600
        before = letters.view(state, WEEK - timedelta(days=1))
        assert before["due"] == [] and before["sealed"][0]["day"] == "2026-12-31" and "rains" not in json.dumps(before)
        for day in (WEEK, WEEK + timedelta(days=30)):  # a day he did not look is no day lost
            [due] = letters.view(state, day)["due"]
            assert (due["text"], due["made"], due["sure"]) == ("It rains on Sunday", "2026-12-24", "You were quite sure."), due


def test_the_offered_days_are_after_today_also_at_the_end_of_a_month():
    with folder() as state:
        offered = {day: [d for _, d in letters.view(state, date.fromisoformat(day))["days"]] for day in ("2026-12-24", "2027-01-31", "2028-01-31", "2026-12-31")}
        assert offered == {"2026-12-24": ["2026-12-25", "2026-12-31", "2027-01-24"], "2027-01-31": ["2027-02-01", "2027-02-07", "2027-02-28"],
                           "2028-01-31": ["2028-02-01", "2028-02-07", "2028-02-29"], "2026-12-31": ["2027-01-01", "2027-01-07", "2027-01-31"]}, offered


def test_a_letter_needs_words_a_seal_and_a_day_to_come():
    with folder() as state:
        refused(lambda: seal(state, text=" \n "), "Write")
        for sure in (-1, 4, "2", True, None):
            refused(lambda: seal(state, sure=sure), "seal")
        for day in (TODAY, TODAY - timedelta(days=1), TODAY + timedelta(days=4000)):
            refused(lambda: seal(state, day=day), "after today")
        refused(lambda: letters.seal(state, {"text": "x", "sure": 1, "day": "soon"}, TODAY), "day")
        assert not (state / "letters.json").exists()


def test_each_end_and_the_way_back():
    said = {"yes": "It happened. You were quite sure.", "no": "It didn’t happen. You were quite sure.",
            "early": "It asks again on 7 January.", "never": "Gone. It counts for nothing."}
    for end, words in said.items():
        with folder() as state:
            seal(state)
            due = letters.view(state, WEEK)["due"]
            assert letters.turn(state, due[0]["id"], end, WEEK) == words
            after = letters.view(state, WEEK)
            assert after["due"] == [] and [x["day"] for x in after["sealed"]] == (["2027-01-07"] if end == "early" else [])
            assert sum(len(p["ends"]) for p in letters.turned_out(state)["piles"]) == (end in ("yes", "no"))
            refused(lambda: letters.turn(state, due[0]["id"], "yes", WEEK), "no longer")  # pressed twice, or still sealed
            assert letters.undo(state)["letter"] is None and letters.view(state, WEEK)["due"] == due
            refused(lambda: letters.undo(state), "nothing")


def test_a_letter_sealed_by_mistake_comes_back_to_be_written_on():
    with folder() as state:
        seal(state, "Another one")
        seal(state)
        refused(lambda: letters.turn(state, letters.view(state, TODAY)["sealed"][0]["id"], "yes", TODAY), "no longer")
        assert letters.undo(state)["letter"] == {"text": "It rains on Sunday", "sure": 2, "day": "2026-12-31"}
        assert [x["text"] for x in letters.view(state, WEEK)["due"]] == ["Another one"]


def test_a_damaged_file_is_told_and_never_written_over():
    for broken in ("{half", "[]", '{"letters": 3}'):
        with folder() as state:
            seal(state)
            (state / "letters.json").write_text(broken)
            found = letters.view(state, WEEK)
            assert found["due"] == found["sealed"] == [] and "can’t be read" in found["problem"]
            for change in (lambda: seal(state), lambda: letters.undo(state), lambda: letters.turned_out(state)):
                refused(change, "can’t be read")
            assert (state / "letters.json").read_text() == broken


def opened(state: Path, *of_each: tuple[int, int]) -> dict:
    """For each word so many that came true, and so many that did not."""
    made = [(sure, end) for sure, (yes, no) in enumerate(of_each) for end in ["yes"] * yes + ["no"] * no]
    state.mkdir(parents=True)
    (state / "letters.json").write_text(json.dumps({"undo": None, "letters": [
        {"id": str(n), "text": f"guess {n}", "sure": sure, "made": "2026-12-24", "day": "2026-12-31", "end": end, "ended": (WEEK + timedelta(days=n)).isoformat()}
        for n, (sure, end) in enumerate(made)]}))
    return letters.turned_out(state)


def test_one_sentence_for_each_word_and_only_when_there_are_enough():
    with folder() as state:
        found = opened(state, (3, 2), (5, 2), (5, 3), (3, 1))
        assert [(p["said"], p["near"]) for p in found["piles"]] == [
            ("When you said “a coin toss”, 3 of 5 came true.", "That is about what the word means."),
            ("When you said “rather”, 5 of 7 came true.", "That is about what the word means."),
            ("When you were “quite sure”, 5 of 8 came true.", "That is closer to “rather”."),
            ("Too few to say anything yet.", "")], found  # four are too few for one word
        assert found["first"] == 2 and len(found["piles"][2]["letters"]) == letters.SHOWN
        assert found["piles"][2]["letters"][0]["day"] > found["piles"][2]["letters"][1]["day"]  # the newest first
    for few in ((3, 2), (5, 2), (5, 2), (0, 0)), ((0, 0),) * 4:
        with folder() as state:
            assert {p["said"] for p in opened(state, *few)["piles"]} == {"Too few to say anything yet."}


def test_the_commands_leave_the_vault_alone_and_take_the_words_from_the_input():
    with tempfile.TemporaryDirectory() as temp, mock.patch.dict("os.environ", {"XDG_STATE_HOME": f"{temp}/state"}):
        vault = vault_in(temp)
        before = digest(vault)

        def run(*args: str, now=NOW, **said) -> dict:
            out = io.StringIO()
            with contextlib.redirect_stdout(out), mock.patch.object(home.time, "time", now.timestamp), mock.patch("sys.stdin", io.StringIO(json.dumps(said))):
                home.main(["--vault", str(vault), "--timezone", "UTC", *args])
            return json.loads(out.getvalue())

        assert run("letter-seal", text="It rains", sure=0, day="2026-11-29") == {"ok": True, "said": "Sealed until 29 November.", "size": 0}
        assert "rains" not in json.dumps(run("view"))
        [due] = run("view", now=NOW + timedelta(days=1))["letters"]["due"]
        assert run("letter-turn", due["id"], "no", now=NOW + timedelta(days=1))["said"] == "It didn’t happen. You called it a coin toss."
        assert run("letters")["piles"][0]["ends"] == [False] and run("letter-undo")["ok"]
        assert digest(vault) == before


def main():
    for name, value in sorted(globals().items()):
        if name.startswith("test_") and callable(value):
            value()
            print(f"PASS {name}")
    print("ALL PASS (Letters)")


if __name__ == "__main__":
    main()
