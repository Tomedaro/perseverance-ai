#!/usr/bin/env python3
"""Phase 1 executable read-boundary tests using the pinned real collector."""
from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

from ai_system import tasknotes_reader
from ai_system.tasknotes_reader import read_snapshot
from ai_system.today import choose_view

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "integrations/tasknotes/fixtures/vault"
NOW = datetime(2026, 11, 28, 12, 15, tzinfo=ZoneInfo("UTC"))


def digest(root: Path) -> str:
    value = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        value.update(str(path.relative_to(root)).encode())
        if path.is_symlink():
            value.update(b"L" + str(path.readlink()).encode())
        elif path.is_file():
            value.update(b"F" + path.read_bytes())
        else:
            value.update(b"D")
    return value.hexdigest()


def empty_vault(destination: Path) -> Path:
    shutil.copytree(FIXTURE, destination)
    for folder in ("Tasks", "Daily"):
        directory = destination / folder
        directory.mkdir(exist_ok=True)
        for path in directory.rglob("*.md"):
            path.unlink()
    return destination


def task(vault: Path, name: str, *, scheduled: str = "2026-11-28T12:00:00Z",
         estimate: int = 30, extra: str = "") -> None:
    (vault / "Tasks" / f"{name}.md").write_text(
        f"---\nmdbase_type: task\nid: {name}\ntitle: {name}\nstatus: open\n"
        f"planned: '{scheduled}'\nestimate: {estimate}\n"
        f"dateCreated: '2026-11-20T10:00:00Z'\nmodified: '2026-11-20T10:00:00Z'\n"
        f"{extra}---\n", encoding="utf-8")


def read(vault: Path, now: datetime = NOW, **kw) -> dict:
    return read_snapshot(vault, now, **kw)


def planned(vault: Path, now: datetime = NOW) -> tuple[str, list[str]]:
    """What the panel would say is planned for now."""
    view = choose_view(read(vault, now), now)
    return view.state, [row.label for row in view.rows]


def test_real_reader_and_current_situation_are_read_only_and_resolve_timed_task():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "write-report")
        before = digest(vault)
        assert planned(vault) == ("now", ["write-report"])
        assert digest(vault) == before
        assert not (vault / ".mdbase").exists()


def use_contract(vault: Path, version: str) -> None:
    """Make the fixture's task type implement another tasknotes.task version."""
    contract = vault / "_contracts/tasknotes.task/0.3.0-rc.6.md"
    for path in (contract, vault / "_mdbase/types/task.md"):
        path.write_text(path.read_text(encoding="utf-8").replace("0.3.0-rc.6", version), encoding="utf-8")
    contract.rename(contract.with_name(version + ".md"))


def test_newer_known_contract_reads_zoneless_times_in_the_local_zone_and_unknown_ones_fail_closed():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "one", scheduled="2026-11-28T13:00")  # 12:00Z in Paris; now is 12:15Z
        paris = NOW.astimezone(ZoneInfo("Europe/Paris"))
        old = read(vault, paris)
        use_contract(vault, "0.3.0-rc.7")
        new = read(vault, paris)
        assert new["complete"] and new["tasks"] == old["tasks"] and new["entries"] == old["entries"], new
        assert planned(vault, paris) == ("now", ["one"]) and planned(vault)[0] == "today"
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "one")
        use_contract(vault, "0.3.0-rc.8")
        unknown = read(vault)
        assert unknown["complete"] is False and unknown["tasks"] == [], unknown
        assert "unsupported_task_type" in unknown["warnings"], unknown


def test_overlapping_real_tasks_do_not_choose_arbitrary_task():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "one")
        task(vault, "two")
        assert planned(vault) == ("choose", ["one", "two"])


def test_real_source_overflow_and_malformed_record_fail_closed():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "one")
        task(vault, "two")
        result = read(vault, max_tasks=1)
        assert result["complete"] is False, result
        (vault / "Tasks/two.md").write_text("---\ntitle: [broken\n---\n", encoding="utf-8")
        result = read(vault)
        assert result["complete"] is False, result
        assert "possible_task_unreadable" in result["warnings"] and result["odd"] == ["Tasks/two.md"], result


