#!/usr/bin/env python3
"""Static checks for the Tasker 6.7.6-beta operational candidate."""

from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / "task-initiation-bridge" / "tasker" / "operational" / "candidate"
MANIFEST_PATH = CANDIDATE / "manifest.json"
SETUP_PATH = CANDIDATE / "SETUP.md"

passed = 0
failed = 0


def check(description: str, condition: object) -> None:
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL: {description}")


def csv_values(value: str | None) -> set[str]:
    return {part.strip() for part in (value or "").split(",") if part.strip()}


def task_by_name(root: ET.Element, name: str) -> ET.Element | None:
    return next((task for task in root.findall("Task") if task.findtext("nme") == name), None)


def javascript(task: ET.Element | None) -> str:
    if task is None:
        return ""
    chunks: list[str] = []
    for action in task.findall("Action"):
        if action.findtext("code") == "129":
            chunks.append(action.findtext("Str[@sr='arg0']") or "")
    return "\n".join(chunks)


def function_calls(source: str, function_name: str) -> list[str]:
    """Extract direct JS function-call argument text, respecting strings/parens."""
    calls: list[str] = []
    token = function_name + "("
    pos = 0
    while True:
        start = source.find(token, pos)
        if start < 0:
            return calls
        i = start + len(token)
        depth = 1
        quote: str | None = None
        escaped = False
        while i < len(source):
            ch = source[i]
            if quote is not None:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == quote:
                    quote = None
            elif ch in ("'", '"'):
                quote = ch
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    calls.append(source[start + len(token) : i])
                    pos = i + 1
                    break
            i += 1
        else:
            return calls


def split_top_level_args(arguments: str) -> list[str]:
    result: list[str] = []
    start = 0
    depth = 0
    quote: str | None = None
    escaped = False
    for i, ch in enumerate(arguments):
        if quote is not None:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            result.append(arguments[start:i].strip())
            start = i + 1
    result.append(arguments[start:].strip())
    return result


manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
XML_PATH = CANDIDATE / manifest["source_file"]
xml_bytes = XML_PATH.read_bytes()
root = ET.fromstring(xml_bytes)
raw = xml_bytes.decode("utf-8")
setup = SETUP_PATH.read_text(encoding="utf-8")

projects = root.findall("Project")
tasks = root.findall("Task")
profiles = root.findall("Profile")
scenes = root.findall("Scene")
task_ids = {task.findtext("id") for task in tasks}
profile_ids = {profile.findtext("id") for profile in profiles}
task_names = {task.findtext("nme") for task in tasks}
profile_names = {profile.findtext("nme") for profile in profiles}
scene_names = {scene.findtext("nme") for scene in scenes}

print("=== operational Tasker candidate structure ===")
check("root is TaskerData", root.tag == "TaskerData")
check("target version is explicit", root.attrib.get("tv") == manifest["tasker_version"] == "6.7.6-beta")
check("manifest source file exists", XML_PATH.is_file())
check("manifest hash matches", hashlib.sha256(xml_bytes).hexdigest() == manifest["source_sha256"])
check("candidate is not claimed export-round-trip verified", manifest["round_trip_verified"] is False)
check("manifest records core live round trip", manifest.get("live_core_round_trip_verified") is True)
check("manifest records safe repository default", manifest["repository_bridge_state"] == "safe-default-off")
check("project count is one", len(projects) == 1)
check("task count matches manifest", len(tasks) == manifest["expected_tasks"] == 15)
check("profile count matches manifest", len(profiles) == manifest["expected_profiles"] == 3)
check("scene count matches manifest", len(scenes) == manifest["expected_scenes"] == 1)
check("task IDs are unique", len(task_ids) == len(tasks) and None not in task_ids)
check("profile IDs are unique", len(profile_ids) == len(profiles) and None not in profile_ids)
check("task names are unique", len(task_names) == len(tasks) and None not in task_names)
check("profile names are unique", len(profile_names) == len(profiles) and None not in profile_names)
check("scene names are unique", len(scene_names) == len(scenes) and None not in scene_names)

expected_tasks = {
    "PAI TI Setup", "PAI TI Self Test", "PAI TI Queue Stuck", "PAI TI Scan Cards",
    "PAI TI Notify Card", "PAI TI Open Card", "PAI TI Respond Start",
    "PAI TI Respond Shrink", "PAI TI Respond Blocked", "PAI TI Respond Defer",
    "PAI TI Cancel Card UI", "PAI TI Diagnostics", "PAI TI Boot Scan",
    "PAI TI Safe Mode", "PAI TI Scene Host",
}
expected_profiles = {
    "PAI TI Card Directory Changed", "PAI TI Device Booted", "PAI TI Notification Clicked",
}
check("task inventory is exact", task_names == expected_tasks)
check("profile inventory is exact", profile_names == expected_profiles)
check("scene name is exact", scene_names == {"PAI TI Card"})

project = projects[0] if len(projects) == 1 else None
check("project name is exact", project is not None and project.findtext("name") == "Perseverance Task Initiation")
check("project task membership is exact", project is not None and csv_values(project.findtext("tids")) == task_ids)
check("project profile membership is exact", project is not None and csv_values(project.findtext("pids")) == profile_ids)
check("project scene membership is exact", project is not None and project.findtext("scenes") == "PAI TI Card")

