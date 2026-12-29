import QtQuick
import QtQuick.Layouts

// A task in a list. Picked, it has START, DONE and what is needed now and then.
Rectangle {
    id: task
    required property var panel  // shell.qml
    required property var list   // CaughtRoom.qml, which holds the selection
    required property var row
    readonly property bool picked: list.isSelected(row.id)
    onPickedChanged: if (picked) panel.reveal(task)
    onHeightChanged: if (picked) panel.reveal(task)
    Layout.fillWidth: true; implicitHeight: words.implicitHeight + 12; color: picked || hover.hovered ? Theme.p.selected : "transparent"; opacity: panel.reading ? 0.7 : 1
    HoverHandler { id: hover }
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { task.list.select(task.row.id); task.panel.focusKeys() } }
    Column {
        id: words; anchors { left: parent.left; right: parent.right; top: parent.top; topMargin: 6; leftMargin: 10; rightMargin: 10 } spacing: 2
        RowLayout {
            width: parent.width; spacing: 10
            Glow { Layout.fillWidth: true; text: task.row.title; wrapMode: Text.Wrap; maximumLineCount: task.picked ? 3 : 1; elide: Text.ElideRight; size: 22 }
            Small { text: task.row.estimate ? Days.lengthOf(task.row.estimate) : "" }
        }
        Small { visible: text !== ""; width: parent.width; elide: Text.ElideRight; text: [task.row.when, task.row.project, task.row.carried_from ? "from " + task.row.carried_from : "", task.row.due && Days.daysTo(task.row.due) >= 0 ? "due " + Days.shortWhen(task.row.due) : "", task.panel.readyMark(task.row)].filter(x => x).join(" · ") }
        Small { visible: !!task.row.line; width: parent.width; elide: Text.ElideRight; text: "↳ " + task.row.line; color: Theme.p.read }
        Row {
            visible: task.picked; spacing: 5; topPadding: 4
            Key { filled: true; label: "START"; letter: "↵"; onPressed: task.panel.action("start", task.row) }
            Key { label: "DONE"; letter: "d"; onPressed: task.panel.change(task.row, "done") }
            Key { label: "MORE"; letter: "m"; picked: task.list.more; onPressed: task.list.more = !task.list.more }
        }
        Item { visible: task.picked && task.list.more; width: 1; height: 4 }
        Loader { active: task.picked && task.list.more; visible: active; width: parent.width; sourceComponent: Component { TaskMore { panel: task.panel; row: task.row } } }
    }
}
