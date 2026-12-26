#!/usr/bin/env python3
"""Builds the Tasker project for catching a thought on the phone (change 0018).

Only action formats already proven on the user's phone are used: Variable Set (547),
JavaScriptlet (129) and Show Scene V2 (479). The catch screen is a native Scene V2, because
a web page cannot open the keyboard by itself; the thoughts and answers are a page.
"""
from __future__ import annotations

import base64
import gzip
import json
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "PerseveranceCatch.prj.xml"
SCENE = "PAI Catch Screen"
THOUGHTS = "PAI Catch Thoughts Screen"
CREATED = "1798300800000"

BG, FIELD, LINE, CONTROL = "#0c0a04", "#221a08", "#5a4410", "#9d7527"
HI, MUTED, READ = "#ffb000", "#b67432", "#f0b46a"
MONO = {"fontFamily": "Monospace"}

EDITING = '%CatchState != "caught" & %CatchState != "private"'
SAVED = '%CatchState == "caught" | %CatchState == "private"'


def text(id: str, value: str, size: int, color: str, *modifiers: dict, **extra) -> dict:
    return {"type": "Text", "id": id, "text": value, "textSize": str(size), "color": color,
            "textStyle": MONO, "modifiers": list(modifiers), **extra}


def image(id: str, name: str, height: int, *modifiers: dict, scale: str = "Fit", **extra) -> dict:
    """Pixel lettering as an image, so the screen needs no font file on the phone."""
    data = (HERE / "assets" / f"{name}.png").read_bytes()
    width = int.from_bytes(data[16:20], "big") / int.from_bytes(data[20:24], "big") * height
    size = {"type": "Size", "width": str(round(width)), "height": str(height)}
    return {"type": "Image", "id": id, "url": "data:image/png;base64," + base64.b64encode(data).decode(),
            "contentScale": scale, "modifiers": [*modifiers, size] if scale == "Fit" else list(modifiers), **extra}


def on(event: str, *actions: dict, **extra) -> dict:
    return {"eventHandlers": {"handlers": [{"events": [{"type": event}], **extra, "actions": list(actions)}]}}


def key(id: str, content: dict, *modifiers: dict, height: int = 52, filled: bool = False, handler: dict) -> dict:
    look = [{"type": "Background", "color": HI}] if filled else [{"type": "Border", "width": "1", "color": CONTROL, "shape": "Rectangle"}]
    return {"type": "Box", "id": id, "contentAlignment": "Center", "children": [content],
            "modifiers": [*modifiers, {"type": "Size", "height": str(height)}, *look], **handler}


def set_variable(name: str, value: str) -> dict:
    return {"type": "SetVariable", "variable": name, "value": value}


FILL = {"type": "FillWidth"}
CLICK = {"type": "HapticFeedback", "feedbackType": "Click"}
CLOSE = {"type": "DismissLayout"}


def space(id: str, height: int) -> dict:
    return {"type": "Spacer", "id": id, "modifiers": [{"type": "Size", "height": str(height)}]}


