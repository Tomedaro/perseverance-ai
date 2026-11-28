"""Deterministic read-only Current Situation projection (M4A.1).

This module joins already-declared intent with bounded local observations.  It
owns no task selection, persistence, model/provider calls, or notification
policy.  The returned dict is private runtime structure, not a public schema.
"""

from __future__ import annotations

import json
import math
import re
import stat
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

_PHONE_LOG_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}[.]jsonl$")
_ANKI_EVENTS = {"opened_ankidroid", "closed_ankidroid"}


@dataclass(frozen=True)
class CurrentSituationPolicy:
    version: str = "m4a1-current-situation-3"
    max_active_session_age_seconds: int = 86400
    desktop_freshness_seconds: int = 180
    phone_freshness_seconds: int = 900
    anki_state_freshness_seconds: int = 7200
    phone_lookback_seconds: int = 86400
    max_future_skew_seconds: int = 300
    max_plan_candidates: int = 256
    max_phone_events: int = 256
    max_json_bytes: int = 64 * 1024
    max_phone_log_bytes: int = 512 * 1024
    max_phone_log_files: int = 3

    def __post_init__(self) -> None:
        for name in (
            "max_active_session_age_seconds",
            "desktop_freshness_seconds",
            "phone_freshness_seconds",
            "anki_state_freshness_seconds",
            "phone_lookback_seconds",
            "max_plan_candidates",
            "max_phone_events",
            "max_json_bytes",
            "max_phone_log_bytes",
            "max_phone_log_files",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        if (
            isinstance(self.max_future_skew_seconds, bool)
            or not isinstance(self.max_future_skew_seconds, int)
            or self.max_future_skew_seconds < 0
        ):
            raise ValueError("max_future_skew_seconds must be a non-negative integer")
        if not isinstance(self.version, str) or not self.version.strip():
            raise ValueError("version must be a non-empty string")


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


def _time(value: Any) -> int | None:
    direct = _epoch(value)
    if direct is not None:
        return direct
    text = _text(value, 100)
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    try:
        return int(parsed.timestamp())
    except (OSError, OverflowError, ValueError):
        return None


def _warnings(*groups: Sequence[str]) -> list[str]:
    return sorted({item for group in groups for item in group if item})


def _unresolved_intent() -> dict[str, Any]:
    return {
        "resolution_status": "unresolved",
        "freshness": "unknown",
        "source": "none",
        "label": "",
        "mode": "",
        "session_id": "",
        "confidence": "unknown",
        "valid_from_epoch": None,
        "valid_until_epoch": None,
        "candidates": [],
    }


def project_intent(
    active_session: Mapping[str, Any] | None,
    plan_candidates: Sequence[Mapping[str, Any]] | None,
    *,
    as_of_epoch: int,
    policy: CurrentSituationPolicy,
) -> tuple[dict[str, Any], list[str]]:
    warnings: list[str] = []

    session_result = None
    started = None
    if isinstance(active_session, Mapping):
        session_id = _text(active_session.get("session_id"), 160)
        task = _text(active_session.get("task"))
        if _text(active_session.get("status"), 40).lower() == "active" and session_id and task:
            started = _time(active_session.get("started_at"))
            planned_end = _time(active_session.get("planned_end_at"))
            freshness = "fresh"
            if started is None:
                freshness = "unknown"
                warnings.append("active_session_missing_or_invalid_start")
            elif started > as_of_epoch:
                freshness = "unknown"
                warnings.append("active_session_start_exceeds_future_skew")
            elif as_of_epoch - started > policy.max_active_session_age_seconds:
                freshness = "stale"
                warnings.append("active_session_age_exceeds_policy")
            if active_session.get("planned_end_at") is not None and (
                planned_end is None or (started is not None and planned_end <= started)
            ):
                freshness = "unknown"
                warnings.append("active_session_invalid_end")
            elif planned_end is not None and as_of_epoch > planned_end:
                freshness = "stale"
                warnings.append("active_session_past_planned_end")
            session_result = {
                "resolution_status": "resolved",
                "freshness": freshness,
                "source": "active_session",
                "label": task,
                "mode": _text(active_session.get("mode"), 80).lower(),
                "session_id": session_id,
                "task_id": _text(active_session.get("task_id"), 500),
                "confidence": "explicit",
                "valid_from_epoch": started,
                "valid_until_epoch": planned_end,
                "candidates": [],
            }

    active: list[dict[str, Any]] = []
    plans_incomplete = False
    if isinstance(plan_candidates, Sequence) and not isinstance(plan_candidates, (str, bytes)):
        if len(plan_candidates) > policy.max_plan_candidates:
            warnings.append("plan_candidates_truncated")
            plans_incomplete = True
        else:
            for candidate in plan_candidates:
                if not isinstance(candidate, Mapping):
                    warnings.append("plan_candidate_invalid")
                    plans_incomplete = True
                    active = []
                    break
                label = _text(candidate.get("label") or candidate.get("task") or candidate.get("text"))
                start = _epoch(candidate.get("valid_from_epoch"))
                end = _epoch(candidate.get("valid_until_epoch"))
                if not label or start is None or end is None:
                    if label and candidate.get("scheduled"):
                        warnings.append("plan_candidate_without_explicit_interval_ignored")
                    continue
                if end <= start:
                    warnings.append("plan_candidate_invalid_interval")
                    continue
                if start <= as_of_epoch < end:
                    active.append({
                        "label": label,
                        "mode": _text(candidate.get("mode"), 80).lower(),
                        "source": _text(candidate.get("source"), 80) or "normalized_plan",
                        "identity": _text(candidate.get("identity"), 500),
                        "task_id": _text(candidate.get("task_id"), 500),
                        "valid_from_epoch": start,
                        "valid_until_epoch": end,
                        "declared_at_epoch": _epoch(candidate.get("declared_at_epoch")),
                    })

    active.sort(key=lambda item: (
        item["valid_from_epoch"], item["valid_until_epoch"], item["label"],
        item["source"], item["identity"]
    ))
    if session_result and session_result["freshness"] == "fresh":
        conflicts = [
            item for item in active
            if not (session_result["task_id"] and item["task_id"] == session_result["task_id"])
            and (item["declared_at_epoch"] is None or item["declared_at_epoch"] > started)
        ]
        if not conflicts:
            return session_result, warnings
        result = _unresolved_intent()
        result.update({
            "resolution_status": "ambiguous", "freshness": "fresh",
            "source": "active_session_and_plan", "confidence": "unknown",
            "candidates": [session_result, *conflicts],
        })
        return result, warnings

    # A task represented by both a calendar occurrence and a timeblock is one
    # commitment. Keep every representation as provenance.
    groups: list[list[dict[str, Any]]] = []
    by_task: dict[str, list[dict[str, Any]]] = {}
    for item in active:
        task_id = item["task_id"]
        if task_id and task_id in by_task:
            by_task[task_id].append(item)
        else:
            group = [item]
            groups.append(group)
            if task_id:
                by_task[task_id] = group
    if not groups:
        return (session_result if session_result and not plans_incomplete else _unresolved_intent()), warnings
    if len(groups) > 1:
        result = _unresolved_intent()
        result.update({
            "resolution_status": "ambiguous", "freshness": "fresh",
            "source": "normalized_plan", "confidence": "derived",
            "candidates": active,
        })
        return result, warnings

    selected = groups[0][0]
    result = _unresolved_intent()
    result.update({
        "resolution_status": "resolved", "freshness": "fresh",
        "source": "normalized_plan", "label": selected["label"],
        "mode": selected["mode"], "confidence": "derived",
        "identity": selected["identity"], "task_id": selected["task_id"],
        "valid_from_epoch": selected["valid_from_epoch"],
        "valid_until_epoch": selected["valid_until_epoch"],
        "candidates": groups[0],
    })
    return result, warnings


def project_desktop(
    snapshot: Mapping[str, Any] | None,
    *,
    as_of_epoch: int,
    policy: CurrentSituationPolicy,
) -> tuple[dict[str, Any], list[str]]:
    result = {
        "availability": "unavailable",
        "activity_state": "unknown",
        "observed_at_epoch": None,
        "source": "desktop_now",
        "app": "",
        "title": "",
        "afk": "",
        "coach_verdict": "",
        "coach_reason": "",
        "session_id": "",
        "domain": "",
    }
    if not isinstance(snapshot, Mapping) or not snapshot:
        return result, []

    observed = _time(snapshot.get("updated_at"))
    result.update({
        "source": _text(snapshot.get("source"), 40) or "desktop_now",
        "domain": _text(snapshot.get("domain"), 253).lower(),
        "observed_at_epoch": observed,
        "app": _text(snapshot.get("app"), 300),
        "title": _text(snapshot.get("title")),
        "afk": _text(snapshot.get("afk"), 80).lower(),
        "coach_verdict": _text(snapshot.get("verdict"), 80).lower(),
        "coach_reason": _text(snapshot.get("reason")),
        "session_id": _text(snapshot.get("session_id"), 160),
    })
    if observed is None:
        return result, ["desktop_missing_or_invalid_updated_at"]
    if observed > as_of_epoch + policy.max_future_skew_seconds:
        result["availability"] = "stale"
        return result, ["desktop_timestamp_exceeds_future_skew"]
    if as_of_epoch - observed > policy.desktop_freshness_seconds:
        result["availability"] = "stale"
        return result, ["desktop_observation_stale"]

    result["availability"] = "fresh"
    window_stale = bool(snapshot.get("window_event_stale"))
    afk_stale = bool(snapshot.get("afk_event_stale"))
    if result["afk"] == "afk" and not afk_stale:
        result["activity_state"] = "idle"
    elif not window_stale and (
        result["app"] or result["title"] or (result["afk"] and not afk_stale)
    ):
        result["activity_state"] = "active"
    return result, []


def project_phone(
    events: Sequence[Mapping[str, Any]] | None,
    *,
    as_of_epoch: int,
    policy: CurrentSituationPolicy,
) -> tuple[dict[str, Any], list[str]]:
    result = {
        "availability": "unavailable",
        "observed_at_epoch": None,
        "source": "phone_events",
        "latest_event": {
            "name": "",
            "observed_at_epoch": None,
            "availability": "unavailable",
            "producer": "",
            "device": "",
        },
        "anki": {
            "state": "unknown",
            "observed_at_epoch": None,
            "availability": "unavailable",
            "event": "",
            "producer": "",
            "device": "",
        },
    }
    if not isinstance(events, Sequence) or isinstance(events, (str, bytes)):
        return result, []

    warnings: list[str] = []
    normalized: list[tuple[int, int, str, str, str]] = []
    for index, event in enumerate(events):
        if not isinstance(event, Mapping):
            continue
        epoch = _epoch(event.get("timestamp_epoch"))
        name = _text(event.get("event") or event.get("event_type"), 120).lower()
        producer = _text(event.get("source"), 120)
        device = _text(event.get("device"), 120)
        if epoch is None or not name:
            warnings.append("phone_event_missing_occurrence")
            continue
        if epoch > as_of_epoch + policy.max_future_skew_seconds:
            warnings.append("phone_event_exceeds_future_skew")
            continue
        if as_of_epoch - epoch <= policy.phone_lookback_seconds:
            normalized.append((epoch, index, name, producer, device))

    normalized.sort(key=lambda item: (item[0], item[1]))
    if len(normalized) > policy.max_phone_events:
        normalized = normalized[-policy.max_phone_events :]
        warnings.append("phone_events_truncated")
    if not normalized:
        return result, warnings

    latest_epoch, _, latest_name, latest_producer, latest_device = normalized[-1]
    latest_availability = (
        "fresh" if as_of_epoch - latest_epoch <= policy.phone_freshness_seconds else "stale"
    )
    result.update({
        "observed_at_epoch": latest_epoch,
        "availability": latest_availability,
    })
    result["latest_event"].update({
        "name": latest_name,
        "observed_at_epoch": latest_epoch,
        "availability": latest_availability,
        "producer": latest_producer,
        "device": latest_device,
    })

    anki = [item for item in normalized if item[2] in _ANKI_EVENTS]
    if not anki:
        return result, warnings

    last_epoch = anki[-1][0]
    same_time = {name for epoch, _, name, _, _ in anki if epoch == last_epoch}
    if same_time == _ANKI_EVENTS:
        result["anki"].update({
            "observed_at_epoch": last_epoch,
            "availability": "fresh"
            if as_of_epoch - last_epoch <= policy.anki_state_freshness_seconds
            else "stale",
        })
        warnings.append("phone_anki_same_timestamp_conflict")
        return result, warnings

    last_epoch, _, last_name, last_producer, last_device = anki[-1]
    anki_availability = (
        "fresh"
        if as_of_epoch - last_epoch <= policy.anki_state_freshness_seconds
        else "stale"
    )
    result["anki"].update({
        "observed_at_epoch": last_epoch,
        "availability": anki_availability,
        "event": last_name,
        "producer": last_producer,
        "device": last_device,
    })
    if anki_availability == "stale":
        warnings.append("phone_anki_state_stale")
        return result, warnings

    result["anki"]["state"] = "open" if last_name == "opened_ankidroid" else "closed"
    return result, warnings


def project_relation(
    intent: Mapping[str, Any],
    desktop: Mapping[str, Any],
    phone: Mapping[str, Any],
) -> tuple[dict[str, Any], list[str]]:
    if intent.get("resolution_status") != "resolved":
        return {"status": "not_applicable", "confidence": "unknown", "basis": []}, []

    if (
        _text(intent.get("mode"), 80).lower() == "anki"
        and isinstance(phone.get("anki"), Mapping)
        and phone["anki"].get("availability") == "fresh"
        and phone["anki"].get("state") == "open"
    ):
        return {
            "status": "aligned",
            "confidence": "strong",
            "basis": ["phone_anki_open_matches_anki_mode"],
        }, []

    warnings: list[str] = []
    if desktop.get("availability") == "fresh" and intent.get("source") == "active_session":
        expected = _text(intent.get("session_id"), 160)
        observed = _text(desktop.get("session_id"), 160)
        verdict = _text(desktop.get("coach_verdict"), 80).lower()
        if observed and observed != expected:
            warnings.append("desktop_coach_session_mismatch_ignored")
        elif observed == expected and observed:
            if verdict == "off_task":
                return {
                    "status": "likely_diverged",
                    "confidence": "moderate",
                    "basis": ["matching_coach_off_task_advisory"],
                }, warnings
            if verdict == "on_task":
                return {
                    "status": "ambiguous",
                    "confidence": "weak",
                    "basis": ["matching_coach_on_task_advisory_only"],
                }, warnings

    return {"status": "ambiguous", "confidence": "unknown", "basis": []}, warnings


def build_current_situation(
    *,
    as_of_epoch: int,
    policy: CurrentSituationPolicy = DEFAULT_POLICY,
    active_session: Mapping[str, Any] | None = None,
    plan_candidates: Sequence[Mapping[str, Any]] | None = None,
    desktop_snapshot: Mapping[str, Any] | None = None,
    phone_events: Sequence[Mapping[str, Any]] | None = None,
    source_warnings: Sequence[str] = (),
) -> dict[str, Any]:
    if isinstance(as_of_epoch, bool) or not isinstance(as_of_epoch, int) or as_of_epoch <= 0:
        raise ValueError("as_of_epoch must be a positive integer")

    intent, w1 = project_intent(
        active_session, plan_candidates, as_of_epoch=as_of_epoch, policy=policy
    )
    desktop, w2 = project_desktop(desktop_snapshot, as_of_epoch=as_of_epoch, policy=policy)
    phone, w3 = project_phone(phone_events, as_of_epoch=as_of_epoch, policy=policy)
    relation, w4 = project_relation(intent, desktop, phone)
    return {
        "projection_kind": "current_situation",
        "as_of_epoch": as_of_epoch,
        "policy_version": policy.version,
        "declared_intent": intent,
        "observations": {"desktop": desktop, "phone": phone},
        "activity_relation": relation,
        "warnings": _warnings(source_warnings, w1, w2, w3, w4),
    }


def _fixed_path_lstat(
    root: Path, relative: str, *, warning: str
) -> tuple[Path | None, Any | None, list[str]]:
    rel = Path(relative)
    if rel.is_absolute() or not rel.parts or any(part in ("", ".", "..") for part in rel.parts):
        raise ValueError("relative evidence path must be fixed and traversal-free")
    current = root
    for index, part in enumerate(rel.parts):
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            return None, None, []
        except OSError:
            return None, None, [f"{warning}_stat_failed"]
        if stat.S_ISLNK(info.st_mode):
            suffix = "symlink_refused" if index == len(rel.parts) - 1 else "path_component_symlink_refused"
            return None, None, [f"{warning}_{suffix}"]
        if index < len(rel.parts) - 1 and not stat.S_ISDIR(info.st_mode):
            return None, None, [f"{warning}_path_component_not_directory"]
    return current, info, []


def _read_json_object(
    root: Path, relative: str, *, max_bytes: int, warning: str
) -> tuple[dict[str, Any] | None, list[str]]:
    path, info, path_warnings = _fixed_path_lstat(root, relative, warning=warning)
    if path is None or info is None:
        return None, path_warnings
    if not stat.S_ISREG(info.st_mode):
        return None, [f"{warning}_not_regular_file"]
    if info.st_size > max_bytes:
        return None, [f"{warning}_too_large"]
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None, [f"{warning}_invalid_json"]
    return (value, []) if isinstance(value, dict) else (None, [f"{warning}_not_object"])


def _read_phone_events(
    root: Path, policy: CurrentSituationPolicy
) -> tuple[list[dict[str, Any]], list[str]]:
    directory, info, path_warnings = _fixed_path_lstat(
        root, "events/phone", warning="phone_events_directory"
    )
    if directory is None or info is None:
        return [], path_warnings
    if not stat.S_ISDIR(info.st_mode):
        return [], ["phone_events_directory_not_directory"]

    warnings: list[str] = []
    try:
        paths = [
            path for path in directory.iterdir()
            if not path.name.startswith(".") and _PHONE_LOG_RE.fullmatch(path.name)
        ]
    except OSError:
        return [], ["phone_events_directory_read_failed"]
    paths.sort(key=lambda path: path.name, reverse=True)
    if len(paths) > policy.max_phone_log_files:
        paths = paths[: policy.max_phone_log_files]
        warnings.append("phone_log_files_truncated")

    events: list[dict[str, Any]] = []
    for path in reversed(paths):
        try:
            info = path.lstat()
        except OSError:
            warnings.append("phone_log_stat_failed")
            continue
        if stat.S_ISLNK(info.st_mode):
            warnings.append("phone_log_symlink_refused")
            continue
        if not stat.S_ISREG(info.st_mode):
            warnings.append("phone_log_not_regular_file")
            continue
        if info.st_size > policy.max_phone_log_bytes:
            warnings.append("phone_log_too_large")
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeError):
            warnings.append("phone_log_read_failed")
            continue
        for line in lines:
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError:
                warnings.append("phone_log_invalid_json_line")
                continue
            if isinstance(value, dict):
                events.append(value)
            else:
                warnings.append("phone_log_non_object_line")
    return events, warnings


