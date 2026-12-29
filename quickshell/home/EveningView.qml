import QtQuick
import QtQuick.Layouts

// Close the day (change 0021). Nothing is written before CLOSE THE DAY.
Room {
    id: view
    name: "evening"; hotkey: "e"; place: Qt.point(1, 0)
    function enter() { open() }
    property var day: null        // what the day held, as the engine read it; null = not read yet
    property double readAt: 0
    property var items: []       // the day's things; choice: "" (leave as it is), "done", "tomorrow" or "let go"
    property string picked: ""
    property string say: ""
    property string busy: ""     // what is running: "reading", "closing"
    property bool failed: false
    property bool adding: false
    property bool all: false     // more than the first loose ends are shown
    property int turns: 0
    property var lines: ({})     // lines typed in the closing view, by task
    readonly property int now: day ? (day.after_midnight ? 1440 : panel.clockAfter(day.now, readAt)) : panel.homeNow
    readonly property var loose: day ? day.loose.filter(r => !items.some(i => i.id === r.id)) : []
    function open() {
        panel.showing = name;
        day = null; items = []; lines = {}; picked = ""; adding = false; all = false; failed = false; say = ""; busy = "reading";
        let turn = ++turns;
        panel.callDay(["evening"], null, "Couldn't read your tasks.", r => {
            if (turn !== turns) return;
            busy = "";
            if (!r.ok) { failed = true; say = r.error; return }
            day = r; readAt = Date.now();
            items = r.items.map(i => Object.assign({}, i, {choice:""}));
            let open = items.filter(i => !i.done && !i.fixed);
            picked = open.length ? open[0].id : "";
            adding = open.length === 0 && r.loose.length > 0;
            say = open.length ? "What you don't mark stays as it is." : items.some(i => i.done) ? "Everything you planned is finished." : "Nothing was planned. Did you finish something anyway?";
        });
    }
    function choose(id, choice) {
        let item = items.find(i => i.id === id);
        if (!item || item.done || item.fixed || busy !== "") return;
        let next = item.choice === choice ? "" : choice;
        picked = id;
        // Something added from the loose ends goes back there when nothing is chosen for it.
        items = next === "" && item.added ? items.filter(i => i.id !== id) : items.map(i => i.id === id ? Object.assign({}, i, {choice:next}) : i);
        say = next === "let go" ? "Let go. It is archived: out of every list, and its note stays." : "What you don't mark stays as it is.";
    }
    // Keys go on to the next thing without a choice, so a day closes with one key each.
    function chooseNext(choice) {
        let k = items.findIndex(i => i.id === picked);
        choose(picked, choice);
        let rest = items.slice(k + 1).concat(items.slice(0, Math.max(0, k))).find(i => !i.done && !i.fixed && i.choice === "");
        let now = items.find(i => i.id === picked);
        if (rest && (!now || now.choice !== "")) picked = rest.id;
    }
    function addFinished(row) {
        if (busy !== "") return;
        items = items.concat([Object.assign({}, row, {at:"", done:false, added:true, choice:"done"})]); picked = row.id;
        adding = loose.length > 0;
    }
    function close() {
        if (!day || busy !== "") return;
        busy = "closing";
        let turn = ++turns, name = Days.dayName(day.day);
        let chosen = items.filter(i => i.choice !== "").map(i => Object.assign({}, i, {line:lines[i.id] ?? i.line}));
        panel.callDay(["close"], {day:day.day, items:chosen}, "Couldn't close this day. Try again.", r => {
            if (turn !== turns) return;
            busy = "";
            if (!r.ok) { say = r.error; return }
            panel.showing = "now"; panel.dropDraft();
            let first = chosen.find(i => i.choice === "tomorrow" && i.line.trim() !== "");
            panel.kept = [name + " is closed."].concat(r.lit.length ? ["You moved " + r.lit.join(" and ") + " forward."] : [], r.failed, first ? [(day.after_midnight ? Days.dayName(day.next) : "Tomorrow") + ", “" + first.title + "” starts here:"] : []).join(" ");
            panel.keptLine = first ? first.line.trim() : ""; panel.keptUndo = true; panel.keptNext = "PLAN " + (day.after_midnight ? Days.dayName(day.next).toUpperCase() : "TOMORROW");
            panel.refresh(); panel.readCaught();
        });
    }
    function key(event) {
        let open = items.filter(i => !i.done && !i.fixed), k = open.findIndex(i => i.id === picked), typed = event.text;
        if (event.key === Qt.Key_Down || event.key === Qt.Key_Up) { if (open.length) picked = open[Math.max(0, Math.min(open.length - 1, k + (event.key === Qt.Key_Down ? 1 : -1)))].id }
        else if (typed === "d") chooseNext("done");
        else if (typed === "t") chooseNext("tomorrow");
        else if (typed === "l") chooseNext("let go");
        else if (typed === "w") { let i = items.findIndex(i => i.id === picked && i.choice === "tomorrow"); if (i >= 0) closeRows.itemAt(i).write() }
        else if (typed === "+") adding = !adding;
        else if (typed === "k") close();
        else return;
        event.accepted = true;
    }
    spacing: 10
    DayHead {
        readonly property int finished: view.items.filter(i => i.done || i.choice === "done").length
        panel: view.panel; at: "close"; title: view.day ? "How did " + Days.dayName(view.day.day) + " go?" : "Reading…"; side: finished ? finished + " done" : ""
    }
    Landscape {
        hours: panel.hours
        Layout.fillWidth: true; Layout.topMargin: -4; rows: 46; now: view.now
        // A flag is filled once its task is done.
        flags: view.items.map((i, k) => ({at:Days.minutesOf(i.at), dur:i.dur, n:k + 1, mine:i.done || i.choice === "done", picked:i.id === view.picked, past:["tomorrow", "let go"].includes(i.choice)})).filter(f => f.at >= 0)
    }
    ColumnLayout {
        Layout.fillWidth: true; spacing: 0
        Repeater {
            id: closeRows
            model: view.items
            Rectangle {
                id: closeRow; required property var modelData; required property int index
                readonly property bool open: !modelData.done && !modelData.fixed
                readonly property bool finished: modelData.done || modelData.choice === "done"
                readonly property bool leaving: ["tomorrow", "let go"].includes(modelData.choice)
                readonly property bool picked: view.picked === modelData.id
                onPickedChanged: if (picked) panel.reveal(closeRow)
                readonly property bool writing: open && modelData.choice === "tomorrow"
                function write() { closeLine.start() }
                Layout.fillWidth: true; implicitHeight: !open ? 34 : writing ? 82 : modelData.choice === "" && modelData.line !== "" ? 56 : 42; color: open && (picked || closeHover.hovered) ? Theme.p.selected : "transparent"
                HoverHandler { id: closeHover }
                MouseArea { anchors.fill: parent; enabled: closeRow.open; onClicked: { view.picked = closeRow.modelData.id; panel.focusKeys() } }
                Rectangle { visible: closeRow.index > 0; width: parent.width; height: 1; color: Theme.p.border }
                RowLayout { x: 10; width: parent.width - 20; height: closeRow.open ? 42 : 34; spacing: 10
                    Small { Layout.preferredWidth: 46; text: closeRow.modelData.at || "—"; font.pixelSize: 13; color: closeRow.finished ? Theme.p.muted : Theme.p.read }
                    Flag { n: closeRow.index + 1; mine: closeRow.finished; opacity: closeRow.leaving || closeRow.modelData.done ? 0.4 : 1 }
                    Glow { Layout.fillWidth: true; text: closeRow.modelData.title; elide: Text.ElideRight; size: 23; font.strikeout: closeRow.modelData.done; color: closeRow.modelData.done || closeRow.leaving ? Theme.p.faint : closeRow.finished ? Theme.p.hi : Theme.p.text; glowing: closeRow.modelData.choice === "done" }
                    Small { visible: !closeRow.open; text: closeRow.modelData.done ? "done" : closeRow.modelData.id.startsWith("note:") ? "time block" : "repeats, tick it in TaskNotes" }
                    Repeater {
                        model: closeRow.open ? [["DONE", "done"], [view.day && view.day.after_midnight ? Days.dayName(view.day.next).toUpperCase() : "TOMORROW", "tomorrow"], ["LET GO", "let go"]] : []
                        Key { required property var modelData; label: modelData[0]; picked: closeRow.modelData.choice === modelData[1]; onPressed: view.choose(closeRow.modelData.id, modelData[1]) }
                    }
                }
                Small { visible: closeRow.open && !closeRow.writing && closeRow.modelData.choice === "" && closeRow.modelData.line !== ""; x: 96; y: 35; width: parent.width - 106; elide: Text.ElideRight; text: "↳ " + closeRow.modelData.line; color: Theme.p.read }
                CardField {
                    id: closeLine
                    visible: closeRow.writing; x: 96; y: 42; width: parent.width - 106; eager: false; hint: "Where will you pick it up? One line, or nothing"
                    Component.onCompleted: text = view.lines[closeRow.modelData.id] ?? closeRow.modelData.line
                    // Kept outside items: a new list would rebuild this row while the user types.
                    onEdited: view.lines[closeRow.modelData.id] = text
                    onTypingChanged: if (typing) view.picked = closeRow.modelData.id
                    onEntered: panel.focusKeys()
                    onLeave: panel.focusKeys()
                }
            }
        }
    }
    ColumnLayout {
        visible: view.adding; Layout.fillWidth: true; spacing: 2
        Kicker { label: "ALSO DONE?"; side: "your loose ends" }
        Repeater {
            model: view.all ? view.loose : view.loose.slice(0, 10)
            Rectangle {
                id: alsoRow; required property var modelData; Layout.fillWidth: true; implicitHeight: 32; color: alsoMouse.containsMouse ? Theme.p.selected : "transparent"
                RowLayout { anchors { fill: parent; leftMargin: 10; rightMargin: 10 } spacing: 10
                    Rectangle { implicitWidth: 13; implicitHeight: 13; color: "transparent"; border.color: alsoMouse.containsMouse ? Theme.p.hi : Theme.p.control }
                    Glow { Layout.fillWidth: true; text: alsoRow.modelData.title; elide: Text.ElideRight; size: 21 }
                    Small { text: alsoRow.modelData.since ? "from " + alsoRow.modelData.since : alsoRow.modelData.project || "" }
                }
                MouseArea { id: alsoMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { panel.focusKeys(); view.addFinished(alsoRow.modelData) } }
            }
        }
        Small { visible: view.loose.length === 0; text: "No loose ends." }
        Small {
            visible: view.loose.length > 10; Layout.leftMargin: 10; Layout.topMargin: 3; text: view.all ? "fewer ▴" : (view.loose.length - 10) + " more ▸"
            MouseArea { anchors.fill: parent; anchors.margins: -5; cursorShape: Qt.PointingHandCursor; onClicked: { view.all = !view.all; panel.focusKeys() } }
        }
    }
    Text {
        Layout.fillWidth: true; Layout.topMargin: 4; wrapMode: Text.Wrap; textFormat: Text.PlainText; font.family: Theme.mono; font.pixelSize: 13; color: Theme.p.read
        text: ({reading:"Reading your day…", closing:"Closing the day…"})[view.busy] || view.say
    }
    Key { visible: view.failed; label: "RETRY"; onPressed: view.open() }
    RowLayout {  // at most once in seven days (ADR 0021)
        visible: !!view.day && view.day.paused > 0; Layout.fillWidth: true; spacing: 8
        function said(answer) { view.day = Object.assign({}, view.day, {paused:0}); view.panel.callHome(["pause-helped", answer], null, "", () => {}) }
        id: helped
        Told { Layout.fillWidth: true; text: "The pause came up " + (view.day && view.day.paused === 1 ? "once" : (view.day ? view.day.paused : 0) + " times") + " in the last seven days. Did it help you?" }
        Key { label: "YES"; onPressed: helped.said("yes") }
        Key { label: "NOT REALLY"; onPressed: helped.said("no") }
        Key { label: "SKIP"; onPressed: helped.said("skipped") }
    }
    RowLayout {
        visible: !view.failed; Layout.fillWidth: true; Layout.topMargin: 6; spacing: 8
        Key { big: true; filled: true; letter: "k"; label: "CLOSE THE DAY"; onPressed: view.close() }
        Item { Layout.fillWidth: true }
        Key { visible: view.adding || view.loose.length > 0; label: view.adding ? "HIDE LOOSE ENDS" : "+ SOMETHING ELSE I DID"; onPressed: view.adding = !view.adding }
    }
}
