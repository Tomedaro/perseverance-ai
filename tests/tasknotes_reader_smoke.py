#!/usr/bin/env python3
"""Phase 1 executable read-boundary tests using the pinned real collector."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from ai_system.declared_intent_cli import build_tasknotes_situation
from ai_system.tasknotes_reader import TaskNotesReadPolicy, read_tasknotes_snapshot

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "integrations/tasknotes/fixtures/vault"
NOW = int(datetime(2026, 11, 28, 12, 15, tzinfo=timezone.utc).timestamp())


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


def read(vault: Path, **kw):
    return read_tasknotes_snapshot(vault, as_of_epoch=NOW, timezone_name="UTC", **kw)


def test_real_reader_and_current_situation_are_read_only_and_resolve_timed_task():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "write-report")
        before = digest(vault)
        result = build_tasknotes_situation(vault, as_of_epoch=NOW, timezone_name="UTC")
        assert result["planning_source"]["complete"], result["warnings"]
        assert result["declared_intent"]["resolution_status"] == "resolved", result
        assert result["declared_intent"]["label"] == "write-report"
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
        old = read_tasknotes_snapshot(vault, as_of_epoch=NOW, timezone_name="Europe/Paris")
        use_contract(vault, "0.3.0-rc.7")
        new = read_tasknotes_snapshot(vault, as_of_epoch=NOW, timezone_name="Europe/Paris")
        assert new["complete"] and new["tasks"] == old["tasks"] and new["entries"] == old["entries"], new
        for zone, status in (("Europe/Paris", "resolved"), ("UTC", "unresolved")):
            situation = build_tasknotes_situation(vault, as_of_epoch=NOW, timezone_name=zone)
            assert situation["declared_intent"]["resolution_status"] == status, (zone, situation)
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
        result = build_tasknotes_situation(vault, as_of_epoch=NOW, timezone_name="UTC")
        assert result["planning_source"]["complete"], result["warnings"]
        assert result["declared_intent"]["resolution_status"] == "ambiguous"


def test_real_source_overflow_and_malformed_record_fail_closed():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "one")
        task(vault, "two")
        result = read(vault, policy=TaskNotesReadPolicy(max_records=1))
        assert result["complete"] is False, result
        (vault / "Tasks/two.md").write_text("---\ntitle: [broken\n---\n", encoding="utf-8")
        result = read(vault)
        assert result["complete"] is False, result
        assert "possible_task_unreadable" in result["warnings"], result


def test_unrelated_malformed_notes_do_not_block_task_discovery():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "one")
        other = vault / "Notes"
        other.mkdir()
        (other / "ordinary.md").write_text("---\ntitle: [bad\n---\nAn ordinary note about a task.\n", encoding="utf-8")
        (other / "template.md").write_text("---\ndate: <% tp.date.now() %>\n---\nTemplate.\n", encoding="utf-8")
        before = digest(vault)
        result = build_tasknotes_situation(vault, as_of_epoch=NOW, timezone_name="UTC")
        assert result["planning_source"]["complete"], result
        assert result["declared_intent"]["label"] == "one", result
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
        result = build_tasknotes_situation(vault, as_of_epoch=NOW, timezone_name="UTC")
        assert result["planning_source"]["complete"], result
        assert result["declared_intent"]["resolution_status"] == "ambiguous", result
        assert {item["task_id"] for item in result["declared_intent"]["candidates"]} == {
            "elsewhere-front", "elsewhere-body"
        }, result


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
            result = build_tasknotes_situation(vault, as_of_epoch=NOW, timezone_name="UTC")
            assert result["planning_source"]["complete"] is False, result
            assert result["declared_intent"]["resolution_status"] != "resolved", result


def test_malformed_active_daily_note_remains_incomplete():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "one")
        (vault / "Daily/2026-11-28.md").write_text(
            "---\ntimeblocks: [broken\n---\n", encoding="utf-8"
        )
        result = build_tasknotes_situation(vault, as_of_epoch=NOW, timezone_name="UTC")
        assert result["planning_source"]["complete"] is False, result
        assert result["declared_intent"]["resolution_status"] != "resolved", result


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
        result = build_tasknotes_situation(vault, as_of_epoch=NOW, timezone_name="UTC")
        assert result["planning_source"]["complete"], result["warnings"]
        assert result["declared_intent"]["label"] == "one"
        assert digest(vault) == before


def test_missing_vault_bad_metadata_and_invalid_zone_are_unknown():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        assert read(root / "missing")["complete"] is False
        vault = empty_vault(root / "vault")
        assert read_tasknotes_snapshot(vault, as_of_epoch=NOW, timezone_name="Not/AZone")["complete"] is False
        metadata = vault / ".obsidian/daily-notes.json"
        metadata.write_text('{"folder":"../outside","format":"YYYY-MM-DD"}', encoding="utf-8")
        assert read(vault)["complete"] is False


def test_output_and_timeout_limits_do_not_escape_partial_results():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "one")
        result = read(vault, policy=TaskNotesReadPolicy(max_output_bytes=8))
        assert result["complete"] is False
        assert "tasknotes_reader_output_limit" in result["warnings"]
        result = read(vault, policy=TaskNotesReadPolicy(timeout_seconds=0.000001))
        assert result["complete"] is False
        assert "tasknotes_reader_timeout" in result["warnings"]


def test_summary_cli_has_no_task_labels_and_exit_code_tracks_source_availability():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "private-label-do-not-print")
        argv = [sys.executable, "-m", "ai_system.declared_intent_cli", "--vault", str(vault),
                "--timezone", "UTC", "--as-of", str(NOW), "--summary"]
        result = subprocess.run(argv, capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, result.stderr
        output = json.loads(result.stdout)
        assert output["resolution_status"] == "resolved", output
        assert "private-label-do-not-print" not in result.stdout
        argv[argv.index(str(vault))] = str(Path(temp) / "missing")
        result = subprocess.run(argv, capture_output=True, text=True, timeout=30)
        assert result.returncode == 2
        assert json.loads(result.stdout)["planning_source"]["complete"] is False


def test_real_native_linked_and_unlinked_timeblocks_reach_intent():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "linked")
        day = vault / "Daily/2026-11-28.md"
        day.write_text("---\ntimeblocks:\n  - id: block-one\n    title: Linked block\n"
                       "    startTime: '12:00'\n    endTime: '12:30'\n"
                       "    attachments: ['[[Tasks/linked.md]]']\n---\n", encoding="utf-8")
        linked = build_tasknotes_situation(vault, as_of_epoch=NOW, timezone_name="UTC")
        assert linked["planning_source"]["complete"], linked["warnings"]
        assert linked["declared_intent"]["resolution_status"] == "resolved", linked
        day.write_text("---\ntimeblocks:\n  - id: block-two\n    title: Independent block\n"
                       "    startTime: '12:00'\n    endTime: '12:30'\n---\n", encoding="utf-8")
        unlinked = build_tasknotes_situation(vault, as_of_epoch=NOW, timezone_name="UTC")
        assert unlinked["planning_source"]["complete"], unlinked["warnings"]
        assert unlinked["declared_intent"]["resolution_status"] == "ambiguous", unlinked

def test_upstream_recurrence_expands_and_completed_occurrence_is_not_current():
    with tempfile.TemporaryDirectory() as temp:
        vault = Path(temp) / "vault"
        shutil.copytree(FIXTURE, vault)
        today = build_tasknotes_situation(vault, as_of_epoch=NOW, timezone_name="UTC")
        assert today["planning_source"]["complete"], today["warnings"]
        assert today["declared_intent"]["resolution_status"] == "ambiguous", today
        assert any(candidate.get("task_id") == "recurring"
                   for candidate in today["declared_intent"]["candidates"]), today
        tomorrow = build_tasknotes_situation(vault, as_of_epoch=NOW + 86400, timezone_name="UTC")
        assert tomorrow["planning_source"]["complete"], tomorrow["warnings"]
        assert tomorrow["declared_intent"]["resolution_status"] == "unresolved", tomorrow


def test_task_projects_are_exposed_as_bounded_names_and_never_reach_intent():
    with tempfile.TemporaryDirectory() as temp:
        vault = empty_vault(Path(temp) / "vault")
        task(vault, "one", extra='projects:\n  - "French speaking"\n  - "[[Areas/Languages|Langs]]"\n'
                                 '  - "[[Areas/Thesis.md]]"\n  - 7\n  - "' + "x" * 121 + '"\n')
        task(vault, "two", scheduled="2026-11-29")
        snapshot = read(vault)
        assert snapshot["complete"], snapshot["warnings"]
        projects = {t["title"]: t.get("projects") for t in snapshot["tasks"]}
        assert projects == {"one": ["French speaking", "Langs", "Thesis"], "two": None}, projects
        situation = build_tasknotes_situation(vault, as_of_epoch=NOW, timezone_name="UTC", snapshot=snapshot)
        assert "French speaking" not in json.dumps(situation), situation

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
