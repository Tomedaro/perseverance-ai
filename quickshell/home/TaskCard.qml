import QtQuick
import QtQuick.Layouts

// One task and one button. `kind` is where it comes from: "place" (started, or left here), "now", "today", "loose" or "small".
ColumnLayout {
    id: card
    required property var panel  // shell.qml, which holds what the rooms share and calls the engines
    required property string kind
    required property var row
    property bool whole: true    // false: only five minutes of it are offered
    property bool detailed: false
    property bool more: false    // there is something else to offer
    signal another()
    signal details()
    readonly property bool place: kind === "place"
    readonly property bool running: place && panel.onTask !== null
    function press() { if (kind === "small" && !whole) panel.fiveId = row.id; if (place) panel.carryOn(); else panel.action(row.action === "start" ? "start" : "open", row) }
    function listed(parts) { return parts.filter(x => x).join(" · ") }
    spacing: 7
    Small {
        text: card.running ? "YOU STARTED THIS AT " + card.row.since
            : card.place ? (card.row.started ? "YOU STARTED THIS · " : "YOU STOPPED HERE · ") + (card.row.when || "").toUpperCase()  // the row can change an instant before its kind
            : card.listed([card.kind === "small" ? "ONE SMALL THING" : card.kind === "loose" ? "FROM YOUR LOOSE ENDS" : card.kind === "today" ? "TODAY" + (card.row.time === "—" ? "" : " " + card.row.time) : card.row.when, card.row.project,
                           card.row.estimate ? card.row.estimate + " MIN" : "", card.row.carried_from ? "from " + card.row.carried_from : ""])
    }
    RowLayout {
        Layout.fillWidth: true; spacing: 22
        ColumnLayout {
            Layout.fillWidth: true; Layout.alignment: Qt.AlignTop; spacing: 5
            Glow { Layout.fillWidth: true; text: card.row.title; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; size: 36; color: Theme.p.hi }
            Line { visible: !!card.row.line; text: card.row.line || "" }
            Small { visible: text !== ""; color: Theme.p.hi; text: card.panel.readyLine(card.row) }
            Small { visible: !card.whole; font.pixelSize: 13; color: Theme.p.read; text: "Five minutes of it are enough. The Coach says when they are over." }
            Small { visible: card.row.old === true; font.pixelSize: 13; color: Theme.p.read; text: "It's been a while. Is this still the right next step?" }
        }
        Key { big: true; filled: true; letter: "↵"; Layout.alignment: Qt.AlignTop; label: card.running && card.row.back ? "BACK TO IT" : card.place ? "▶ CONTINUE" : card.row.action === "start" ? "▶ START" : "OPEN"; onPressed: card.press() }
    }
    RowLayout {
        visible: card.panel.asking === ""; spacing: 22
        Quiet { visible: card.running; letter: "s"; label: "stop here"; onPressed: card.panel.stopHere() }
        Quiet { visible: card.running || card.panel.canChange(card.row); letter: "d"; label: "done"; onPressed: { if (card.running) card.panel.finishTask(); else card.panel.change(card.row, "done") } }
        Quiet { visible: card.more && !card.running; letter: "x"; label: "not this one"; onPressed: card.another() }
        Quiet { letter: "m"; label: card.detailed ? "less" : "more"; onPressed: card.details() }
    }
    ColumnLayout {
        visible: card.detailed && card.panel.asking === ""; Layout.fillWidth: true; spacing: 9
        OpensLine { panel: card.panel; Layout.fillWidth: true; visible: card.place || card.row.action === "start"; row: card.row; verb: card.place && !card.running ? "CONTINUE" : "START" }
        TaskMore { panel: card.panel; row: card.row; opens: false; day: ["now", "today"].includes(card.kind) || card.row.status ? card.panel.dayIn(0) : ""; Layout.fillWidth: true }
        RowLayout {
            visible: card.place && !card.running; spacing: 8
            Key { label: card.row.line ? "CHANGE THE LINE" : "ADD A LINE"; onPressed: card.panel.asking = "line" }
            Key { label: "FORGET THIS PLACE"; onPressed: card.panel.setPlace(["forget", card.row.id], null, "Forgotten. “" + card.row.title + "” itself stays in your tasks.", "undo-place") }
        }
    }
    ColumnLayout {
        visible: card.place && card.panel.asking !== ""; Layout.fillWidth: true; spacing: 9
        onVisibleChanged: if (visible) { line.text = card.row.line; line.start() }
        Small { font.pixelSize: 13; color: Theme.p.read; text: card.panel.asking === "stop" ? "What comes first when you return? One line is enough, or none." : "Change your line, or leave it empty." }
        CardField {
            id: line
            Layout.fillWidth: true; implicitHeight: 34; eager: false; hint: "For example: check the date, then write the last sentence"
            onEntered: card.panel.saveLine(text)
            onLeave: { card.panel.asking = ""; card.panel.focusKeys() }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 8
            Key { filled: true; label: card.panel.asking === "stop" ? "SAVE MY PLACE" : "SAVE"; onPressed: card.panel.saveLine(line.text) }
            Key { visible: card.panel.asking === "stop"; label: "IT IS DONE"; onPressed: card.panel.finishTask() }
            Item { Layout.fillWidth: true }
            Key { label: "BACK"; onPressed: card.panel.asking = "" }
        }
    }
}
