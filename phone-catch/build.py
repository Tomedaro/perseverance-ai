#!/usr/bin/env python3
"""Builds the Tasker project for the phone: catching a thought (change 0018), the pause before YouTube (ADR 0021) and
today's tasks (ADR 0027). And what a release holds: the pages and scripts, which the phone replaces by itself (ADR 0028).

Only action formats already proven on the user's phone are used: Variable Set (547),
JavaScriptlet (129) and Show Scene V2 (479). The catch screen is a native Scene V2, because
a web page cannot open the keyboard by itself; the other screens are pages. The profiles, the wait and the screen over
another application are written as in projects that others exported from Tasker 6.
"""
from __future__ import annotations

import base64
import gzip
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
PROJECT = HERE / "Perseverance.prj.xml"
# What only an import can change: tasks, profiles, the catch screen, update.js. Raise the number when the mark no longer fits
# (the tests say so): the phone then asks him to import, instead of running new scripts in an old project.
SHELL, SHELL_MARK = 1, "55ee3133407d"
FRESH = ("count.js", "pause.js", "pause-choice.js", "pause-left.js", "pause-watch.js")  # not save.js: a thought is never at risk
PAGES = ("thoughts.html", "pause.html", "today.html")
HOUSE = HERE.parent / "obsidian"
# Tasker's functions. In a text that a script evaluates they need a prefix, says Tasker's guide.
TASKER = re.compile(r"(?<![\w.'$])(shell|writeFile|global|setGlobal|performTask|mediaControl|loadApp|goHome|systemLock|flash|flashLong)\(")
SCENE = "PAI Catch Screen"
THOUGHTS = "PAI Catch Thoughts Screen"
SUNSET = "PAI Pause Sunset"
CARD = "PAI Today Screen"
# Only a page with a secure address of its own gets the motion of the phone. This one leads nowhere, and is never asked.
OWN_ADDRESS = "https://perseverance.invalid/"
# The application the pause stands before: the one he watches videos with. From PipePipe's own manifest.
VIDEOS = {"label": "PipePipe", "package": "InfinityLoop1309.NewPipeEnhanced", "class": "org.schabi.newpipe.MainActivity"}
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


def page(name: str) -> str:
    """Tasker reads "://" as an address and replaces %names, so the page must contain neither."""
    def data(name: str, kind: str) -> str:
        return f"data:{kind};base64," + base64.b64encode((HERE / "assets" / name).read_bytes()).decode()
    html = (HERE / name).read_text(encoding="utf-8")
    for mark, value in (("@@FONT@@", data("vt323-latin.woff2", "font/woff2")), ("@@LAND@@", data("land.png", "image/png")),
                        ("@@SCRIPT@@", script.read_text(encoding="utf-8").strip() if (script := (HERE / name).with_suffix(".js")).is_file() else "")):
        html = html.replace(mark, value)
    return html


def loader(name: str) -> str:
    """The page as the project holds it: it shows the newest published one, else itself."""
    own = json.dumps(page(name), ensure_ascii=False).replace("</", "<\\/")
    return (HERE / "loader.html").read_text(encoding="utf-8").replace("@@NAME@@", name).replace("@@OWN@@", own)


def release(folders: dict) -> list[str]:
    """One line for each file: its name, a tab, its text as JSON in plain ASCII. `folders`: Obsidian's settings on the laptop."""
    texts = {name: TASKER.sub(r"tk.\1(", (HERE / name).read_text(encoding="utf-8")) for name in (*FRESH, "after.js")}
    texts |= {name: page(name) for name in PAGES}
    texts |= {f"house/{name}": (HOUSE / "house" / name).read_text(encoding="utf-8") for name in ("manifest.json", "main.js", "styles.css")}
    texts |= {"house/signs.css": (HOUSE / "signs.css").read_text(encoding="utf-8"), "folders.json": json.dumps(folders, sort_keys=True)}
    return [f"{name}\t{json.dumps(text)}" for name, text in texts.items()]


def page_scene(name: str, file: str, address: str = "", **extra) -> dict:
    return {"name": name, "statusBarColor": BG, "navigationBarColor": BG,
            "isLightStatusBars": "true", "isLightNavigationBars": "true", **extra,
            "root": {"type": "Box", "id": "root", "modifiers": [{"type": "FillSize"}, {"type": "Background", "color": BG}],
                     "children": [{"type": "WebView", "id": "page", "content": loader(file), "backgroundColor": BG, "darkMode": "ForceLight",
                                   "supportZoom": "false", "useWideViewPort": "true", **({"baseUrl": address} if address else {}),
                                   "modifiers": [{"type": "FillSize"}]}]}}


def thoughts_scene() -> dict:
    back = {"type": "screen_back_pressed", "cancelEvent": "%catch_reading"}
    return page_scene(THOUGHTS, "thoughts.html",
                      eventHandlers={"handlers": [{"events": [back], "actions": [set_variable("catch_reading", "false")]}]})


