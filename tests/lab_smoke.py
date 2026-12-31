#!/usr/bin/env python3
"""The lab (docs/features/lab.md): what he did is judged right, one question at a time, and what follows from it stops with it."""
from __future__ import annotations

import contextlib
import io
import json
import stat
import tempfile
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

from ai_system import home, lab, letters, prepare
from ai_system.files import Told
from home_smoke import vault_in
from tasknotes_reader_smoke import NOW, digest

TODAY = date(2026, 12, 31)
WEEK = TODAY + timedelta(days=7)
RIGHT = [follow for follow in (True, True, True, False, False)]
RULE = {"expected": True, "tries": [{"numbers": ["8", "10", "12"], "expected": True}], "rule": "two more each time", "says": [True, False, False, False, False]}
SURE = {"expected": 7, "ranges": [[300, 350], [1700, 1800], [1000, 2000], [150, 200], [1, 2], [206, 206], [1904, 1950], [1800, 1875]]}
BIKE = {"expected": 6, "after": 3, "judged": [True, False, True]}
KNOWN = ["délai", "Joindre quelqu'un", "UN JUSTIFICATIF", "par contre", "", "relancer", "le point", "un  acompte."]


@contextlib.contextmanager
def folder():
    with tempfile.TemporaryDirectory() as temp:
        yield Path(temp) / "home"


def refused(call, *words) -> None:
    try:
        call()
    except Told as error:
        assert all(word in str(error) for word in words), error
    else:
        raise AssertionError("not refused")


def week(state: Path, answers=KNOWN, expected=6) -> dict:
    lab.plant(state, {"expected": expected}, TODAY)
    return lab.finish(state, "week", {"answers": answers}, WEEK)


def states(state: Path, today=TODAY) -> list[str]:
    return [one["state"] for one in lab.view(state, today)["bench"]]


def test_one_lies_ready_and_the_others_do_not_tell_their_question():
    with folder() as state:
        bench = lab.view(state, TODAY)["bench"]
        assert [x["state"] for x in bench] == ["ready", "later", "later", "later"] and not any(x["ask"] or x["side"] for x in bench[1:]), bench
        lab.finish(state, "rule", RULE, TODAY)
        lab.finish(state, "sure", SURE, TODAY)
        assert states(state) == ["done", "done", "ready", "later"]
        lab.plant(state, {"expected": 5}, TODAY)  # while the words lie in the earth, the next one is there
        assert states(state) == ["done", "done", "planted", "ready"]
        assert stat.S_IMODE((state / "lab.json").stat().st_mode) == 0o600


def test_the_answers_are_not_told_before():
    with folder() as state:
        assert not {"1756", "384400"} & set(json.dumps(lab.begin(state, "sure", TODAY)).replace(",", " ").split())
        assert lab.begin(state, "week", TODAY)["words"][0] == {"say": "un délai", "hint": "a time limit"}
        lab.plant(state, {"expected": 5}, TODAY)
        refused(lambda: lab.begin(state, "week", WEEK - timedelta(days=1)), "7 January")
        assert "lai" not in json.dumps(lab.view(state, WEEK), ensure_ascii=False).replace("later", "")
        asked = lab.begin(state, "week", WEEK)
        assert asked["test"] and not any(word["say"] for word in asked["words"]) and lab.view(state, WEEK)["test"]


def test_three_numbers_follow_the_rule_when_they_go_up():
    for given, follows in ((["1", "2", "3"], True), (["-3", "0,5", "0.6"], True), (["2", "2", "3"], False), (["9", "5", "1"], False), (["−5", "−4", "0"], True)):
        assert lab.attempt({"numbers": given})["follows"] is follows, given
    assert lab.attempt({"numbers": ["1", "2.50", "1000"]})["shown"] == "1   2.5   1000"
    for bad in (["1", "2"], ["1", "x", "3"], ["1", "", "3"], ["1", "nan", "3"], ["1", "inf", "3"], None):
        refused(lambda: lab.attempt({"numbers": bad}), "Three numbers")


