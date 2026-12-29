import QtQuick
import QtQuick.Layouts

// The evening round: the lamp goes from corner to corner, one thing in each, and out at the end. Then a few papers of the Desk,
// once a week. It starts only when he takes the lamp.
Item {
    id: round
    required property var attic  // AtticRoom.qml
    readonly property var things: attic.queue
    readonly property var row: things[attic.step] || null
    readonly property bool over: attic.step >= things.length
    Row {
        id: steps; anchors.horizontalCenter: parent.horizontalCenter; y: 12; spacing: 9
        Repeater { model: round.things.length; Rectangle { required property int index; width: 9; height: 9; color: index < round.attic.step ? "#a05a10" : index === round.attic.step ? "#ffdc8a" : "#432609" } }
    }
    AtticCard {
        visible: !round.over; anchors { left: parent.left; right: parent.right; margins: 16; verticalCenter: parent.verticalCenter; verticalCenterOffset: 6 }
        attic: round.attic; row: round.row; note: (round.attic.step + 1) + " of " + round.things.length
    }
    Rectangle {
        visible: round.over; anchors { left: parent.left; right: parent.right; margins: 16; verticalCenter: parent.verticalCenter } height: end.implicitHeight + 36; radius: 2; color: Theme.p.bg; border.color: Theme.p.line
        ColumnLayout {
            id: end; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 18 } spacing: 7
            Glow { size: 32; color: Theme.p.hi; text: round.things.length ? "The lamp is out" : "Every corner is at rest" }
            Repeater {
                model: round.attic.done
                RowLayout { id: line; required property var modelData; Layout.fillWidth: true; spacing: 14; Glow { Layout.fillWidth: true; elide: Text.ElideRight; size: 19; glowing: false; color: Theme.p.read; text: line.modelData[0] } Small { text: line.modelData[1] } }
            }
            RowLayout { Layout.topMargin: 6; spacing: 8; Key { filled: true; letter: "⏎"; label: "GOOD NIGHT"; onPressed: round.attic.endRound() } Key { label: "STEP OUT UNDER THE SKY"; onPressed: { round.attic.endRound(); round.attic.outside = true } } }
        }
    }
}