def today_scene() -> dict:
    back = {"type": "screen_back_pressed", "cancelEvent": "%today_turned"}  # the back of the card is closed first
    return page_scene(CARD, "today.html", OWN_ADDRESS,
                      eventHandlers={"handlers": [{"events": [back], "actions": [set_variable("today_turned", "false")]}]})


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


def assign(task: ET.Element, name: str, value: str) -> None:
    action(task, 547, {0: name, 1: value}, {2: 0, 3: 0, 4: 0, 5: 3, 6: 1})


def wait(task: ET.Element, seconds: int) -> None:
    action(task, 30, {}, {0: 0, 1: seconds, 2: 0, 3: 0, 4: 0})


def javascript(task: ET.Element, name: str) -> None:
    text = (HERE / name).read_text(encoding="utf-8")
    if name in FRESH:
        text = (HERE / "newest.js").read_text(encoding="utf-8").replace("@@NAME@@", name).replace("@@OWN@@", text.rstrip())
    text = text.replace("@@KEY@@", (HERE / "key.pub").read_text().strip()).replace("@@SHELL@@", str(SHELL))
    action(task, 129, {0: text, 1: ""}, {2: 1, 3: 45})


def nothing_else() -> ET.Element:
    """The first argument of newer actions and events: the variables they set, here none."""
    bundle = ET.Element("Bundle", {"sr": "arg0"})
    vals = ET.SubElement(bundle, "Vals", {"sr": "val"})
    leaf(vals, "net.dinglisch.android.tasker.RELEVANT_VARIABLES", '<StringArray sr=""/>')
    leaf(vals, "net.dinglisch.android.tasker.RELEVANT_VARIABLES-type", "[Ljava.lang.String;")
    return bundle


def show(task: ET.Element, name: str, screen_id: str, *, over: bool = False) -> None:
    """`over`: above the application in front, which stays there. It leaves by itself after eight seconds, so that a page
    that does not work cannot block the phone."""
    # A new screen ID each time: an old one would come back with its old text.
    strings = {1: name, 2: screen_id + "-%TIMEMS", 3: "Fullscreen", 4: "", 5: "", 6: "", 7: "", 9: "", 10: "", 11: "", 15: ""}
    ints = {8: 1, 12: 0, 13: 1, 14: 1, 16: 1}
    if over:
        strings |= {3: "Overlay", 4: "0", 5: "0", 6: "100%", 7: "100%", 11: "8000"}
        ints = {8: 1, 12: 1, 13: 0, 14: 0, 16: 0}
    node = action(task, 479, strings, ints)
    node.insert(1, nothing_else())


def build(project_name: str, scenes: list[dict], tasks: dict[int, tuple[str, Callable[[ET.Element], None]]],
          profiles: tuple[dict[str, str], ...] = ()) -> bytes:
    """`profiles`: their leaves, and either `label`, `package` and `class` of an application, or the `port` of requests
    from this phone."""
    data = ET.Element("TaskerData", {"sr": "", "dvi": "1", "tv": "6.7.6-beta"})
    for profile in profiles:
        node = ET.SubElement(data, "Profile", {"sr": f"prof{profile['id']}", "ve": "2"})
        for tag, value in (("cdate", CREATED), ("edate", CREATED), ("flags", "8"), *((k, profile[k]) for k in ("id", "mid0", "mid1", "nme") if k in profile)):
            leaf(node, tag, value)
        if "port" in profile:
            event = ET.SubElement(node, "Event", {"sr": "con0", "ve": "2"})
            leaf(event, "code", "2089")
            leaf(event, "pri", "0")
            # Port, method, path, the answer that is given at once, seconds to answer. Any path: the port has no other use.
            for n, value in enumerate((int(profile["port"]), "", "", "ok", 10, 0, ""), 1):
                if isinstance(value, int):
                    ET.SubElement(event, "Int", {"sr": f"arg{n}", "val": str(value)})
                else:
                    leaf(event, "Str", value, sr=f"arg{n}", ve="3")
            event.insert(2, nothing_else())
            continue
        app = ET.SubElement(node, "App", {"sr": "con0", "ve": "2"})
        for tag, value in (("cls0", profile["class"]), ("flags", "2"), ("label0", profile["label"]), ("pkg0", profile["package"])):
            leaf(app, tag, value)
    project = ET.SubElement(data, "Project", {"sr": "proj0", "ve": "2"})
    for tag, value in (("cdate", CREATED), ("name", project_name), *((("pids", ",".join(p["id"] for p in profiles)),) if profiles else ()),
                       ("scenes", ",".join(s["name"] for s in scenes)), ("tids", ",".join(map(str, tasks)))):
        leaf(project, tag, value)
    for screen in scenes:
        node = ET.SubElement(data, "Scene", {"sr": f"scene{screen['name']}"})
        packed = gzip.compress(json.dumps(screen, ensure_ascii=False, separators=(",", ":")).encode(), mtime=0)
        for tag, value in (("cdate", CREATED), ("edate", CREATED), ("heightLand", "-1"), ("heightPort", "-1"),
                           ("lj", base64.b64encode(packed).decode()), ("nme", screen["name"]), ("widthLand", "-1"), ("widthPort", "-1")):
            leaf(node, tag, value)
    for number, (name, fill) in tasks.items():
        task = ET.SubElement(data, "Task", {"sr": f"task{number}"})
        for tag, value in (("cdate", CREATED), ("edate", CREATED), ("id", str(number)), ("nme", name), ("pri", "100")):
            leaf(task, tag, value)
        fill(task)
    ET.indent(data, space=" ")
    return ET.tostring(data, encoding="utf-8", xml_declaration=True) + b"\n"