def test_a_rule_that_is_too_narrow_is_told_from_the_right_one():
    with folder() as state:
        found = lab.finish(state, "rule", RULE, TODAY)
        assert (found["was"], found["line"]) == ("Another rule", "You tested an idea only with what fitted it."), found
        assert "Your one try was one" in found["why"]
        lab.forget(state, "rule")
        tries = [{"numbers": ["1", "2", "3"], "expected": True}, {"numbers": ["3", "2", "1"], "expected": False}]
        found = lab.finish(state, "rule", {**RULE, "tries": tries, "says": RIGHT}, TODAY)
        assert found["was"] == "Found" and found["line"] == "1 of 2 tests could have shown you wrong." and found["why"].startswith("One of your two tries was one"), found


def test_a_range_holds_with_its_ends():
    with folder() as state:
        found = lab.finish(state, "sure", SURE, TODAY)
        assert [r["held"] for r in found["ranges"]] == [True, True, True, True, False, True, False, False], found["ranges"]
        assert (found["expected"], found["was"]) == ("7 of 8", "5 of 8")


def test_the_words_are_asked_in_a_week_and_small_slips_do_not_count():
    with folder() as state:
        lab.plant(state, {"expected": 6}, TODAY)
        refused(lambda: lab.finish(state, "week", {"answers": KNOWN}, WEEK - timedelta(days=1)), "not their day")
        refused(lambda: lab.plant(state, {"expected": 1}, TODAY), "already")
        found = lab.finish(state, "week", {"answers": KNOWN}, WEEK + timedelta(days=2))
        assert found["missed"] == ["en revanche", "un préavis", "faire le point"], found
        assert found["was"] == "5 of 8" and found["line"].startswith("After 9 days five of eight") and states(state)[2] == "done"


def test_what_went_missing_comes_back_on_three_days_and_goes_with_the_result():
    with folder() as state:
        week(state)
        due = lambda day: prepare.due(prepare.load(state), "French", day)
        assert due(WEEK + timedelta(days=30)) == []
        lab.switch(state, "week", True, WEEK)
        assert due(WEEK) == [] and due(WEEK + timedelta(days=1)) == ["en revanche", "un préavis", "faire le point"]
        used = {"language": "French", "words": [{"hint": "on the other hand", "say": "en revanche, …"}, {"hint": "x", "say": "y"}]}
        with prepare._change(state) as known:
            prepare._was_used(known, used, "")
        assert due(WEEK + timedelta(days=1)) == ["un préavis", "faire le point"] and "en revanche" in due(WEEK + timedelta(days=3))
        change = lab.view(state, WEEK)["found"][0]["change"]
        assert change["helps"] == "1 of 3 came back in something you said." and "NOW asks you" in change["what"]
        assert due(WEEK + timedelta(days=22)) == []  # no exercise had them: they are let go
        assert "- un préavis" in prepare.build_prompt("Speak", "French", "", prepare.load(state), WEEK + timedelta(days=1))
        lab.forget(state, "week")
        assert due(WEEK + timedelta(days=1)) == [] and states(state)[0] == "ready"


def test_who_knew_every_word_is_offered_no_change():
    with folder() as state:
        found = week(state, [say for say, _ in lab.WORDS])
        assert found["was"] == "8 of 8" and found["change"] is None
        refused(lambda: lab.switch(state, "week", True, WEEK), "changes nothing")


def test_a_change_needs_a_result_and_his_yes():
    with folder() as state:
        assert lab.changes(state) == []
        refused(lambda: lab.switch(state, "bike", True, TODAY), "changes nothing")
        assert lab.finish(state, "bike", BIKE, TODAY)["change"]["on"] is None and lab.changes(state) == []
        lab.switch(state, "bike", True, TODAY)
        assert lab.changes(state) == ["bike"]
        for n in range(10):
            lab.said_back(state, f"t{n}", "had" if n < 6 else "not")
        lab.said_back(state, "t0", "not")  # the same answer again counts once
        assert lab.view(state, TODAY)["found"][0]["change"]["helps"] == "Of 10 answers you could say 5 back."
        lab.switch(state, "bike", False, TODAY)
        assert lab.changes(state) == []
        lab.switch(state, "bike", True, TODAY)
        lab.forget(state, "bike")
        assert lab.changes(state) == [] and lab.view(state, TODAY)["found"] == []


