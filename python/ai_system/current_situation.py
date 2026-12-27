"""What the user planned for this moment and, for the planner, whether the computer is in use. Read-only.

A plan counts as current only with a start and an end around now. Two different tasks at once stay ambiguous: the code
never chooses between them.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .activitywatch_observation import ActivityWatchPolicy, read_activitywatch_snapshot
from .tasknotes_intent import normalize_tasknotes
from .tasknotes_reader import TaskNotesReadPolicy, read_tasknotes_snapshot


@dataclass(frozen=True)
class CurrentSituationPolicy:
    desktop_freshness_seconds: int = 180
    max_future_skew_seconds: int = 300
    max_plan_candidates: int = 256


DEFAULT_POLICY = CurrentSituationPolicy()


def _text(value: Any, limit: int = 500) -> str:
    return "" if value is None else str(value).strip()[:limit]


def _epoch(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return int(number) if math.isfinite(number) and number > 0 else None


def _unresolved() -> dict[str, Any]:
    return {"resolution_status": "unresolved", "source": "none", "label": "", "candidates": []}


def project_intent(plan_candidates: Sequence[Mapping[str, Any]], *, as_of_epoch: int,
                   policy: CurrentSituationPolicy) -> tuple[dict[str, Any], list[str]]:
    if len(plan_candidates) > policy.max_plan_candidates:
        return _unresolved(), ["plan_candidates_truncated"]
    warnings: list[str] = []
    active: list[dict[str, Any]] = []
    for candidate in plan_candidates:
        label = _text(candidate.get("label"))
        start = _epoch(candidate.get("valid_from_epoch"))
        end = _epoch(candidate.get("valid_until_epoch"))
        if not label or start is None or end is None:
            continue  # a day without a time is not a plan for this moment
        if end <= start:
            warnings.append("plan_candidate_invalid_interval")
        elif start <= as_of_epoch < end:
            active.append({
                "label": label, "source": _text(candidate.get("source"), 80) or "normalized_plan",
                "identity": _text(candidate.get("identity"), 500), "task_id": _text(candidate.get("task_id"), 500),
                "valid_from_epoch": start, "valid_until_epoch": end,
                "declared_at_epoch": _epoch(candidate.get("declared_at_epoch"))})
    active.sort(key=lambda c: (c["valid_from_epoch"], c["valid_until_epoch"], c["label"], c["source"], c["identity"]))

    # A calendar entry and a time block of the same task are one commitment; both are kept as its evidence.
    groups: dict[Any, list[dict[str, Any]]] = {}
    for number, item in enumerate(active):
        groups.setdefault(item["task_id"] or number, []).append(item)
    if not groups:
        return _unresolved(), warnings
    if len(groups) > 1:
        return {**_unresolved(), "resolution_status": "ambiguous", "source": "normalized_plan", "candidates": active}, warnings
    [group] = groups.values()
    first = {key: group[0][key] for key in ("label", "identity", "task_id", "valid_from_epoch", "valid_until_epoch")}
    return {"resolution_status": "resolved", "source": "normalized_plan", **first, "candidates": group}, warnings


def project_desktop(snapshot: Mapping[str, Any] | None, *, as_of_epoch: int,
                    policy: CurrentSituationPolicy) -> tuple[dict[str, Any], list[str]]:
    """Whether the computer is in use. Old or missing data is never read as idle."""
    if not snapshot:
        return {"availability": "unavailable", "activity_state": "unknown", "app": "", "domain": ""}, []
    observed = _epoch(snapshot.get("updated_at"))
    result = {"availability": "unavailable", "activity_state": "unknown",
              "app": _text(snapshot.get("app"), 300), "domain": _text(snapshot.get("domain"), 253).lower()}
    if observed is None:
        return result, ["desktop_missing_or_invalid_updated_at"]
    if observed > as_of_epoch + policy.max_future_skew_seconds:
        return {**result, "availability": "stale"}, ["desktop_timestamp_exceeds_future_skew"]
    if as_of_epoch - observed > policy.desktop_freshness_seconds:
        return {**result, "availability": "stale"}, ["desktop_observation_stale"]
    afk = "" if snapshot.get("afk_event_stale") else _text(snapshot.get("afk"), 80).lower()
    if afk == "afk":
        state = "idle"
    elif not snapshot.get("window_event_stale") and (result["app"] or afk):
        state = "active"
    else:
        state = "unknown"
    return {**result, "availability": "fresh", "activity_state": state}, []


def build_current_situation(*, as_of_epoch: int, policy: CurrentSituationPolicy = DEFAULT_POLICY,
                            plan_candidates: Sequence[Mapping[str, Any]] = (),
                            desktop_snapshot: Mapping[str, Any] | None = None,
                            source_warnings: Sequence[str] = ()) -> dict[str, Any]:
    intent, intent_warnings = project_intent(plan_candidates, as_of_epoch=as_of_epoch, policy=policy)
    desktop, desktop_warnings = project_desktop(desktop_snapshot, as_of_epoch=as_of_epoch, policy=policy)
    return {"declared_intent": intent, "observations": {"desktop": desktop},
            "warnings": sorted({*source_warnings, *intent_warnings, *desktop_warnings})}


def build_tasknotes_situation(vault: str | Path, *, as_of_epoch: int, timezone_name: str,
                              read_policy: TaskNotesReadPolicy = TaskNotesReadPolicy(),
                              activitywatch: ActivityWatchPolicy | None = None,
                              snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
    if snapshot is None:
        snapshot = read_tasknotes_snapshot(vault, as_of_epoch=as_of_epoch, timezone_name=timezone_name, policy=read_policy)
    candidates, warnings = normalize_tasknotes(snapshot, as_of_epoch=as_of_epoch, timezone=timezone_name,
                                               max_candidates=read_policy.max_records)
    desktop, desktop_warnings = None, []
    if activitywatch is not None:
        desktop, desktop_warnings = read_activitywatch_snapshot(as_of_epoch=as_of_epoch, policy=activitywatch)
    situation = build_current_situation(as_of_epoch=as_of_epoch, plan_candidates=candidates, desktop_snapshot=desktop,
                                        source_warnings=[*warnings, *desktop_warnings])
    situation["planning_source"] = {
        "complete": snapshot.get("complete") is True and not any(w.startswith("tasknotes_incomplete") for w in warnings)}
    return situation
