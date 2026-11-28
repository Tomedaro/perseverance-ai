"""Normalize private TaskNotes collector metadata into bounded intent evidence."""
from __future__ import annotations

import math
import re
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")
_CLOCK = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d\Z")
_DATETIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:\d{2})?\Z")


def _instant(value: Any, zone: ZoneInfo) -> int:
    if not isinstance(value, str) or not _DATETIME.fullmatch(value):
        raise ValueError("invalid datetime")
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        possibilities = set()
        for fold in (0, 1):
            local = dt.replace(tzinfo=zone, fold=fold)
            stamp = local.timestamp()
            if datetime.fromtimestamp(stamp, zone).replace(tzinfo=None) == dt:
                possibilities.add(stamp)
        if len(possibilities) != 1:
            raise ValueError("ambiguous or nonexistent civil time")
        stamp = possibilities.pop()
    else:
        stamp = dt.timestamp()
    if not math.isfinite(stamp) or stamp <= 0:
        raise ValueError("invalid instant")
    return int(stamp)


def _day(value: Any) -> str:
    if not isinstance(value, str) or not _DATE.fullmatch(value):
        raise ValueError("invalid day")
    datetime.strptime(value, "%Y-%m-%d")
    return value


def _required_text(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("missing text")
    return value


def normalize_tasknotes(snapshot: Any, *, as_of_epoch: int, timezone: str,
                        max_candidates: int = 256, max_interval_seconds: int = 86400
                        ) -> tuple[list[dict], list[str]]:
    """Return no schedule evidence if any relevant source data is incomplete."""
    if isinstance(as_of_epoch, bool) or not isinstance(as_of_epoch, int) or as_of_epoch <= 0:
        raise ValueError("as_of_epoch must be a positive integer")
    for value in (max_candidates, max_interval_seconds):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError("bounds must be positive integers")
    try:
        if not isinstance(timezone, str) or not timezone:
            raise ValueError("missing timezone")
        zone = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        return [], ["tasknotes_incomplete_invalid_timezone"]
    if not isinstance(snapshot, dict):
        return [], ["tasknotes_incomplete_invalid_snapshot"]
    warnings = snapshot.get("warnings")
    if not isinstance(warnings, list) or any(not isinstance(w, str) for w in warnings):
        return [], ["tasknotes_incomplete_invalid_snapshot"]
    warnings = list(warnings)
    if snapshot.get("complete") is not True:
        return [], sorted(set(warnings + ["tasknotes_incomplete"]))
    if not isinstance(snapshot.get("source_version"), str) or not snapshot["source_version"]:
        return [], sorted(set(warnings + ["tasknotes_incomplete_invalid_snapshot"]))
    if any(not isinstance(snapshot.get(key), list) for key in ("tasks", "entries", "timeblocks")):
        return [], sorted(set(warnings + ["tasknotes_incomplete_invalid_snapshot"]))
    candidates: list[dict] = []
    try:
        tasks: dict[str, dict] = {}
        paths: dict[str, list[dict]] = {}
        for task in snapshot["tasks"]:
            if not isinstance(task, dict):
                raise ValueError("invalid task")
            path = _required_text(task.get("path"))
            task_id = _required_text(task.get("id") or path)
            _required_text(task.get("title"))
            if task_id in tasks:
                raise ValueError("duplicate task id")
            tasks[task_id] = task
            paths.setdefault(path, []).append(task)
        for entry in snapshot["entries"]:
            if not isinstance(entry, dict):
                raise ValueError("invalid entry")
            kind = entry.get("type")
            if kind not in ("scheduled", "recurring", "due", "scheduledToDueSpan", "timeEntry"):
                raise ValueError("invalid entry type")
            if kind not in ("scheduled", "recurring"):
                continue
            for flag in ("allDay", "isCompleted", "isSkipped"):
                if not isinstance(entry.get(flag), bool):
                    raise ValueError("invalid entry flag")
            if entry["allDay"] or entry["isCompleted"] or entry["isSkipped"]:
                continue
            task = tasks.get(_required_text(entry.get("taskId")))
            if task is None:
                raise ValueError("missing task")
            if task.get("archived") is True:
                continue
            estimate = task.get("timeEstimate")
            if estimate is None:
                continue
            if isinstance(estimate, bool) or not isinstance(estimate, (int, float)) or not math.isfinite(estimate) or estimate < 0:
                raise ValueError("invalid estimate")
            if estimate == 0:
                continue
            duration = estimate * 60
            if duration > max_interval_seconds or duration != int(duration):
                raise ValueError("excessive estimate")
            scheduled = task.get("scheduled")
            if isinstance(scheduled, str) and _DATE.fullmatch(scheduled):
                _day(scheduled)
                continue
            # The original clock must be valid, even when upstream date arithmetic
            # has normalized a DST gap into a different civil time.
            _instant(scheduled, zone)
            start_text = entry.get("start")
            start = _instant(start_text, zone)
            end = _instant(entry.get("end"), zone)
            if end <= start or end - start != duration:
                raise ValueError("invalid entry interval")
            template = entry.get("recurringTemplateTime")
            if template is not None:
                if not isinstance(template, str) or not _CLOCK.fullmatch(template):
                    raise ValueError("invalid recurrence clock")
                day = _day(entry.get("instanceDate"))
                offset = re.search(r"(Z|[+-]\d{2}:\d{2})$", start_text)
                _instant(day + "T" + template + (offset.group(1) if offset else ""), zone)
            declared = task.get("dateModified")
            declared_at = _instant(declared, zone) if declared is not None else None
            candidates.append({"label": task["title"], "source": "tasknotes_calendar",
                               "identity": _required_text(entry.get("id")), "task_id": task.get("id") or task["path"],
                               "valid_from_epoch": start, "valid_until_epoch": end,
                               "declared_at_epoch": declared_at})
        for block in snapshot["timeblocks"]:
            if not isinstance(block, dict):
                raise ValueError("invalid timeblock")
            day = _day(block.get("day"))
            path = _required_text(block.get("path"))
            block_id = _required_text(block.get("id"))
            title = block.get("title")
            if title is not None and not isinstance(title, str):
                raise ValueError("invalid block title")
            start_clock, end_clock = block.get("startTime"), block.get("endTime")
            if not isinstance(start_clock, str) or not _CLOCK.fullmatch(start_clock) or not isinstance(end_clock, str) or not _CLOCK.fullmatch(end_clock) or end_clock <= start_clock:
                raise ValueError("invalid block clock")
            start, end = _instant(day + "T" + start_clock, zone), _instant(day + "T" + end_clock, zone)
            if end <= start or end - start > max_interval_seconds:
                raise ValueError("invalid block interval")
            attachments = block.get("attachments", [])
            if not isinstance(attachments, list) or any(not isinstance(a, str) for a in attachments):
                raise ValueError("invalid attachments")
            linked = []
            for attachment in attachments:
                match = re.fullmatch(r"\[\[([^\[\]|#]+)\]\]", attachment)
                if not match:
                    raise ValueError("invalid attachment")
                target = match.group(1)
                matches = paths.get(target if target.endswith(".md") else target + ".md", [])
                if len(matches) != 1:
                    raise ValueError("missing or ambiguous attachment")
                linked.append(matches[0])
            if len(linked) > 1:
                raise ValueError("multiple task attachments")
            task = linked[0] if linked else None
            if task and task.get("archived") is True:
                continue
            label = (title or "").strip() or (task["title"] if task else "")
            if not label:
                raise ValueError("unnamed timeblock")
            declared = task.get("dateModified") if task else None
            candidates.append({"label": label, "source": "tasknotes_timeblock",
                               "identity": f"{path}#{day}#{block_id}", "task_id": (task.get("id") or task["path"]) if task else "",
                               "valid_from_epoch": start, "valid_until_epoch": end,
                               "declared_at_epoch": _instant(declared, zone) if declared is not None else None})
        if len(candidates) > max_candidates:
            return [], sorted(set(warnings + ["tasknotes_incomplete_candidates_truncated"]))
    except (ValueError, TypeError, OverflowError, OSError):
        return [], sorted(set(warnings + ["tasknotes_incomplete_invalid_data"]))
    return candidates, sorted(set(warnings))
