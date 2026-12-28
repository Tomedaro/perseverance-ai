import QtQuick
import QtQuick.Layouts

// One change of the conversation, as before and after.
Rectangle {
    id: card
    required property var change
    property bool busy: false
    signal accepted()
    signal refused()
    signal takenBack()
    readonly property bool written: change.state === "yes"
    Layout.fillWidth: true; implicitHeight: body.implicitHeight + 20; color: Theme.p.surface; border.color: Theme.p.line; opacity: written ? 0.75 : 1
    Rectangle { width: 3; height: parent.height; color: card.written ? Theme.p.faint : Theme.p.hi }
    ColumnLayout {
        id: body; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 10; leftMargin: 15 } spacing: 5
        Glow { Layout.fillWidth: true; elide: Text.ElideRight; text: card.change.head; size: 20; color: Theme.p.hi }
        Told { visible: card.change.old !== ""; color: Theme.p.muted; font.strikeout: true; text: card.change.old }
        Told { visible: card.change.new !== ""; color: Theme.p.glow; text: (card.change.old !== "" ? "→ " : "") + card.change.new }
        Told { visible: card.change.more !== ""; font.pixelSize: 12; text: card.change.more }
        // What he understood, or a whole goal: why, how you would know, milestones, the first step.
        Repeater {
            model: card.change.parts || []
            ColumnLayout {
                id: part; required property var modelData
                Layout.fillWidth: true; Layout.topMargin: 3; spacing: 3
                Small { visible: text !== ""; font.pixelSize: 10; text: part.modelData.name }
                Repeater {
                    model: part.modelData.lines
                    RowLayout {
                        id: line; required property string modelData; required property int index
                        Layout.fillWidth: true; spacing: 9
                        Rectangle { visible: part.modelData.name === "MILESTONES"; Layout.alignment: Qt.AlignTop; Layout.topMargin: 5; implicitWidth: 9; implicitHeight: 9; color: "transparent"; border.color: line.index ? Theme.p.line : Theme.p.hi; border.width: line.index ? 1 : 2 }
                        Told { text: line.modelData }
                    }
                }
            }
        }
        Small { visible: card.change.why !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; text: card.change.why }
        RowLayout {
            Layout.topMargin: 3; spacing: 8; opacity: card.busy ? 0.4 : 1
            Key { visible: !card.written; filled: true; label: "ACCEPT"; onPressed: card.accepted() }
            Key { visible: !card.written; label: "NO"; onPressed: card.refused() }
            Small { visible: card.written; text: "✓ written" }
            Key { visible: card.written; label: "UNDO"; onPressed: card.takenBack() }
        }
    }
}