def test_an_answer_is_given_again_only_while_nothing_changed():
    with tempfile.TemporaryDirectory() as temp:
        vault, state = empty_vault(Path(temp) / "vault"), Path(temp) / "state"
        task(vault, "one")
        path, calls, real = vault / "Tasks/one.md", [], tasknotes_reader._collect

        def collect(argv, seconds):
            calls.append(1)
            return real(argv, seconds)

        def titles(now=NOW) -> list[str]:
            return sorted(t["title"] for t in read_snapshot(vault, now, state_dir=state)["tasks"])

        with mock.patch.object(tasknotes_reader, "_collect", collect):
            assert titles() == titles() == titles(NOW + timedelta(hours=3)) == ["one"] and len(calls) == 1
            assert (state / "read.json").stat().st_mode & 0o777 == 0o600
            text, info = path.read_text(encoding="utf-8"), path.stat()
            path.write_text(text.replace("title: one", "title: two"), encoding="utf-8")
            os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))  # as long, and as old, as before
            assert titles() == ["two"] and len(calls) == 2
            task(vault, "three")
            assert titles() == ["three", "two"]
            path.unlink()
            assert titles() == ["three"] and len(calls) == 4
            assert titles(NOW + timedelta(days=1)) == ["three"] and len(calls) == 5  # another day has other entries
            (vault / "Perseverance/Catch/thoughts").mkdir(parents=True)
            (vault / "Perseverance/Catch/thoughts/x.json").write_text("{}")
            assert titles(NOW + timedelta(days=1)) == ["three"] and len(calls) == 5  # no reader looks there
            settings = vault / ".obsidian/plugins/tasknotes/data.json"
            settings.write_text(settings.read_text() + " ")
            titles(NOW + timedelta(days=1))
            assert len(calls) == 6
            (vault / "Tasks/broken.md").write_text("---\ntitle: [broken\n---\n")
            for _ in range(2):  # half an answer is never kept
                assert read_snapshot(vault, NOW + timedelta(days=1), state_dir=state)["complete"] is False
            assert len(calls) == 8


def test_unrelated_malformed_notes_do_not_block_task_discovery():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "one")
        other = vault / "Notes"
        other.mkdir()
        (other / "ordinary.md").write_text("---\ntitle: [bad\n---\nAn ordinary note about a task.\n", encoding="utf-8")
        (other / "template.md").write_text("---\ndate: <% tp.date.now() %>\n---\nTemplate.\n", encoding="utf-8")
        before = digest(vault)
        assert planned(vault) == ("now", ["one"])
        assert digest(vault) == before


def test_tagged_task_notes_outside_primary_folder_are_discovered():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        folder = vault / "Elsewhere"
        folder.mkdir()
        (folder / "frontmatter.md").write_text(
            "---\nid: elsewhere-front\ntitle: Frontmatter task\nstatus: open\n"
            "tags: [task]\nplanned: '2026-11-28T12:00:00Z'\nestimate: 30\n"
            "dateCreated: '2026-11-20T10:00:00Z'\n---\n", encoding="utf-8")
        (folder / "body.md").write_text(
            "---\nid: elsewhere-body\ntitle: Body task\nstatus: open\n"
            "planned: '2026-11-28T12:00:00Z'\nestimate: 30\n"
            "dateCreated: '2026-11-20T10:00:00Z'\n---\n#task\n", encoding="utf-8")
        assert planned(vault) == ("choose", ["Body task", "Frontmatter task"])


def test_ambiguous_or_tagged_malformed_notes_remain_incomplete():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "one")
        folder = vault / "Elsewhere"
        folder.mkdir()
        malformed = folder / "possible.md"
        for raw in (
            "---\ntags: [task\n---\n",
            "---\ntags: [broken\n---\n#task\n",
            "---\ntags: [\"\\\\u0074ask\"\n---\n",
        ):
            malformed.write_text(raw, encoding="utf-8")
            assert planned(vault) == ("incomplete", []) and read(vault)["odd"] == ["Elsewhere/possible.md"]


def test_malformed_active_daily_note_remains_incomplete():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "one")
        (vault / "Daily/2026-11-28.md").write_text(
            "---\ntimeblocks: [broken\n---\n", encoding="utf-8"
        )
        assert planned(vault) == ("incomplete", []) and read(vault)["odd"] == ["Daily/2026-11-28.md"]


def test_recovery_state_is_not_replayed_or_hidden():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "one")
        journal = vault / ".mdbase/type-pack-transactions/interrupted"
        journal.mkdir(parents=True)
        (journal / "marker").write_text("not to be recovered", encoding="utf-8")
        before = digest(vault)
        assert read(vault)["complete"] is False
        assert digest(vault) == before