def scene() -> dict:
    # Everything needed while typing sits in the top half, clear of the keyboard.
    edit = {
        "type": "Column", "id": "edit", "showWhen": EDITING,
        "modifiers": [FILL, {"type": "Padding", "horizontal": "22", "top": "14"}],
        "children": [
            {"type": "Row", "id": "head", "verticalAlignment": "Center", "horizontalArrangement": "SpaceBetween", "modifiers": [FILL],
             "children": [
                 image("title", "title", 40),
                 # The draft stays open underneath.
                 {"type": "Box", "id": "to_thoughts", "contentAlignment": "CenterEnd",
                  "modifiers": [{"type": "Size", "width": "150", "height": "48"}],
                  "children": [text("no_new", "Thoughts ▸", 14, HI, showWhen="!(%CatchNew > 0)"),
                               text("one_new", "1 answer ▸", 14, HI, showWhen="%CatchNew == 1"),
                               text("some_new", "%CatchNew answers ▸", 14, HI, showWhen="%CatchNew > 1")],
                  **on("click", CLICK, {"type": "RunTask", "task": "PAI Catch Thoughts"})}]},
            space("gap_title", 10),
            {"type": "TextInput", "id": "thought", "placeholder": "What crossed your mind?", "text": "",
             "textSize": "19", "color": READ, "multiLine": "true", "autoFocus": "true", "style": "Outlined",
             "borderColor": LINE, "focusedBorderColor": HI, "placeholderColor": MUTED, "backgroundColor": FIELD,
             "cursorColor": HI, "shape": "2", "textStyle": MONO, "inputType": {"capitalization": "Sentences"},
             "modifiers": [FILL, {"type": "Size", "height": "210"}],
             "textState": {"outputVariableBindings": {"text": ["catch_text"]}}},
            {"type": "Row", "id": "private_row", "verticalAlignment": "Center",
             "horizontalArrangement": "SpacedBy", "spacing": "12",
             "modifiers": [FILL, {"type": "Size", "height": "54"}],
             "children": [
                 {"type": "Box", "id": "private_box", "contentAlignment": "Center",
                  "modifiers": [{"type": "Size", "all": "20"}, {"type": "Border", "width": "1", "color": CONTROL, "shape": "Rectangle"}],
                  "children": [{"type": "Box", "id": "private_mark", "showWhen": "%catch_private", "children": [],
                                "modifiers": [{"type": "Size", "all": "12"}, {"type": "Background", "color": HI}]}]},
                 text("private_label", "Keep private, don’t ask for an answer", 13, MUTED,
                      {"type": "ContentColor", "color": HI, "applyWhen": "%catch_private"})],
             **on("click", CLICK, {"type": "ToggleVariable", "variable": "catch_private"})},
            key("catch_it", image("catch_it_label", "catch-it", 32),
                FILL, {"type": "Alpha", "value": "0.5", "applyWhen": '%CatchState == "saving"'}, height=60, filled=True,
                handler=on("click", CLICK, set_variable("CatchState", "saving"), {"type": "RunTask", "task": "PAI Catch Save"},
                           condition='%CatchState != "saving" & %catch_text matchesr "\\S"')),
            space("gap_error", 10),
            text("failed", "Couldn’t save it. Your text is still here. Try again.", 14, READ, showWhen='%CatchState == "failed"'),
            text("setup", "Catch isn’t set up yet. Run the task “PAI Catch Setup” in Tasker. Copy your text first.", 14, READ,
                 showWhen='%CatchState == "setup"'),
        ]}
    inner = {"type": "Padding", "horizontal": "22"}
    saved = {
        "type": "Column", "id": "saved", "showWhen": SAVED, "modifiers": [{"type": "FillSize"}],
        "children": [
            image("land", "land", 0, FILL, {"type": "Size", "height": "170"}, scale="Crop"),
            {"type": "Column", "id": "receipt", "modifiers": [FILL, {"type": "Weight", "amount": "1"}, inner, {"type": "VerticalScroll"}],
             "children": [
                 image("caught", "caught", 44),
                 space("gap_caught", 10),
                 text("saved_shared", "Safe on this phone. The Council will answer when your laptop is on. You can put the phone away.",
                      16, READ, showWhen='%CatchState == "caught"'),
                 text("saved_private", "It stays with you. No model will see it.", 16, READ, showWhen='%CatchState == "private"'),
                 space("gap_text", 18),
                 text("saved_text", "%catch_text", 15, MUTED,
                      {"type": "Border", "width": "0", "start": "3", "color": LINE, "shape": "Rectangle"},
                      {"type": "Padding", "start": "14"}, maxLines="8", overflow="Ellipsis"),
             ]},
            {"type": "Row", "id": "saved_keys", "horizontalArrangement": "SpacedBy", "spacing": "8",
             "modifiers": [FILL, inner, {"type": "Padding", "vertical": "20"}],
             "children": [
                 key("another", text("another_label", "ANOTHER", 14, HI), {"type": "Weight", "amount": "1"},
                     handler=on("click", CLICK, {"type": "RunTask", "task": "PAI Catch"}, CLOSE)),
                 key("thoughts", text("thoughts_label", "ALL THOUGHTS", 14, HI), {"type": "Weight", "amount": "1"},
                     handler=on("click", CLICK, {"type": "RunTask", "task": "PAI Catch Thoughts"}, CLOSE))]},
        ]}
    return {"name": SCENE, "statusBarColor": BG, "navigationBarColor": BG,
            "isLightStatusBars": "true", "isLightNavigationBars": "true",
            "root": {"type": "Box", "id": "root", "contentAlignment": "TopStart",
                     "modifiers": [{"type": "FillSize"}, {"type": "Background", "color": BG}], "children": [edit, saved]}}


def page() -> str:
    """Tasker reads "://" as an address and replaces %names, so the page must contain neither."""
    def data(name: str, kind: str) -> str:
        return f"data:{kind};base64," + base64.b64encode((HERE / "assets" / name).read_bytes()).decode()
    html = (HERE / "thoughts.html").read_text(encoding="utf-8")
    for mark, value in (("@@FONT@@", data("vt323-latin.woff2", "font/woff2")), ("@@LAND@@", data("land.png", "image/png")),
                        ("@@SCRIPT@@", (HERE / "thoughts.js").read_text(encoding="utf-8").strip())):
        html = html.replace(mark, value)
    return html


