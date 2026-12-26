import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Hyprland
import QtQuick
import QtQuick.Layouts
import QtQuick.Effects

ShellRoot {
    id: root
    property bool reducedMotion: Quickshell.env("PERSEVERANCE_REDUCED_MOTION") === "1"
    readonly property string engine: Quickshell.env("PERSEVERANCE_HOME_CMD") || "perseverance-home"
    readonly property string planner: Quickshell.env("PERSEVERANCE_PLAN_CMD") || "perseverance-open"
    readonly property string listener: Quickshell.env("PERSEVERANCE_LISTEN_CMD") || ""
    readonly property string catcher: Quickshell.env("PERSEVERANCE_CATCH_CMD") || ""
    readonly property string mono: "JetBrainsMono Nerd Font"
    readonly property string crt: vt.status === FontLoader.Ready ? vt.name : mono
    // VT323 covers Latin only. Other scripts (Cyrillic, …) use the mono face, scaled to VT323's visual size,
    // so a Russian title doesn't jump out bigger than its neighbours.
    readonly property var latin: /^[\u0000-\u024F\u1E00-\u1EFF\u2000-\u206F\u20A0-\u20CF\u2100-\u21FF\u2460-\u27BF]*$/
    function face(s) { return latin.test(s || "") ? crt : mono }
    function px(s, n) { return latin.test(s || "") ? n : Math.round(n * 0.7) }
    // Goals note headings that match no project and hold no milestones are sections, not goals.
    readonly property bool goalsUnshaped: !!viewData && viewData.goals.note && viewData.goals.rows.length > 0
        && viewData.goals.rows.every(g => !g.matched && g.milestones.length === 0)
    readonly property bool anyUnmatched: !!viewData && viewData.goals.rows.some(g => !g.matched)
    // Amber Cathode; muted and control match the bar's contrast-checked values (~/NixOS modules/themes/amber-cathode.nix).
    readonly property var p: ({bg:"#0c0a04", surface:"#110e06", selected:"#221a08", border:"#2a2208", line:"#5a4410", control:"#9d7527", read:"#f0b46a", text:"#e07828", hi:"#ffb000", muted:"#b67432", faint:"#6a4e14", glow:"#ffc844"})
    property var viewData: null
    property bool shown: false
    property bool reading: false
    property bool crashed: false
    property var problems: null
    property bool refreshPending: false
    property string problemId: ""
    property string toast: ""
    property var undoRow: null
    property int fit: 0
    property int selection: 0
    property bool choosePicked: false
    property var inflight: ({})
    property var screenTarget: null
    // The workspace the launcher opened the panel on; leaving it hides the panel ("" = none).
    property string homeWorkspace: ""
    property var moments: []
    property string listening: ""    // the moment being played
    property string listenNext: ""   // pressed while another clip was still stopping
    property var listenLast: ({})    // last clip ID per moment, for rotation
    property var caught: null         // the Catch view (change 0018); null = not read yet
    property bool catchUnread: false  // another read was asked for while one was running
    property string caughtOpen: ""    // the thought shown in full
    property string deleting: ""      // DELETE was pressed once
    property bool earlierShown: false
    property bool keepPrivate: false
    // An answer that was just opened counts as read at once, but keeps its place while it is open.
    readonly property var caughtRows: !caught ? [] : caught.rows.concat(caught.earlier.filter(r => r.id === caughtOpen))
        .sort((a, b) => b.at - a.at).concat(earlierShown ? caught.earlier.filter(r => r.id !== caughtOpen) : [])
    // Answers come first; the loose ends give way so the panel stays short.
    readonly property int looseShown: catcher !== "" ? 3 : 1000
    readonly property bool onHyprland: !!Quickshell.env("HYPRLAND_INSTANCE_SIGNATURE")
    FontLoader { id: vt; source: Quickshell.env("PERSEVERANCE_VT323") ? "file://" + Quickshell.env("PERSEVERANCE_VT323") : "" }
    Timer { id: toastTimer; interval: 6000; onTriggered: { root.toast = ""; root.undoRow = null } }
    function say(s, row) { toast = s; undoRow = row || null; toastTimer.restart() }
    function screenForFocus(name) {
        let monitor = name || (onHyprland && Hyprland.focusedMonitor ? Hyprland.focusedMonitor.name : "");
        let screens = Quickshell.screens;
        if (monitor) for (let i = 0; i < screens.length; ++i) if (screens[i].name === monitor) return screens[i];
        return screens.length ? screens[0] : null;
    }
    function showPanel(monitor, workspace) {
        screenTarget = screenForFocus(monitor); homeWorkspace = workspace || ""; shown = true; selection = 0; choosePicked = false; problems = null;
        if (listener !== "" && !momentsProcess.running) momentsProcess.running = true;
        caughtOpen = ""; deleting = ""; earlierShown = false; readCaught();
        refresh(); Qt.callLater(() => keys.forceActiveFocus());
    }
    function hidePanel() { shown = false; stopListening() }
    function refresh() {
        if (reading) { refreshPending = true; return; }
        reading = true; crashed = false;
        viewProcess.command = [engine, "view"]; viewProcess.running = true;
    }
    function entries() {
        if (!viewData) return [];
        let a = [];
        for (let r of viewData.now) a.push({kind:"now", row:r});
        if (catcher !== "") for (let r of caughtRows) a.push({kind:"caught", row:r});
        for (let r of viewData.today.rows) if (r.status !== "done") a.push({kind:"today", row:r});
        for (let r of viewData.loose.rows.slice(0, looseShown)) a.push({kind:"loose", row:r});
        return a;
    }
    function selected() { let a = entries(); return selection >= 0 && selection < a.length ? a[selection] : null }
    function select(kind, index) {
        let a = entries(), count = 0;
        for (let i = 0; i < a.length; i++) if (a[i].kind === kind) { if (count++ === index) { selection = i; choosePicked = true; return } }
    }
    function isSelected(kind, id) { let s = selected(); return s && s.kind === kind && s.row.id === id }
    function activate(openOnly) {
        let s = selected(); if (!s) return;
        if (s.kind === "caught") { openCaught(s.row); return }
        if (!openOnly && viewData.state === "choose" && s.kind === "now" && !choosePicked) return;
        let row = s.row;
        action(openOnly ? "open" : (s.kind !== "loose" && row.action === "start" ? "start" : "open"), row);
    }
    function action(verb, row, indexes) {
        let id = row ? row.id : "@goals";
        if (inflight[id]) return;
        if (verb === "start" || verb === "retry") stopListening();
        let next = Object.assign({}, inflight); next[id] = true; inflight = next;
        // Start moves to a fresh workspace; a failure list must survive that switch.
        if (verb === "start" || verb === "retry") homeWorkspace = "";
        let args = [engine, verb];
        if (row) args.push(row.id);
        if (indexes) for (let n of indexes) args.push(String(n));
        actionComponent.createObject(root, {command:args, verb:verb, row:row, rowId:id, running:true});
    }
    function finishedAction(proc, result) {
        let next = Object.assign({}, inflight); delete next[proc.rowId]; inflight = next;
        if (!result || !result.ok) { say(result && result.error ? result.error : "Perseverance couldn't complete that action."); return }
        if (proc.verb === "start" || proc.verb === "retry") {
            if ((result.failed && result.failed.length) || result.workspace_failed) { problems = result; problemId = proc.rowId }
            else hidePanel();
        } else if (proc.verb === "let-go") { say("Let go: " + proc.row.title + ". It stays in your vault.", proc.row); refresh() }
        else if (proc.verb === "undo-let-go") { say("Undone"); refresh() }
        else hidePanel();
    }
    function plan() { Quickshell.execDetached([planner]); hidePanel() }
    // Listen (change 0015): plays only on a press. One clip at a time; a press on another key waits for the stop.
    function listen(moment) {
        if (!listenProcess.running) { startListening(moment); return }
        listenNext = listening === moment ? "" : moment;
        listening = ""; listenProcess.running = false;
    }
    function startListening(moment) {
        if (!shown || listenProcess.running) return;
        listening = moment;
        listenProcess.command = [listener, "play", moment, "--after", String(listenLast[moment] || 0)];
        listenProcess.running = true;
    }
    function stopListening() { listenNext = ""; listening = ""; listenProcess.running = false }
    // Catch: the engine owns the files; the panel shows them and passes on what was pressed.
    function readCaught() {
        if (catcher === "") return;
        if (caughtProcess.running) { catchUnread = true; return }
        caughtProcess.running = true;
    }
    function openCaught(row) {
        deleting = "";
        caughtOpen = caughtOpen === row.id ? "" : row.id;
        if (row.state === "ready") catchAction(["read", row.id]);
        // Closing a read thought folds it into "earlier"; keep the selection on something that exists.
        Qt.callLater(() => { let i = entries().findIndex(e => e.kind === "caught" && e.row.id === row.id); selection = Math.max(0, i) });
    }
    function deleteCaught(row) {
        if (deleting !== row.id) { deleting = row.id; return }
        deleting = ""; caughtOpen = ""; catchAction(["delete", row.id]);
    }
    function catchAction(args, text) { catchComponent.createObject(root, {command:[catcher].concat(args), text:text || "", adding:args[0] === "add", running:true}) }
    function addCaught(text) { if (text.trim() !== "") catchAction(keepPrivate ? ["add", "--private"] : ["add"], text) }
    Timer { interval: 3000; repeat: true; running: root.shown && !!root.caught && root.caught.rows.some(r => r.state === "waiting"); onTriggered: root.readCaught() }
    Process {
        id: caughtProcess
        property string line: ""
        property string shownLine: ""  // an unchanged view is not assigned again, so rows are not rebuilt under the pointer
        command: [root.catcher, "view"]
        stdout: SplitParser { onRead: data => { caughtProcess.line = data } }
        onStarted: line = ""
        onExited: (code, status) => {
            let found = null; try { found = JSON.parse(line) } catch (e) {}
            if (code !== 0 || !found || found.version !== 1) root.say(found && found.error ? found.error : "Couldn't read your caught thoughts.");
            else if (line !== shownLine) { shownLine = line; root.caught = found }
            if (root.catchUnread) { root.catchUnread = false; Qt.callLater(() => root.readCaught()) }
        }
    }
    Component {
        id: catchComponent
        Process {
            id: catchProcess
            property string text
            property bool adding
            property var result: null
            stdinEnabled: true
            stdout: SplitParser { onRead: data => { try { catchProcess.result = JSON.parse(data) } catch (e) {} } }
            onStarted: { if (adding) write(text); stdinEnabled = false }
            onExited: (code, status) => {
                if (!result || !result.ok) root.say(result && result.error ? result.error : "Couldn't save that. Try again.");
                // The text stays in the field until it is safely stored.
                else if (adding) { if (field.text === text) field.text = ""; root.keepPrivate = false }
                root.readCaught();
                destroy();
            }
        }
    }
    IpcHandler {
        target: "perseverance"
        function toggle(): void { if (root.shown) root.hidePanel(); else root.showPanel() }
        // The launcher has already switched to `workspace`, which lives on `monitor`.
        function toggleOn(monitor: string, workspace: string): void { if (root.shown) root.hidePanel(); else root.showPanel(monitor, workspace) }
        function show(): void { root.showPanel() }
        function hide(): void { root.hidePanel() }
    }
    Connections {
        target: root.onHyprland ? Hyprland : null
        function onFocusedWorkspaceChanged() {
            let ws = Hyprland.focusedWorkspace;
            if (root.shown && root.homeWorkspace !== "" && ws && String(ws.id) !== root.homeWorkspace) root.hidePanel();
        }
    }
    Process {
        id: viewProcess
        property string line: ""
        stdout: SplitParser { onRead: data => { viewProcess.line += data } }
        onStarted: line = ""
        onExited: (code, status) => {
            root.reading = false;
            try {
                if (code !== 0 || status !== 0) throw new Error("engine failed");
                let v = JSON.parse(line);
                if (v.version !== 1 || !Array.isArray(v.now) || !v.today || !v.loose || !v.goals) throw new Error("invalid view");
                root.viewData = v; root.crashed = false;
                root.selection = Math.min(root.selection, Math.max(0, root.entries().length - 1));
            } catch (e) { root.crashed = true }
            if (root.refreshPending) { root.refreshPending = false; Qt.callLater(() => root.refresh()) }
        }
    }
    Process {
        id: momentsProcess
        property var found: []
        command: [root.listener, "moments"]
        stdout: SplitParser { onRead: data => { try { momentsProcess.found = JSON.parse(data) } catch (e) {} } }
        onStarted: found = []
        onExited: (code, status) => { root.moments = code === 0 && Array.isArray(found) ? found : [] }
    }
    Process {
        id: listenProcess
        stdout: SplitParser { onRead: data => {
            if (root.listening === "") return;
            try { root.listenLast = Object.assign({}, root.listenLast, {[root.listening]: JSON.parse(data).id}) } catch (e) {}
        } }
        onExited: (code, status) => {
            // "" = stopped on purpose.
            if (root.listening !== "" && (code !== 0 || status !== 0)) root.say("Couldn't play that clip.");
            let next = root.listenNext; root.listenNext = ""; root.listening = "";
            if (next !== "") Qt.callLater(() => root.startListening(next));
        }
    }
    Component {
        id: actionComponent
        Process {
            id: actionProcess
            property string verb
            property var row
            property string rowId
            property bool received: false
            stdout: SplitParser { onRead: data => {
                if (actionProcess.received) return;
                actionProcess.received = true;
                let result = null; try { result = JSON.parse(data) } catch (e) {}
                root.finishedAction(actionProcess, result);
            } }
            onExited: (code, status) => {
                if (!received) root.finishedAction(actionProcess, null);
                destroy();
            }
        }
    }
    component Glow: Text {
        id: t
        property real glow: 0.4
        property bool glowing: true
        color: root.p.text; textFormat: Text.PlainText; renderType: Text.NativeRendering
        layer.enabled: glowing
        layer.effect: MultiEffect { shadowEnabled: true; shadowColor: root.p.glow; shadowOpacity: 0.55; shadowBlur: t.glow; blurMax: 20; autoPaddingEnabled: true }
        Behavior on color { enabled: !root.reducedMotion; ColorAnimation { duration: 260 } }
    }
    component Small: Text { color: root.p.muted; font.family: root.mono; font.pixelSize: 11; textFormat: Text.PlainText }
    component Key: Rectangle {
        id: key
        property string label: ""
        property bool filled: false
        property bool big: false
        signal pressed()
        // Extra padding: at fractional scales the hinted pixel font draws wider than its measured width.
        implicitWidth: labelText.implicitWidth + (big ? 42 : 26); implicitHeight: big ? 48 : 26
        radius: 2; color: filled ? (mouse.containsMouse ? root.p.glow : root.p.hi) : (mouse.containsMouse ? root.p.selected : "transparent")
        border.color: filled || mouse.containsMouse ? root.p.hi : root.p.control
        Glow { id: labelText; anchors.centerIn: parent; text: key.label; font.family: key.big ? root.crt : root.mono; font.pixelSize: key.big ? 28 : 11; color: key.filled ? root.p.bg : root.p.hi; glowing: !key.filled }
        MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { key.pressed(); keys.forceActiveFocus() } }
    }
    component Kicker: RowLayout {
        property string label: ""
        property string side: ""
        Layout.fillWidth: true; spacing: 10
        Glow { text: parent.label; font.family: root.face(text); font.pixelSize: root.px(text, 22); font.letterSpacing: 2; color: root.p.hi }
        Rectangle { Layout.fillWidth: true; height: 1; color: root.p.border }
        Small { text: parent.side; visible: text !== "" }
    }
    PanelWindow {
        id: window
        visible: root.shown
        screen: root.screenTarget
        anchors { top: true; bottom: true; left: true; right: true }
        color: "transparent"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.exclusionMode: ExclusionMode.Normal // stay clear of the bar's reserved strip
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand
        Item {
            id: keys
            anchors.fill: parent; focus: true
            Keys.onPressed: event => {
                if (event.key === Qt.Key_Escape) root.hidePanel();
                else if (event.key === Qt.Key_Down || event.key === Qt.Key_Up) { let n = root.entries().length; if (n) { root.selection = Math.max(0, Math.min(n - 1, root.selection + (event.key === Qt.Key_Down ? 1 : -1))); root.choosePicked = true } }
                else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) root.activate(false);
                else if (event.text === "o") root.activate(true);
                else if (event.text === "l") { let s = root.selected(); if (s && s.kind === "loose") root.action("let-go", s.row) }
                else if (event.text === "u") { if (root.undoRow) root.action("undo-let-go", root.undoRow) }
                else if (event.text === "p") root.plan();
                else if (event.text === "g") root.action("open-goals", null);
                else if (event.text === "c" && root.catcher !== "") field.forceActiveFocus();
                else if ("1230".includes(event.text) && event.text !== "") root.fit = ({"1":5,"2":15,"3":45,"0":0})[event.text];
                else return;
                event.accepted = true;
            }
            MouseArea { anchors.fill: parent; onClicked: root.hidePanel() }
            Item {
                id: panel
                anchors.centerIn: parent
                width: Math.min(960, parent.width - 30)
                height: Math.min(body.implicitHeight + 76, parent.height - 30)
                Rectangle {
                    id: frame; anchors.fill: parent; anchors.margins: 10; radius: 4; color: root.p.bg; border.color: root.p.line
                    Repeater { model: Math.max(0, Math.floor(frame.height / 3)); Rectangle { required property int index; x: 1; y: index * 3; width: frame.width - 2; height: 1; color: "#000000"; opacity: 0.16 } }
                }
                MouseArea { anchors.fill: parent; onClicked: keys.forceActiveFocus() }
                Flickable {
                    anchors { left: parent.left; right: parent.right; top: parent.top; bottom: parent.bottom; leftMargin: 44; rightMargin: 44; topMargin: 42; bottomMargin: 34 }
                    contentHeight: body.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
                    ColumnLayout {
                        id: body; width: parent.width; spacing: 15
                        Kicker { label: root.reading ? "READING…" : "NOW"; side: root.viewData && root.viewData.state === "incomplete" ? "MAY BE INCOMPLETE" : "" }
                        Rectangle {
                            Layout.fillWidth: true; implicitHeight: nowContents.implicitHeight + 28; color: root.p.selected; border.color: root.p.line; radius: 2
                            Rectangle { width: 3; height: parent.height; color: root.p.hi }
                            ColumnLayout {
                                id: nowContents; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14; leftMargin: 23 } spacing: 8
                                RowLayout {
                                    visible: root.crashed || (root.viewData && root.viewData.state === "incomplete")
                                    Layout.fillWidth: true
                                    Glow { Layout.fillWidth: true; text: root.crashed ? "Perseverance couldn't start its engine." : (root.viewData && root.viewData.message ? root.viewData.message : ""); font.family: root.face(text); font.pixelSize: root.px(text, 28); color: root.p.hi; wrapMode: Text.Wrap }
                                    Key { label: "RETRY"; onPressed: root.refresh() }
                                }
                                ColumnLayout {
                                    visible: root.problems !== null; Layout.fillWidth: true
                                    Glow { text: "STARTED, WITH PROBLEMS"; font.family: root.face(text); font.pixelSize: root.px(text, 28); color: root.p.hi }
                                    Repeater { model: root.problems ? root.problems.failed : []; Small { required property var modelData; text: "Couldn't open " + modelData.label } }
                                    Small { visible: root.problems && root.problems.workspace_failed; text: "Couldn't switch to a fresh workspace; opened here instead." }
                                    RowLayout { Key { visible: root.problems && root.problems.failed.length > 0; label: "RETRY"; onPressed: root.action("retry", {id:root.problemId}, root.problems.failed.map(x => x.index)) } Key { label: "CLOSE"; onPressed: root.hidePanel() } }
                                }
                                Glow { visible: !root.crashed && !root.problems && root.viewData && root.viewData.state === "choose"; text: "Two things are scheduled now"; font.family: root.face(text); font.pixelSize: root.px(text, 25); color: root.p.hi }
                                Repeater {
                                    model: !root.crashed && !root.problems && root.viewData ? root.viewData.now : []
                                    RowLayout {
                                        id: nowRow; required property var modelData; required property int index; Layout.fillWidth: true; opacity: root.reading ? 0.5 : 1
                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            Glow { Layout.fillWidth: true; text: nowRow.modelData.title; elide: Text.ElideRight; font.family: root.face(text); font.pixelSize: root.px(text, 34); color: root.p.hi }
                                            Small { text: [nowRow.modelData.when, nowRow.modelData.project, nowRow.modelData.estimate !== null ? nowRow.modelData.estimate + " MIN" : null].filter(x => x).join(" · ") }
                                            Small { visible: !!nowRow.modelData.opens; text: "START OPENS  " + (nowRow.modelData.opens || "") }
                                        }
                                        Key { big: true; filled: root.isSelected("now", nowRow.modelData.id) && (root.viewData.state !== "choose" || root.choosePicked); label: nowRow.modelData.action === "start" ? "▶ START" : "OPEN"; onPressed: { root.select("now", nowRow.index); root.activate(false) } }
                                    }
                                }
                                RowLayout {
                                    visible: !root.crashed && !root.problems && root.viewData && root.viewData.state === "empty"
                                    Glow { Layout.fillWidth: true; text: "Nothing scheduled today"; font.family: root.face(text); font.pixelSize: root.px(text, 30); color: root.p.hi }
                                    Key { visible: root.viewData && root.viewData.loose.rows.some(r => root.fit === 0 || (r.estimate !== null && r.estimate <= root.fit)); label: "OPEN LOOSE END"; onPressed: { let row = root.viewData.loose.rows.find(r => root.fit === 0 || (r.estimate !== null && r.estimate <= root.fit)); root.action("open", row) } }
                                    Key { label: "PLAN"; onPressed: root.plan() }
                                }
                            }
                        }
                        ColumnLayout {
                            visible: root.catcher !== ""; Layout.fillWidth: true; spacing: 4
                            Kicker {
                                readonly property int ready: root.caught ? root.caught.rows.filter(r => r.state === "ready").length : 0
                                readonly property int waiting: root.caught ? root.caught.rows.filter(r => r.state === "waiting").length : 0
                                label: "CAUGHT"
                                side: [ready ? ready + (ready === 1 ? " answer ready" : " answers ready") : "", waiting ? waiting + " on the way" : ""].filter(x => x).join(" · ")
                            }
                            RowLayout {
                                Layout.fillWidth: true; Layout.topMargin: 4; Layout.bottomMargin: 2; spacing: 8
                                Rectangle {
                                    Layout.fillWidth: true; implicitHeight: 32; radius: 2; color: root.p.surface; border.color: field.activeFocus ? root.p.hi : root.p.line
                                    TextInput {
                                        id: field
                                        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 11; rightMargin: 11 }
                                        clip: true; color: root.p.read; selectionColor: root.p.line; selectedTextColor: root.p.hi; font.family: root.mono; font.pixelSize: 13; maximumLength: 8000
                                        Keys.onPressed: event => {
                                            // Handled here because TextInput passes Enter on, which would also open the selected row.
                                            if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) root.addCaught(text);
                                            // Esc or Down leaves the field and keeps the text; Esc again closes the panel.
                                            else if (event.key === Qt.Key_Escape || event.key === Qt.Key_Down) keys.forceActiveFocus();
                                            else return;
                                            event.accepted = true;
                                        }
                                        Small { visible: field.text === ""; anchors.verticalCenter: parent.verticalCenter; text: "What crossed your mind?"; font.pixelSize: 13 }
                                    }
                                    MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onPressed: event => { field.forceActiveFocus(); event.accepted = false } }
                                }
                                Item {
                                    implicitWidth: privateRow.implicitWidth; implicitHeight: 32
                                    Row {
                                        id: privateRow; anchors.verticalCenter: parent.verticalCenter; spacing: 7
                                        Rectangle { width: 13; height: 13; anchors.verticalCenter: parent.verticalCenter; color: "transparent"; border.color: root.p.control; Rectangle { visible: root.keepPrivate; anchors.fill: parent; anchors.margins: 3; color: root.p.hi } }
                                        Small { text: "private"; color: root.keepPrivate ? root.p.hi : root.p.muted }
                                    }
                                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.keepPrivate = !root.keepPrivate }
                                }
                                Key { implicitHeight: 32; label: "CATCH"; onPressed: root.addCaught(field.text) }
                            }
                            Small { visible: !!root.caught && !!root.caught.problem; text: root.caught && root.caught.problem ? root.caught.problem : ""; color: root.p.read; Layout.leftMargin: 10 }
                            Repeater {
                                model: root.caughtRows
                                Rectangle {
                                    id: thought; required property var modelData; required property int index
                                    readonly property bool open: root.caughtOpen === modelData.id
                                    readonly property bool fresh: modelData.state === "ready"
                                    Layout.fillWidth: true; implicitHeight: thoughtColumn.implicitHeight
                                    color: open || thoughtHover.hovered || root.isSelected("caught", modelData.id) ? root.p.selected : "transparent"
                                    HoverHandler { id: thoughtHover }
                                    Column {
                                        id: thoughtColumn; width: parent.width
                                        Item {
                                            width: parent.width; height: thought.open ? Math.max(34, title.implicitHeight + 10) : 34
                                            Rectangle { id: dot; x: 10; y: 13; width: 9; height: 9; color: thought.fresh ? root.p.hi : "transparent"; border.color: thought.fresh ? root.p.hi : root.p.control }
                                            Glow {
                                                id: title; anchors { left: dot.right; leftMargin: 12; right: status.left; rightMargin: 14; top: parent.top; topMargin: 5 }
                                                text: thought.open ? thought.modelData.text : thought.modelData.text.replace(/\s+/g, " ")
                                                wrapMode: thought.open ? Text.Wrap : Text.NoWrap; elide: thought.open ? Text.ElideNone : Text.ElideRight
                                                font.family: root.face(text); font.pixelSize: root.px(text, 22); color: thought.fresh ? root.p.hi : root.p.text; glowing: thought.fresh
                                            }
                                            Small {
                                                id: status; anchors { right: parent.right; rightMargin: 10; top: parent.top; topMargin: 10 }
                                                text: ({ready: thought.modelData.from + " · " + thought.modelData.when, waiting: "the Council is looking into it", failed: "no answer came", read: thought.modelData.when, private: thought.modelData.when + " · private, never sent"})[thought.modelData.state]
                                            }
                                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { keys.forceActiveFocus(); root.openCaught(thought.modelData) } }
                                        }
                                        Column {
                                            visible: thought.open; x: 31; width: parent.width - 45; spacing: 8; bottomPadding: 14
                                            Glow { visible: thought.modelData.lead !== ""; width: parent.width; wrapMode: Text.Wrap; text: thought.modelData.lead; font.family: root.face(text); font.pixelSize: root.px(text, 26); color: root.p.hi }
                                            Text {
                                                width: Math.min(parent.width, 640); wrapMode: Text.Wrap; textFormat: Text.PlainText; font.family: root.mono; font.pixelSize: 13; lineHeight: 1.35; color: root.p.read; visible: text !== ""
                                                text: ({waiting: "Not answered yet.", failed: "The Council couldn't answer this one. Your thought is safe.", private: "Private. No model has seen this."})[thought.modelData.state] || thought.modelData.why
                                            }
                                            Row {
                                                spacing: 8; topPadding: 4
                                                Key { visible: ["ready", "read"].includes(thought.modelData.state); label: "GOT IT"; onPressed: root.openCaught(thought.modelData) }
                                                Key { visible: thought.modelData.state === "failed"; label: "TRY AGAIN"; onPressed: root.catchAction(["retry", thought.modelData.id]) }
                                                Key { label: root.deleting === thought.modelData.id ? "DELETE ON BOTH?" : "DELETE"; onPressed: root.deleteCaught(thought.modelData) }
                                            }
                                        }
                                    }
                                }
                            }
                            Small {
                                readonly property int folded: !root.caught ? 0 : root.caught.earlier_total - (root.earlierShown ? 0 : root.caught.earlier.filter(r => r.id === root.caughtOpen).length)
                                visible: folded > 0; Layout.leftMargin: 10; Layout.topMargin: 2
                                text: root.earlierShown ? "hide earlier ▴" : folded + " earlier ▸"
                                MouseArea { anchors.fill: parent; anchors.margins: -5; cursorShape: Qt.PointingHandCursor; onClicked: { root.earlierShown = !root.earlierShown; keys.forceActiveFocus() } }
                            }
                        }
                        RowLayout {
                            visible: root.moments.length > 0; Layout.fillWidth: true; spacing: 8
                            Small { text: "LISTEN" }
                            Repeater { model: root.moments; Key { required property var modelData; label: modelData.label; filled: root.listening === modelData.id; onPressed: root.listen(modelData.id) } }
                        }
                        RowLayout { visible: root.toast !== ""; Layout.fillWidth: true; Glow { Layout.fillWidth: true; text: root.toast; font.family: root.face(text); font.pixelSize: root.px(text, 22); color: root.p.hi } Key { visible: root.undoRow !== null; label: "UNDO"; onPressed: root.action("undo-let-go", root.undoRow) } }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 36; opacity: root.reading || (root.viewData && root.viewData.state === "incomplete") ? 0.5 : 1
                            ColumnLayout {
                                visible: !root.viewData || root.viewData.today.rows.length > 0 // loose ends take the width on an empty day
                                Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignTop; spacing: 6
                                Kicker { label: "TODAY" }
                                Repeater {
                                    model: root.viewData ? root.viewData.today.rows : []
                                    Rectangle {
                                        id: todayRow; required property var modelData; required property int index; Layout.fillWidth: true; implicitHeight: 30
                                        color: root.isSelected("today", modelData.id) ? root.p.selected : "transparent"
                                        RowLayout { anchors.fill: parent; spacing: 8
                                            Small { Layout.preferredWidth: 66; text: todayRow.modelData.time + (todayRow.modelData.status === "done" ? " ✓" : todayRow.modelData.status === "current" ? " ▸" : ""); color: root.p.muted }
                                            Glow { Layout.fillWidth: true; text: todayRow.modelData.title; elide: Text.ElideRight; font.family: root.face(text); font.pixelSize: root.px(text, 24); font.strikeout: todayRow.modelData.status === "done"; color: todayRow.modelData.status === "done" ? root.p.faint : root.p.text; glowing: todayRow.modelData.status !== "done" }
                                        }
                                        MouseArea { anchors.fill: parent; enabled: todayRow.modelData.status !== "done"; onClicked: { let i = root.viewData.today.rows.slice(0, todayRow.index).filter(r => r.status !== "done").length; root.select("today", i); root.activate(false) } }
                                    }
                                }
                                Small { visible: root.viewData && root.viewData.today.more > 0; text: root.viewData ? root.viewData.today.more + " more in TaskNotes" : "" }
                            }
                            ColumnLayout {
                                Layout.fillWidth: true; Layout.preferredWidth: 1.25; Layout.alignment: Qt.AlignTop; spacing: 6
                                RowLayout { Layout.fillWidth: true; Glow { text: "LOOSE ENDS"; font.family: root.face(text); font.pixelSize: root.px(text, 22); font.letterSpacing: 2; color: root.p.hi } Item { Layout.fillWidth: true } Repeater { model: [5,15,45,0]; Key { required property int modelData; label: modelData ? modelData + "m" : "ANY"; filled: root.fit === modelData; onPressed: root.fit = modelData } } }
                                Small { text: "Unfinished and unscheduled. Say how much time you have." }
                                Repeater {
                                    model: root.viewData ? root.viewData.loose.rows.slice(0, root.looseShown) : []
                                    Item {
                                        id: loose; required property var modelData; required property int index; Layout.fillWidth: true; implicitHeight: 38
                                        readonly property bool fits: root.fit === 0 || (modelData.estimate !== null && modelData.estimate <= root.fit)
                                        opacity: fits ? 1 : 0.3
                                        Rectangle { anchors.fill: parent; color: hover.hovered || root.isSelected("loose", loose.modelData.id) ? root.p.selected : "transparent" }
                                        HoverHandler { id: hover }
                                        MouseArea { anchors.fill: parent; onClicked: { root.select("loose", loose.index); root.activate(true) } }
                                        Rectangle { id: chip; x: 4; anchors.verticalCenter: parent.verticalCenter; width: 40; height: 20; color: "transparent"; border.color: root.p.control; Small { anchors.centerIn: parent; text: loose.modelData.estimate === null ? "?" : loose.modelData.estimate + "m" } }
                                        Column { anchors.left: chip.right; anchors.leftMargin: 10; anchors.right: looseActions.left; anchors.verticalCenter: parent.verticalCenter
                                            Glow { width: parent.width; text: loose.modelData.title; elide: Text.ElideRight; font.family: root.face(text); font.pixelSize: root.px(text, 22) }
                                            Small { text: [loose.modelData.project, loose.modelData.carried_from ? "from " + loose.modelData.carried_from : null].filter(x => x).join(" · "); visible: text !== ""; color: root.p.muted }
                                        }
                                        Row { id: looseActions; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 5; visible: hover.hovered || root.isSelected("loose", loose.modelData.id)
                                            Key { label: "OPEN"; onPressed: { root.select("loose", loose.index); root.action("open", loose.modelData) } }
                                            Key { label: "LET GO"; onPressed: { root.select("loose", loose.index); root.action("let-go", loose.modelData) } }
                                        }
                                    }
                                }
                                Small {
                                    readonly property int more: root.viewData ? root.viewData.loose.more + Math.max(0, root.viewData.loose.rows.length - root.looseShown) : 0
                                    visible: more > 0; text: more + " more"
                                }
                            }
                        }
                        Kicker { label: "GOALS"; side: "glow = recent progress · track = your milestones" }
                        RowLayout { visible: root.viewData && !root.viewData.goals.note; Glow { text: "No goals yet"; font.family: root.face(text); font.pixelSize: root.px(text, 25) } Key { label: "PLAN"; onPressed: root.plan() } }
                        ColumnLayout {
                            visible: root.goalsUnshaped; Layout.fillWidth: true; spacing: 8
                            Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "These headings look like sections, not goals."; font.family: root.face(text); font.pixelSize: root.px(text, 25) }
                            Small { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Give each goal its own ## heading named like its project (## French), with - [ ] milestones under it. Projects in use: " + (root.viewData ? root.viewData.goals.projects.join(", ") : "") + "." }
                            Row { spacing: 8; Key { label: "OPEN GOALS"; onPressed: root.action("open-goals", null) } Key { label: "ASK THE PLANNER"; onPressed: root.plan() } }
                        }
                        Small { visible: !root.goalsUnshaped && root.anyUnmatched; Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Goals match tasks by project. Projects in use: " + (root.viewData ? root.viewData.goals.projects.join(", ") : "") + "." }
                        Repeater {
                            model: root.viewData && root.viewData.goals.note && !root.goalsUnshaped ? root.viewData.goals.rows : []
                            Item {
                                id: goal; required property var modelData; Layout.fillWidth: true
                                implicitHeight: Math.max(58, nameColumn.implicitHeight, trackColumn.implicitHeight, nextColumn.implicitHeight) + 12
                                opacity: root.reading || (root.viewData && root.viewData.state === "incomplete") ? 0.5 : 1
                                readonly property int nextIndex: modelData.milestones.findIndex(m => !m.done)
                                Column { id: nameColumn; width: 175; anchors.verticalCenter: parent.verticalCenter
                                    Glow { width: parent.width; elide: Text.ElideRight; text: goal.modelData.name; font.family: root.face(text); font.pixelSize: root.px(text, 28); color: ["lit","warm"].includes(goal.modelData.recency) ? root.p.hi : goal.modelData.recency === "cooling" ? root.p.text : goal.modelData.recency === "dim" ? root.p.muted : root.p.faint; glow: goal.modelData.recency === "lit" ? 1 : goal.modelData.recency === "warm" ? 0.7 : goal.modelData.recency === "cooling" ? 0.3 : 0.1; glowing: !["cold","none"].includes(goal.modelData.recency) }
                                    Small { text: goal.modelData.label; color: root.p.muted }
                                }
                                Column { id: trackColumn; x: 190; width: 315; anchors.verticalCenter: parent.verticalCenter; spacing: 3
                                    Item { width: parent.width; height: 38; visible: goal.modelData.milestones.length > 0
                                        Rectangle { x: 5; y: 8; width: parent.width - 10; height: 1; color: root.p.line }
                                        Repeater { model: goal.modelData.milestones
                                            Item { id: stone; required property var modelData; required property int index; x: index * (parent.width - 12) / Math.max(1, goal.modelData.milestones.length - 1); width: 12; height: 18
                                                Rectangle { width: 12; height: 12; y: 2; color: stone.modelData.done ? root.p.hi : root.p.bg; border.color: stone.index === goal.nextIndex ? root.p.hi : root.p.line; border.width: stone.index === goal.nextIndex ? 2 : 1; property real pulse: 1; opacity: stone.index === goal.nextIndex ? pulse : 1
                                                    SequentialAnimation on pulse { running: stone.index === goal.nextIndex && !root.reducedMotion; loops: Animation.Infinite; NumberAnimation { to: 0.4; duration: 450 } NumberAnimation { to: 1; duration: 450 } }
                                                }
                                                HoverHandler { id: stoneHover }
                                                Rectangle { visible: stoneHover.hovered; z: 5; y: -25; width: tip.implicitWidth + 12; height: 22; color: root.p.selected; border.color: root.p.line; Small { id: tip; anchors.centerIn: parent; text: stone.modelData.text; color: root.p.hi } }
                                            }
                                        }
                                        Small { y: 22; text: goal.nextIndex >= 0 ? goal.modelData.milestones[goal.nextIndex].text : ""; color: root.p.hi }
                                    }
                                    Key { visible: goal.modelData.milestones.length === 0; label: "+ ADD MILESTONES"; onPressed: root.action("open-goals", {id:goal.modelData.name}) }
                                    Small { visible: !goal.modelData.matched; width: parent.width; elide: Text.ElideRight; text: "no tasks in this project yet" }
                                }
                                Column { id: nextColumn; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; width: Math.max(100, parent.width - 535); spacing: 4
                                    Small { text: "NEXT STEP" }
                                    Glow { visible: goal.modelData.next !== null; width: parent.width; text: goal.modelData.next ? goal.modelData.next.title + (goal.modelData.next.when ? " · " + goal.modelData.next.when : "") : ""; elide: Text.ElideRight; font.family: root.face(text); font.pixelSize: root.px(text, 22) }
                                    Row { visible: goal.modelData.next === null; spacing: 8; Small { text: "no next step"; anchors.verticalCenter: parent.verticalCenter } Key { label: "PLAN"; onPressed: root.plan() } }
                                }
                            }
                        }
                    }
                }
                Rectangle { x: 34; y: -5; width: title.implicitWidth + 16; height: 30; color: root.p.bg; Glow { id: title; anchors.centerIn: parent; text: "PERSEVERANCE"; font.family: root.face(text); font.pixelSize: root.px(text, 28); font.letterSpacing: 3; color: root.p.hi; glow: 0.7 } }
                Rectangle { anchors.right: parent.right; anchors.rightMargin: 34; y: 0; width: dateText.implicitWidth + 16; height: 20; color: root.p.bg; Small { id: dateText; anchors.centerIn: parent; text: root.viewData ? root.viewData.date + " · " + root.viewData.clock : "" } }
                Rectangle { x: 34; y: parent.height - 20; width: hints.implicitWidth + 16; height: 20; color: root.p.bg; Small { id: hints; anchors.centerIn: parent; text: (root.catcher !== "" ? "c catch   " : "") + "↑↓ select   ⏎ start/open   o open   l let go   u undo   1–3 fit · 0 any   p plan   g goals   esc close" } }
            }
        }
    }
}
