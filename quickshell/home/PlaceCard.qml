import QtQuick
import QtQuick.Layouts

// The task that was started, or the place where one was left (change 0023).
Rectangle {
    id: card
    required property var panel  // shell.qml, which holds the state and calls the engines
    property bool quiet: false
    readonly property var row: panel.onTask || panel.placeTask || ({id:"", title:"", line:"", when:"", since:"", opens:""})
    readonly property bool running: panel.onTask !== null
    implicitHeight: cardBody.implicitHeight + 28; radius: 2; color: quiet ? "transparent" : Theme.p.selected; border.color: Theme.p.line; opacity: panel.reading ? 0.7 : 1
    Rectangle { width: 3; height: parent.height; color: card.quiet ? Theme.p.line : Theme.p.hi }
    Connections { target: root; function onAskingChanged() { if (panel.asking !== "") { placeField.text = card.row.line; placeField.start() } else panel.focusKeys() } }
    ColumnLayout {
        id: cardBody; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14; leftMargin: 23 } spacing: 10
        RowLayout {
            Layout.fillWidth: true; spacing: 8
            ColumnLayout {
                Layout.fillWidth: true; spacing: 5
                Small { text: card.running ? "YOU STARTED THIS AT " + card.row.since : (card.row.started ? "YOU STARTED THIS · " : "YOU STOPPED HERE · ") + card.row.when.toUpperCase() }
                Glow { Layout.fillWidth: true; text: card.row.title; elide: Text.ElideRight; font.family: Theme.face(text); font.pixelSize: Theme.px(text, 34); color: Theme.p.hi }
                Line { visible: card.row.line !== ""; text: card.row.line }
                Small { visible: text !== ""; color: Theme.p.hi; text: panel.readyLine(card.row) }
                OpensLine { panel: card.panel; Layout.fillWidth: true; visible: card.row.id !== ""; row: card.row; verb: card.running ? "START" : "CONTINUE" }
                Small { visible: card.row.old === true; Layout.topMargin: 3; font.pixelSize: 13; color: Theme.p.read; text: "It's been a while. Is this still the right next step?" }
            }
            Key { big: true; filled: !card.quiet; label: card.running && card.row.back ? "BACK TO IT" : "▶ CONTINUE"; onPressed: panel.carryOn() }
            Key { visible: card.running; big: true; label: "STOP HERE"; onPressed: panel.stopHere() }
        }
        RowLayout {
            visible: panel.asking === ""; Layout.fillWidth: true; spacing: 8
            Key { visible: !card.running; label: card.row.line !== "" ? "CHANGE THE LINE" : "ADD A LINE"; onPressed: panel.asking = "line" }
            Key { visible: !card.running; label: "FORGET THIS PLACE"; onPressed: panel.setPlace(["forget", card.row.id], null, "Forgotten. “" + card.row.title + "” itself stays in your tasks.", true) }
            Key { label: "NOTE"; onPressed: panel.action("open", card.row) }
            Item { Layout.fillWidth: true }
            Key { visible: panel.nowHidden && panel.dayer !== ""; label: panel.viewData && panel.viewData.state === "empty" ? "PLAN" : "CHANGE THE DAY"; onPressed: panel.plan() }
        }
        ColumnLayout {
            visible: panel.asking !== ""; Layout.fillWidth: true; spacing: 9
            Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.p.line }
            Small { font.pixelSize: 13; color: Theme.p.read; text: panel.asking === "stop" ? "What comes first when you return? One line is enough, or none." : "Change your line, or leave it empty." }
            CardField {
                id: placeField
                Layout.fillWidth: true; implicitHeight: 34; eager: false; hint: "For example: check the date, then write the last sentence"
                onEntered: panel.saveLine(text)
                onLeave: panel.asking = ""
            }
            RowLayout {
                Layout.fillWidth: true; spacing: 8
                Key { filled: true; label: panel.asking === "stop" ? "SAVE MY PLACE" : "SAVE"; onPressed: panel.saveLine(placeField.text) }
                Key { visible: panel.asking === "stop"; label: "IT'S FINISHED"; onPressed: panel.finishTask() }
                Item { Layout.fillWidth: true }
                Key { label: "BACK"; onPressed: panel.asking = "" }
            }
        }
    }
}