def build_current_situation_from_ai_dir(
    ai_dir: str | Path,
    *,
    as_of_epoch: int,
    policy: CurrentSituationPolicy = DEFAULT_POLICY,
    plan_candidates: Sequence[Mapping[str, Any]] | None = None,
    desktop_snapshot: Mapping[str, Any] | None = None,
    desktop_warnings: Sequence[str] = (),
) -> dict[str, Any]:
    """Read only known evidence paths.

    A supplied ``desktop_snapshot`` (e.g. from ActivityWatch) replaces the
    legacy coach file as the desktop observation source.
    """

    root = Path(ai_dir).expanduser()
    session, w1 = _read_json_object(
        root, "state/session/current.json", max_bytes=policy.max_json_bytes,
        warning="active_session",
    )
    if desktop_snapshot is None:
        desktop, w2 = _read_json_object(
            root, "state/desktop/now.json", max_bytes=policy.max_json_bytes,
            warning="desktop_now",
        )
    else:
        desktop, w2 = desktop_snapshot, list(desktop_warnings)
    phone, w3 = _read_phone_events(root, policy)
    return build_current_situation(
        as_of_epoch=as_of_epoch,
        policy=policy,
        active_session=session,
        plan_candidates=plan_candidates,
        desktop_snapshot=desktop,
        phone_events=phone,
        source_warnings=_warnings(w1, w2, w3),
    )
