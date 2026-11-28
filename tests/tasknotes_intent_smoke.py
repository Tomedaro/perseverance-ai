#!/usr/bin/env python3
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone

from ai_system.current_situation import build_current_situation
from ai_system.tasknotes_intent import normalize_tasknotes

NOW = int(datetime(2026, 3, 7, 10, 15, tzinfo=timezone.utc).timestamp())


def snapshot():
    return {
        "source_version": "synthetic", "complete": True, "warnings": [],
        "tasks": [{"id": "a", "path": "tasks/a.md", "title": "Alpha",
                   "scheduled": "2026-03-07T10:00", "timeEstimate": 30,
                   "dateModified": "2026-03-01T12:00:00Z"}],
        "entries": [{"id": "scheduled-a", "taskId": "a", "type": "scheduled",
                     "start": "2026-03-07T10:00", "end": "2026-03-07T10:30",
                     "allDay": False, "isCompleted": False, "isSkipped": False}],
        "timeblocks": [],
    }


def normalize(data, zone="UTC", **kwargs):
    return normalize_tasknotes(data, as_of_epoch=NOW, timezone=zone, **kwargs)


def test_calendar_bounds_and_untrusted_defaults():
    data = snapshot()
    candidates, warnings = normalize(data)
    assert not warnings and len(candidates) == 1
    c = candidates[0]
    assert c["valid_from_epoch"] == NOW - 900 and c["valid_until_epoch"] == NOW + 900
    for change in ({"timeEstimate": None}, {"timeEstimate": 0}, {"scheduled": "2026-03-07"}):
        data = snapshot()
        data["tasks"][0].update(change)
        assert normalize(data)[0] == []
    for field in ("allDay", "isCompleted", "isSkipped"):
        data = snapshot()
        data["entries"][0][field] = True
        assert normalize(data)[0] == []
    for kind in ("due", "scheduledToDueSpan", "timeEntry"):
        data = snapshot()
        data["entries"][0]["type"] = kind
        assert normalize(data)[0] == []


def test_path_identity_and_calendar_duration_must_agree():
    data = snapshot()
    del data["tasks"][0]["id"]
    data["entries"][0]["taskId"] = "tasks/a.md"
    assert normalize(data)[0][0]["task_id"] == "tasks/a.md"
    data["entries"][0]["end"] = "2026-03-07T11:00"
    assert not normalize(data)[0]


def test_native_blocks_links_overlap_and_exclusive_end():
    data = snapshot()
    data["timeblocks"] = [{"day": "2026-03-07", "path": "daily/2026-03-07.md",
                           "id": "b", "title": "Work", "startTime": "10:00",
                           "endTime": "10:30", "attachments": ["[[tasks/a]]"]}]
    candidates, warnings = normalize(data)
    assert not warnings and candidates[1]["task_id"] == "a"
    result = build_current_situation(as_of_epoch=NOW, plan_candidates=candidates)
    assert result["declared_intent"]["resolution_status"] == "resolved"
    assert len(result["declared_intent"]["candidates"]) == 2
    data["timeblocks"][0]["attachments"] = []
    candidates, warnings = normalize(data)
    assert not warnings and candidates[1]["task_id"] == ""
    assert build_current_situation(as_of_epoch=NOW, plan_candidates=candidates)["declared_intent"]["resolution_status"] == "ambiguous"
    later = build_current_situation(as_of_epoch=NOW + 900, plan_candidates=candidates)
    assert later["declared_intent"]["resolution_status"] == "unresolved"
    for links in (["[[a]]"], ["[[tasks/a.md]]", "[[tasks/a]]"]):
        data["timeblocks"][0]["attachments"] = links
        assert not normalize(data)[0] and normalize(data)[1]
    data["timeblocks"][0].update(attachments=[], startTime="23:30", endTime="00:30")
    assert not normalize(data)[0] and normalize(data)[1]


def test_dst_gaps_folds_and_explicit_offsets():
    for date, clock in (("2026-03-08", "02:30"), ("2026-11-01", "01:30")):
        data = snapshot()
        data["tasks"][0]["scheduled"] = date + "T" + clock
        data["entries"][0].update(start=date + "T" + clock, end=date + "T03:30")
        assert not normalize(data, "America/New_York")[0]
        data["tasks"][0]["scheduled"] = date + "T" + clock + "-05:00"
        end_clock = "03:00" if clock == "02:30" else "02:00"
        data["entries"][0].update(start=date + "T" + clock + "-05:00", end=date + "T" + end_clock + "-05:00")
        assert normalize(data, "America/New_York")[0]
    data = snapshot()
    data["entries"][0].update(type="recurring", instanceDate="2026-03-08",
                              recurringTemplateTime="02:30", start="2026-03-08T03:30",
                              end="2026-03-08T04:00")
    assert not normalize(data, "America/New_York")[0]


def test_incomplete_malformed_and_overflow_never_return_prefix():
    for mutation in (lambda x: x.update(complete=False),
                     lambda x: x["tasks"][0].update(timeEstimate=False),
                     lambda x: x["entries"].append({"type": "scheduled"}),
                     lambda x: x["tasks"].append(deepcopy(x["tasks"][0]))):
        data = snapshot()
        mutation(data)
        candidates, warnings = normalize(data)
        assert not candidates and any(w.startswith("tasknotes_incomplete") for w in warnings)
    data = snapshot()
    data["entries"].append(dict(data["entries"][0], id="another"))
    assert not normalize(data, max_candidates=1)[0]
    assert not normalize(data, zone="Not/A_Zone")[0]
    data = snapshot()
    data["tasks"][0]["scheduled"] = "2026-02-30T10:00"
    assert not normalize(data)[0]


def main():
    tests = [value for name, value in sorted(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"ALL PASS ({len(tests)} tests)")


if __name__ == "__main__":
    main()