def project() -> bytes:
    def look_for_newer(task: ET.Element) -> None:
        javascript(task, "update.js")  # last, so that nothing he does waits for it

    def catch(task: ET.Element) -> None:
        assign(task, "%CatchState", "edit")
        show(task, SCENE, "pai-catch")
        javascript(task, "count.js")  # the screen is already open and updates itself
        look_for_newer(task)

    def thoughts(task: ET.Element) -> None:
        show(task, THOUGHTS, "pai-thoughts")
        look_for_newer(task)

    def sunset(task: ET.Element) -> None:
        show(task, SUNSET, "pai-pause", over=True)

    def look(task: ET.Element, place: str, still: bool = False) -> None:
        assign(task, "%pause_place", place)
        if still:
            assign(task, "%pause_still", "yes")
        javascript(task, "pause.js")

    def left(task: ET.Element) -> None:
        javascript(task, "pause-left.js")
        look_for_newer(task)

    def watch(task: ET.Element) -> None:
        task.append(ET.Element("rty"))  # it starts itself anew as its last step, so two may overlap
        task[-1].text = "2"
        assign(task, "%pause_visit", "%PauseVisit")
        wait(task, 30)
        javascript(task, "pause-watch.js")

    def rehearse(task: ET.Element) -> None:
        # No day in it, so that nothing is counted or remembered.
        assign(task, "%PausePlan", json.dumps({"place": "PipePipe", "things": [{"title": "Try it: Anki", "until": "later", "opens": "Anki", "app": "com.ichi2.anki"},
                                                              {"title": "Try it: something else", "until": "later", "opens": "", "app": ""}]}))
        sunset(task)

    def card(task: ET.Element, trying: str) -> None:
        assign(task, "%TodayTry", trying)
        show(task, CARD, "pai-today")
        look_for_newer(task)
    return build("Perseverance", [scene(), thoughts_scene(), page_scene(SUNSET, "pause.html"), today_scene()], {
        2501: ("PAI Catch", catch),
        2502: ("PAI Catch Save", lambda task: javascript(task, "save.js")),
        2503: ("PAI Catch Setup", lambda task: javascript(task, "setup.js")),
        2504: ("PAI Catch Thoughts", thoughts),
        2601: ("PAI Pause", lambda task: look(task, "PipePipe")),
        2602: ("PAI Pause Left", left),
        2603: ("PAI Pause Screen", sunset),
        2604: ("PAI Pause Choice", lambda task: javascript(task, "pause-choice.js")),
        2605: ("PAI Pause Try", rehearse),
        2606: ("PAI Pause Watch", watch),
        2607: ("PAI Pause Site", lambda task: look(task, "AsuraScans")),
        2609: ("PAI Pause Still", lambda task: look(task, "PipePipe", still=True)),
        2701: ("PAI Today", lambda task: card(task, "no")),
        2702: ("PAI Today Try", lambda task: card(task, "yes")),
        2703: ("PAI Today Open", lambda task: javascript(task, "today-open.js")),
        2704: ("PAI Today Keep", lambda task: javascript(task, "today-keep.js")),
    }, ({"id": "2600", "mid0": "2601", "mid1": "2602", "nme": "PAI Pause PipePipe", **VIDEOS},
        {"id": "2608", "mid0": "2607", "nme": "PAI Pause AsuraScans", "port": "38417"}))


def shell_mark() -> str:
    """Of all that a release cannot bring: the project with the texts taken out that it does bring."""
    whole = ET.fromstring(project())
    for screen in whole.iter("lj"):
        text = gzip.decompress(base64.b64decode(screen.text)).decode()
        screen.text = re.sub(r'("type":"WebView","id":"page","content":)"(?:[^"\\]|\\.)*"', r"\1", text)
    for script in whole.iter("Str"):
        script.text = re.sub(r"(?s)^// Runs the newest version of (\S+) .*", r"\1", script.text or "")
    return hashlib.sha256(ET.tostring(whole)).hexdigest()[:12]


if __name__ == "__main__":
    PROJECT.write_bytes(project())
    print(PROJECT)