def test_certain_letters_are_counted_from_the_result_on():
    with folder() as state:
        lab.finish(state, "sure", SURE, TODAY)
        old = {"id": "old", "text": "x", "sure": 3, "made": "2026-12-30", "day": "2027-01-02", "end": "yes", "ended": "2027-01-02"}
        new = [{**old, "id": str(n), "made": "2026-12-31", "end": "yes" if n else "no"} for n in range(5)]
        (state / "letters.json").write_text(json.dumps({"undo": None, "letters": [old, *new, {**old, "id": "r", "sure": 2, "made": "2026-12-31"}]}))
        assert lab.view(state, WEEK)["found"][0]["change"]["helps"] == "Of 5 letters you were certain of since then, 4 came true."


def test_what_could_come_between_stays_with_the_letter():
    with folder() as state:
        said = {"text": "The parcel comes", "sure": 3, "day": "2027-01-01"}
        letters.seal(state, {**said, "between": " a  strike "}, TODAY)
        assert letters.undo(state)["letter"] == {**said, "between": "a strike"}
        letters.seal(state, {**said, "between": "a strike"}, TODAY)
        assert "strike" not in json.dumps(letters.view(state, TODAY)) and letters.view(state, WEEK)["due"][0]["between"] == "a strike"


def test_what_cannot_be_used_is_refused_and_nothing_is_kept():
    with folder() as state:
        for id, bad in (("rule", {**RULE, "tries": []}), ("rule", {**RULE, "says": [True]}), ("rule", {**RULE, "tries": [3]}), ("rule", {**RULE, "expected": None}),
                        ("sure", {**SURE, "ranges": SURE["ranges"][1:]}), ("sure", {**SURE, "ranges": [[2, 1]] * 8}), ("sure", {**SURE, "ranges": [["1", "2"]] * 8}),
                        ("sure", {**SURE, "expected": 9}), ("bike", {**BIKE, "after": None}), ("bike", {**BIKE, "judged": [1, 0, 1]}), ("week", {"answers": KNOWN})):
            refused(lambda: lab.finish(state, id, bad, TODAY))
        assert not (state / "lab.json").exists()
        lab.finish(state, "bike", BIKE, TODAY)
        refused(lambda: lab.finish(state, "bike", BIKE, TODAY), "done this one")


def test_a_file_that_cannot_be_read_is_not_written_over():
    for broken in ('{"done": {', "[]", '{"done": 3}'):
        with folder() as state:
            state.mkdir(parents=True)
            (state / "lab.json").write_text(broken)
            assert "can’t be read" in lab.view(state, TODAY)["problem"] and lab.changes(state) == []
            refused(lambda: lab.finish(state, "bike", BIKE, TODAY), "can’t be read")
            assert (state / "lab.json").read_text() == broken


def test_the_commands_leave_the_vault_alone():
    with tempfile.TemporaryDirectory() as temp, mock.patch.dict("os.environ", {"XDG_STATE_HOME": f"{temp}/state"}):
        vault = vault_in(temp)
        before = digest(vault)

        def run(*args: str, now=NOW, **said) -> dict:
            out = io.StringIO()
            with contextlib.redirect_stdout(out), mock.patch.object(home.time, "time", now.timestamp), mock.patch("sys.stdin", io.StringIO(json.dumps(said))):
                home.main(["--vault", str(vault), "--timezone", "UTC", *args])
            return json.loads(out.getvalue())

        assert run("lab-begin", "rule")["shown"] == [2, 4, 6] and run("lab-try", numbers=["1", "2", "3"])["follows"] is True
        assert run("lab-finish", "bike", **BIKE)["found"]["said"] == "One part would not work."
        assert run("lab-change", "bike", "yes")["ok"] and run("lab-back", "t1", "had") == {"ok": True}
        assert run("lab-plant", expected=4)["said"].startswith("Sealed until")
        seen = run("view")["lab"]
        assert seen["on"] == ["bike"] and [x["state"] for x in seen["bench"]] == ["ready", "later", "planted", "done"], seen
        assert run("view", now=NOW + timedelta(days=7))["lab"]["test"] is True
        assert run("lab-forget", "bike")["ok"] and not run("lab-forget", "bike")["ok"]
        assert digest(vault) == before


def main() -> None:
    for name, value in list(globals().items()):
        if name.startswith("test_") and callable(value):
            value()
            print(f"PASS {name}")
    print("ALL PASS (Lab)")


if __name__ == "__main__":
    main()