def thoughts_scene() -> dict:
    back = {"type": "screen_back_pressed", "cancelEvent": "%catch_reading"}
    return {"name": THOUGHTS, "statusBarColor": BG, "navigationBarColor": BG,
            "isLightStatusBars": "true", "isLightNavigationBars": "true",
            "eventHandlers": {"handlers": [{"events": [back], "actions": [set_variable("catch_reading", "false")]}]},
            "root": {"type": "Box", "id": "root", "modifiers": [{"type": "FillSize"}, {"type": "Background", "color": BG}],
                     "children": [{"type": "WebView", "id": "page", "content": page(), "backgroundColor": BG, "darkMode": "ForceLight",
                                   "supportZoom": "false", "useWideViewPort": "true", "modifiers": [{"type": "FillSize"}]}]}}


def leaf(parent: ET.Element, tag: str, value: str = "", **attrs: str) -> None:
    ET.SubElement(parent, tag, attrs).text = value


def action(task: ET.Element, code: int, strings: dict[int, str], ints: dict[int, int]) -> ET.Element:
    index = len(task.findall("Action"))
    node = ET.SubElement(task, "Action", {"sr": f"act{index}", "ve": "7"})
    leaf(node, "code", str(code))
    for n in sorted({*strings, *ints}, key=lambda n: f"arg{n}"):
        if n in strings:
            leaf(node, "Str", strings[n], sr=f"arg{n}", ve="3")
        else:
            ET.SubElement(node, "Int", {"sr": f"arg{n}", "val": str(ints[n])})
    return node


def set_global(task: ET.Element, name: str, value: str) -> None:
    action(task, 547, {0: name, 1: value}, {2: 0, 3: 0, 4: 0, 5: 3, 6: 1})


def javascript(task: ET.Element, name: str) -> None:
    action(task, 129, {0: (HERE / name).read_text(encoding="utf-8"), 1: ""}, {2: 1, 3: 45})


def show(task: ET.Element, name: str, screen_id: str) -> None:
    # A new screen ID each time: an old one would come back with its old text.
    node = action(task, 479, {1: name, 2: screen_id + "-%TIMEMS", 3: "Fullscreen", 4: "", 5: "", 6: "", 7: "", 9: "", 10: "", 11: "", 15: ""},
                  {8: 1, 12: 0, 13: 1, 14: 1, 16: 1})
    bundle = ET.Element("Bundle", {"sr": "arg0"})
    vals = ET.SubElement(bundle, "Vals", {"sr": "val"})
    leaf(vals, "net.dinglisch.android.tasker.RELEVANT_VARIABLES", '<StringArray sr=""/>')
    leaf(vals, "net.dinglisch.android.tasker.RELEVANT_VARIABLES-type", "[Ljava.lang.String;")
    node.insert(1, bundle)


def build() -> bytes:
    data = ET.Element("TaskerData", {"sr": "", "dvi": "1", "tv": "6.7.6-beta"})
    tasks = [(2501, "PAI Catch"), (2502, "PAI Catch Save"), (2503, "PAI Catch Setup"), (2504, "PAI Catch Thoughts")]
    project = ET.SubElement(data, "Project", {"sr": "proj0", "ve": "2"})
    for tag, value in (("cdate", CREATED), ("name", "Perseverance Catch"), ("scenes", f"{SCENE},{THOUGHTS}"), ("tids", ",".join(str(i) for i, _ in tasks))):
        leaf(project, tag, value)
    for screen in (scene(), thoughts_scene()):
        node = ET.SubElement(data, "Scene", {"sr": f"scene{screen['name']}"})
        packed = gzip.compress(json.dumps(screen, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0)
        for tag, value in (("cdate", CREATED), ("edate", CREATED), ("heightLand", "-1"), ("heightPort", "-1"),
                           ("lj", base64.b64encode(packed).decode()), ("nme", screen["name"]), ("widthLand", "-1"), ("widthPort", "-1")):
            leaf(node, tag, value)
    for number, name in tasks:
        task = ET.SubElement(data, "Task", {"sr": f"task{number}"})
        for tag, value in (("cdate", CREATED), ("edate", CREATED), ("id", str(number)), ("nme", name), ("pri", "100")):
            leaf(task, tag, value)
        if name == "PAI Catch":
            set_global(task, "%CatchState", "edit")
            show(task, SCENE, "pai-catch")
            javascript(task, "count.js")  # the screen is already open and updates itself
        elif name == "PAI Catch Thoughts":
            show(task, THOUGHTS, "pai-thoughts")
        else:
            javascript(task, "save.js" if name == "PAI Catch Save" else "setup.js")
    ET.indent(data, space=" ")
    return ET.tostring(data, encoding="utf-8", xml_declaration=True) + b"\n"


if __name__ == "__main__":
    OUTPUT.write_bytes(build())
    print(OUTPUT)