def test_existing_invalid_cache_is_neither_read_nor_rewritten():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "one")
        cache = vault / ".mdbase/cache.sqlite"
        cache.parent.mkdir()
        cache.write_bytes(b"invalid stale cache must not become authority")
        before = digest(vault)
        assert planned(vault) == ("now", ["one"])
        assert digest(vault) == before


def test_missing_vault_a_link_and_unusual_daily_notes_are_not_read():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        assert read(root / "missing")["complete"] is False
        vault = empty_vault(root / "vault")
        (root / "link").symlink_to(vault)
        assert read(root / "link")["complete"] is False
        settings = vault / ".obsidian/daily-notes.json"
        for odd in ('{"folder":"../outside","format":"YYYY-MM-DD"}', '{"format":"DD.MM.YYYY"}'):
            settings.write_text(odd, encoding="utf-8")
            assert read(vault)["complete"] is False
        settings.unlink()  # Obsidian's own defaults
        assert read(vault)["complete"] is True


def test_a_reader_that_takes_too_long_is_an_incomplete_read():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "one")
        assert read(vault, seconds=0.000001)["warnings"] == ["tasknotes_reader_timeout"]


def test_real_native_linked_and_unlinked_timeblocks_reach_intent():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "linked")
        day = vault / "Daily/2026-11-28.md"
        day.write_text("---\ntimeblocks:\n  - id: block-one\n    title: Linked block\n"
                       "    startTime: '12:00'\n    endTime: '12:30'\n"
                       "    attachments: ['[[Tasks/linked.md]]']\n---\n", encoding="utf-8")
        assert planned(vault) == ("now", ["Linked block"])
        day.write_text("---\ntimeblocks:\n  - id: block-two\n    title: Independent block\n"
                       "    startTime: '12:00'\n    endTime: '12:30'\n---\n", encoding="utf-8")
        assert planned(vault) == ("choose", ["Independent block", "linked"])


def test_upstream_recurrence_expands_and_completed_occurrence_is_not_current():
    with tempfile.TemporaryDirectory() as temp:
        vault = Path(temp) / "vault"
        shutil.copytree(FIXTURE, vault)
        state, labels = planned(vault)
        assert state == "choose" and "Recurring example" in labels, labels
        assert planned(vault, NOW + timedelta(days=1))[0] != "now"


def test_task_projects_are_exposed_as_bounded_names():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "one", extra='projects:\n  - "French speaking"\n  - "[[Areas/Languages|Langs]]"\n'
                                 '  - "[[Areas/Thesis.md]]"\n  - 7\n  - "' + "x" * 121 + '"\n')
        task(vault, "two", scheduled="2026-11-29")
        snapshot = read(vault)
        assert snapshot["complete"], snapshot["warnings"]
        projects = {t["title"]: t.get("projects") for t in snapshot["tasks"]}
        assert projects == {"one": ["French speaking", "Langs", "Thesis"], "two": None}, projects

def test_completion_facts_are_exposed_and_malformed_dates_are_dropped():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "done", extra="status_note: x\ncompletedDate: '2026-11-27T18:00:00Z'\n")
        (vault / "Tasks/done.md").write_text((vault / "Tasks/done.md").read_text().replace("status: open", "status: done"))
        task(vault, "open", extra="completedDate: 'yesterday'\n")
        task(vault, "odd", extra="completedDate: '2026-02-30'\n")
        task(vault, "month13", extra="completedDate: '2026-13-01'\n")
        snapshot = read(vault)
        assert snapshot["complete"], snapshot["warnings"]
        facts = {t["title"]: (t["completed"], t["skipped"], t.get("completedDate"), t.get("dateCreated"))
                 for t in snapshot["tasks"]}
        assert facts == {"done": (True, False, "2026-11-27", "2026-11-20"),
                         "open": (False, False, None, "2026-11-20"),
                         "odd": (False, False, None, "2026-11-20"),
                         "month13": (False, False, None, "2026-11-20")}, facts


def main():
    for name, value in sorted(globals().items()):
        if name.startswith("test_") and callable(value):
            value()
            print(f"PASS {name}")
    print("ALL PASS (TaskNotes real reader acceptance)")


if __name__ == "__main__":
    main()
