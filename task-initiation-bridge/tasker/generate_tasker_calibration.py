#!/usr/bin/env python3
"""Generate the safe Tasker 6.7.6-beta Scenes V2 calibration project."""

from __future__ import annotations

import argparse
import base64
import gzip
import json
from pathlib import Path
import xml.etree.ElementTree as ET

TASKER_VERSION = "6.7.6-beta"
PROJECT_NAME = "Perseverance Task Initiation Calibration"
SCENE_NAME = "PAI TI Calibration"
TASK_NAME = "PAI TI Scene Calibration"
SCREEN_ID = "pai-ti-calibration-v1"
TASK_ID = "2401"
CREATED_EPOCH_MS = "1785780000000"
XML_FILENAME = "PerseveranceTaskInitiation-SceneCalibration-6.7.6.prj.xml"
URI_FILENAME = "PerseveranceTaskInitiation-SceneCalibration-6.7.6.tasker-uri.txt"


def _text(parent: ET.Element, tag: str, value: str, **attrs: str) -> ET.Element:
    node = ET.SubElement(parent, tag, attrs)
    node.text = value
    return node


def _int(parent: ET.Element, sr: str, value: int) -> ET.Element:
    return ET.SubElement(parent, "Int", {"sr": sr, "val": str(value)})


def _string(parent: ET.Element, sr: str, value: str = "") -> ET.Element:
    return _text(parent, "Str", value, sr=sr, ve="3")


def _scene_payload(scene_source: Path) -> tuple[dict, str]:
    payload = json.loads(scene_source.read_text(encoding="utf-8"))
    if payload.get("name") != SCENE_NAME:
        raise ValueError(f"scene name must be {SCENE_NAME!r}")
    compact = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    encoded = base64.b64encode(gzip.compress(compact.encode("utf-8"), mtime=0)).decode("ascii")
    return payload, encoded


def build_xml(scene_source: Path) -> bytes:
    _, encoded_scene = _scene_payload(scene_source)

    root = ET.Element("TaskerData", {"sr": "", "dvi": "1", "tv": TASKER_VERSION})

    project = ET.SubElement(root, "Project", {"sr": "proj0", "ve": "2"})
    _text(project, "cdate", CREATED_EPOCH_MS)
    _text(project, "name", PROJECT_NAME)
    _text(project, "scenes", SCENE_NAME)
    _text(project, "tids", TASK_ID)

    scene = ET.SubElement(root, "Scene", {"sr": f"scene{SCENE_NAME}"})
    _text(scene, "cdate", CREATED_EPOCH_MS)
    _text(scene, "edate", CREATED_EPOCH_MS)
    _text(scene, "heightLand", "-1")
    _text(scene, "heightPort", "-1")
    _text(scene, "lj", encoded_scene)
    _text(scene, "nme", SCENE_NAME)
    _text(scene, "widthLand", "-1")
    _text(scene, "widthPort", "-1")

    task = ET.SubElement(root, "Task", {"sr": f"task{TASK_ID}"})
    _text(task, "cdate", CREATED_EPOCH_MS)
    _text(task, "edate", CREATED_EPOCH_MS)
    _text(task, "id", TASK_ID)
    _text(task, "nme", TASK_NAME)
    _text(task, "pri", "100")

    action = ET.SubElement(task, "Action", {"sr": "act0", "ve": "7"})
    _text(action, "code", "479")
    bundle = ET.SubElement(action, "Bundle", {"sr": "arg0"})
    vals = ET.SubElement(bundle, "Vals", {"sr": "val"})
    _text(
        vals,
        "net.dinglisch.android.tasker.RELEVANT_VARIABLES",
        '<StringArray sr=""/>',
    )
    _text(
        vals,
        "net.dinglisch.android.tasker.RELEVANT_VARIABLES-type",
        "[Ljava.lang.String;",
    )
    _string(action, "arg1", SCENE_NAME)
    _string(action, "arg10")
    _string(action, "arg11")
    _int(action, "arg12", 0)
    _int(action, "arg13", 1)
    _int(action, "arg14", 1)
    _string(action, "arg15")
    _string(action, "arg2", SCREEN_ID)
    _string(action, "arg3", "Dialog")
    _string(action, "arg4")
    _string(action, "arg5")
    _string(action, "arg6")
    _string(action, "arg7")
    # Continue immediately: this calibration task has no result consumer.
    _int(action, "arg8", 1)
    _string(action, "arg9")

    ET.indent(root, space=" ")
    xml_body = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    return xml_body + b"\n"


def write_outputs(scene_source: Path, output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    xml_bytes = build_xml(scene_source)
    xml_path = output_dir / XML_FILENAME
    uri_path = output_dir / URI_FILENAME
    xml_path.write_bytes(xml_bytes)
    uri = "taskerproject://" + base64.b64encode(gzip.compress(xml_bytes, mtime=0)).decode("ascii")
    uri_path.write_text(uri + "\n", encoding="utf-8")
    return xml_path, uri_path


def main() -> int:
    parser = argparse.ArgumentParser()
    here = Path(__file__).resolve().parent
    parser.add_argument("--scene", type=Path, default=here / "scene-calibration-v1.json")
    parser.add_argument("--output-dir", type=Path, default=here / "generated")
    args = parser.parse_args()
    xml_path, uri_path = write_outputs(args.scene, args.output_dir)
    print(xml_path)
    print(uri_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