name_to_task_id = {task.findtext("nme"): task.findtext("id") for task in tasks}
profile_targets = {profile.findtext("nme"): profile.findtext("mid0") for profile in profiles}
check("directory profile targets scanner", profile_targets.get("PAI TI Card Directory Changed") == name_to_task_id.get("PAI TI Scan Cards"))
check("boot profile targets boot scan", profile_targets.get("PAI TI Device Booted") == name_to_task_id.get("PAI TI Boot Scan"))
check("notification click targets Start", profile_targets.get("PAI TI Notification Clicked") == name_to_task_id.get("PAI TI Respond Start"))

print("=== public transport boundaries ===")
for schema in (
    "task_initiation_stuck.v1", "task_initiation_card.v1",
    "task_initiation_response.v1", "task_initiation_card_receipt.v1",
):
    check(f"contains {schema}", schema in raw)
for path in (
    "inbox/task-initiation/stuck", "inbox/task-initiation/responses",
    "inbox/task-initiation/receipts", "outbox/to-phone/task-initiation/cards",
    "outbox/to-phone/task-initiation/cards-closed",
):
    check(f"contains queue path {path}", path in raw)
check("no hard-coded Android root", "/storage/emulated/" not in raw)
check("atomic hidden-partial publication remains", ".json.partial" in raw and "mv " in raw)
check("existing final queue files are not overwritten", "exit 17" in raw)

print("=== authority and dependency boundary ===")
action_codes = Counter(action.findtext("code") for task in tasks for action in task.findall("Action"))
check("native action-code allowlist is exact", set(action_codes) <= {"129", "479", "523", "779"})
all_js = "\n".join(javascript(task) for task in tasks)
for forbidden in ("XMLHttpRequest", "fetch(", "browseURL(", "sendIntent(", "http://", "https://"):
    check(f"no network primitive {forbidden}", forbidden not in all_js)
shell_calls = function_calls(all_js, "shell")
check("shell calls exist", bool(shell_calls))
check(
    "every shell call explicitly disables root",
    all(len(split_top_level_args(call)) >= 2 and split_top_level_args(call)[1] == "false" for call in shell_calls),
)

print("=== scanner compatibility hardening ===")
scan_js = javascript(task_by_name(root, "PAI TI Scan Cards"))
self_test_js = javascript(task_by_name(root, "PAI TI Self Test"))
diagnostics_js = javascript(task_by_name(root, "PAI TI Diagnostics"))
check("operational project has no listFiles calls", "listFiles(" not in raw)
check("scanner emits readable-directory sentinel", "PAI_DIR_OK" in scan_js)
check("scanner distinguishes missing directory", "PAI_DIR_MISSING" in scan_js)
check("scanner distinguishes unreadable directory", "PAI_DIR_UNREADABLE" in scan_js)
check("scanner requires directory read permission", '[ ! -r "$D" ]' in scan_js)
check("scanner requires directory search permission", '[ ! -x "$D" ]' in scan_js)
check("scanner preserves state on directory error", "current state preserved" in scan_js)
check("scanner does not clear responded marker on empty", not re.search(r"jsonPaths\.length===0[^}]*PaiTiRespondedCardId", scan_js))
check("scanner does not probe closed marker with readFile", "readFile(closed)" not in scan_js)
check("scanner checks closed marker as a regular non-symlink file", "PAI_CLOSED" in scan_js and "[ ! -L " in scan_js)
check("self-test uses shell directory checks", "PAI_DIR_BAD" in self_test_js and "listFiles(" not in self_test_js)
check("self-test requires directory search permission", "[ -x " in self_test_js)
check("no Card is a valid self-test state", "Current Card state" in self_test_js)
check("diagnostics reports unavailable queues", "PAI_UNAVAILABLE" in diagnostics_js)
check("diagnostics requires directory search permission", '[ ! -x "$D" ]' in diagnostics_js)
check("compatibility revision is visible", manifest["artifact_version"] in raw)
check("empty Card branch is observable", "No JSON Card; entries=" in scan_js)
check("expired Card branch is observable", "Card expired" in scan_js)
check("closed Card branch is observable", "closed marker" in scan_js)
check("validation failure includes reason", "could not validate Card —" in scan_js)
open_js = javascript(task_by_name(root, "PAI TI Open Card"))
check("Open Card rescans before stale-state decision", open_js.find("PAI TI Scan Cards") < open_js.find("No actionable Card"))
check("diagnostics records last scan epoch", "PaiTiLastScanEpoch" in diagnostics_js)

print("=== documentation consistency ===")
check("setup names exact candidate file", manifest["source_file"] in setup)
check("setup names no superseded operational XML", set(re.findall(r"PerseveranceTaskInitiation-Operational-[^`\s]+\.prj\.xml", setup)) == {manifest["source_file"]})
check("setup names exact compatibility version", manifest["artifact_version"] in setup)
check("setup requires phone round trip", "round-trip" in setup.lower())

print("=== response/UI surface ===")
notify = task_by_name(root, "PAI TI Notify Card")
labels = [item.findtext("label") for item in ([] if notify is None else notify.findall(".//ListElementItem"))]
check("notification buttons are Shrink Blocked Defer", labels == ["Shrink", "Blocked", "Defer"])
for action in ("start", "shrink", "blocked", "defer"):
    check(f"response action {action} exists", f"action:'{action}'" in raw)
notify_action = None if notify is None else next((a for a in notify.findall("Action") if a.findtext("code") == "523"), None)
notify_arg4 = None if notify_action is None else notify_action.find("Int[@sr='arg4']")
check("notification is permanent", notify_arg4 is not None and notify_arg4.attrib.get("val") == "1")
check("safe mode exists", "PAI TI Safe Mode" in task_names)

print(f"\n=== tasker_operational_smoke: {passed} passed, {failed} failed ===")
if failed:
    raise SystemExit(1)
print("ALL PASS")
