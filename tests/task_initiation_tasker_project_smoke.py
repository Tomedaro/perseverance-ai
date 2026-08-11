#!/usr/bin/env python3
"""Static checks for the safe Tasker 6.7.6-beta calibration artifact."""

from __future__ import annotations

import base64
import gzip
import importlib.util
import json
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
TASKER_DIR = ROOT / "task-initiation-bridge" / "tasker"
SCENE_SOURCE = TASKER_DIR / "scene-calibration-v1.json"
GENERATOR = TASKER_DIR / "generate_tasker_calibration.py"
GENERATED = TASKER_DIR / "generated"
XML_PATH = GENERATED / "PerseveranceTaskInitiation-SceneCalibration-6.7.6.prj.xml"
URI_PATH = GENERATED / "PerseveranceTaskInitiation-SceneCalibration-6.7.6.tasker-uri.txt"

passed = 0
failed = 0


def check(description: str, condition: object) -> None:
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL: {description}")


def walk_components(node: object) -> list[dict]:
    found: list[dict] = []
    if isinstance(node, dict):
        if isinstance(node.get("type"), str) and isinstance(node.get("id"), str):
            found.append(node)
        for value in node.values():
            found.extend(walk_components(value))
    elif isinstance(node, list):
        for value in node:
            found.extend(walk_components(value))
    return found


print("=== Tasker calibration project structure ===")
xml_bytes = XML_PATH.read_bytes()
root = ET.fromstring(xml_bytes)
check("root is TaskerData", root.tag == "TaskerData")
check("target version is explicit", root.attrib.get("tv") == "6.7.6-beta")
check("project contains no profiles", not root.findall("Profile"))
check("project contains one task", len(root.findall("Task")) == 1)
check("project contains one scene", len(root.findall("Scene")) == 1)
project = root.find("Project")
check("project exists", project is not None)
check("project task reference is exact", project is not None and project.findtext("tids") == "2401")
check(
    "project scene reference is exact",
    project is not None and project.findtext("scenes") == "PAI TI Calibration",
)
task = root.find("Task")
check("task name is exact", task is not None and task.findtext("nme") == "PAI TI Scene Calibration")
actions = [] if task is None else task.findall("Action")
check("task has one action", len(actions) == 1)
check("only Show Scene V2 is used", len(actions) == 1 and actions[0].findtext("code") == "479")
n = actions[0] if actions else None
check("scene opens in Dialog mode", n is not None and n.findtext("Str[@sr='arg3']") == "Dialog")
check(
    "screen ID is stable",
    n is not None and n.findtext("Str[@sr='arg2']") == "pai-ti-calibration-v1",
)
check("no plugin bundles", not root.findall(".//com.twofortyfouram.locale.intent.extra.BLURB"))
raw_text = xml_bytes.decode("utf-8")
check("no hard-coded Android path", "/storage/emulated" not in raw_text)
check("no JavaScript or WebView code", "JavaScript" not in raw_text and "WebView" not in raw_text)
check("no shell action", "<code>123</code>" not in raw_text)
check("no network action", "http://" not in raw_text and "https://" not in raw_text)

print("=== embedded Scene V2 payload ===")
scene_element = root.find("Scene")
encoded = "" if scene_element is None else (scene_element.findtext("lj") or "")
try:
    decoded = gzip.decompress(base64.b64decode(encoded)).decode("utf-8")
    embedded_scene = json.loads(decoded)
except Exception as exc:  # pragma: no cover - failure is reported below
    print(f"FAIL: could not decode embedded scene: {exc}")
    embedded_scene = {}
    failed += 1
source_scene = json.loads(SCENE_SOURCE.read_text(encoding="utf-8"))
check("embedded scene equals source semantically", embedded_scene == source_scene)
check("scene name is exact", embedded_scene.get("name") == "PAI TI Calibration")
components = walk_components(embedded_scene.get("root"))
ids = {component["id"] for component in components}
required_ids = {
    "ti_calibration_root",
    "ti_calibration_card",
    "ti_start",
    "ti_shrink",
    "ti_blocked",
    "ti_defer",
    "ti_calibration_close",
}
check("stable component IDs are present", required_ids <= ids)
check("scene contains no WebView", all(c.get("type") != "WebView" for c in components))
buttons = [c for c in components if c.get("type") == "Button"]
check("scene has exactly four response buttons", len(buttons) == 4)
check(
    "each response button dismisses",
    all(
        any(
            action.get("type") == "DismissLayout"
            for handler in button.get("eventHandlers", {}).get("handlers", [])
            for action in handler.get("actions", [])
        )
        for button in buttons
    ),
)

print("=== deterministic generation and URI round-trip ===")
spec = importlib.util.spec_from_file_location("tasker_generator", GENERATOR)
check("generator module can be loaded", spec is not None and spec.loader is not None)
if spec is not None and spec.loader is not None:
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with tempfile.TemporaryDirectory() as temp:
        generated_xml, generated_uri = module.write_outputs(SCENE_SOURCE, Path(temp))
        check("generator reproduces XML bytes", generated_xml.read_bytes() == xml_bytes)
        check("generator reproduces URI text", generated_uri.read_text() == URI_PATH.read_text())
uri = URI_PATH.read_text(encoding="utf-8").strip()
check("URI uses taskerproject scheme", uri.startswith("taskerproject://"))
try:
    decoded_xml = gzip.decompress(base64.b64decode(uri.removeprefix("taskerproject://")))
except Exception as exc:  # pragma: no cover
    print(f"FAIL: could not decode Tasker URI: {exc}")
    decoded_xml = b""
    failed += 1
check("Tasker URI decodes to exact XML", decoded_xml == xml_bytes)

print(f"\n=== tasker_project_smoke: {passed} passed, {failed} failed ===")
if failed:
    raise SystemExit(1)
print("ALL PASS")
