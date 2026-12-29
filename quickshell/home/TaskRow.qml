import QtQuick
import QtQuick.Layouts

// A task in the list. Its box puts it on the day. Picked, it has START, DONE and what is needed now and then.
Rectangle {
    id: task
    required property var panel  // shell.qml
    required property var list   // TasksRoom.qml, which holds the selection
    required property var row    // `n`: its number on the day; without one it is not on it
    readonly property bool picked: list.isSelected(row.id)
    readonly property bool told: list.over.includes(row.id)  // he said it is done
    onPickedChanged: if (picked) panel.reveal(task)
    onHeightChanged: if (picked) panel.reveal(task)
    Layout.fillWidth: true; implicitHeight: words.implicitHeight + 12; color: picked || hover.hovered ? Theme.p.selected : "transparent"; opacity: panel.reading ? 0.7 : 1
    HoverHandler { id: hover }
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { task.panel.focusKeys(); task.list.select(task.row.id) } }
    Item {
        x: 10; y: 9; width: 20; height: 17
        Flag { visible: !!task.row.n; n: task.row.n || 0; mine: true }
        Rectangle { visible: !task.row.n; anchors.fill: parent; color: "transparent"; border.color: box.containsMouse ? Theme.p.hi : Theme.p.control }
        MouseArea { id: box; anchors.fill: parent; anchors.margins: -7; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { task.panel.focusKeys(); task.list.select(task.row.id); task.list.tick(task.row) } }
    }
    Column {
        id: words; anchors { left: parent.left; right: parent.right; top: parent.top; topMargin: 6; leftMargin: 42; rightMargin: 10 } spacing: 2
        RowLayout {
            width: parent.width; spacing: 10
            Glow { Layout.fillWidth: true; text: task.row.title; wrapMode: Text.Wrap; maximumLineCount: task.picked ? 3 : 1; elide: Text.ElideRight; size: 22; color: task.row.n ? Theme.p.hi : Theme.p.text }
            Key { visible: !task.picked && task.told && task.panel.canChange(task.row); filled: true; label: "DONE"; onPressed: task.panel.change(task.row, "done") }
            Small { visible: !task.picked; Layout.maximumWidth: task.width * 0.3; elide: Text.ElideRight; text: about.said }
            Small { visible: text !== ""; font.pixelSize: 13; color: Theme.p.read; text: task.row.time && task.row.time !== "—" && !task.row.when ? task.row.time : "" }
            Small { text: task.row.estimate ? Days.lengthOf(task.row.estimate) : "" }
        }
        Small {
            id: about
            readonly property string said: [task.row.when, task.row.project, task.row.repeats ? "repeats" : "", task.row.carried_from ? "from " + task.row.carried_from : "", task.row.due && Days.daysTo(task.row.due) >= 0 ? "due " + Days.shortWhen(task.row.due) : "", task.panel.readyMark(task.row)].filter(x => x).join(" · ")
            visible: task.picked && said !== ""; width: parent.width; elide: Text.ElideRight; text: said
        }
        Small { visible: !!task.row.line; width: parent.width; elide: Text.ElideRight; text: "↳ " + task.row.line; color: Theme.p.read }
        Row {
            visible: task.picked; spacing: 5; topPadding: 4
            Key { filled: !task.told; label: task.row.action === "start" ? "START" : "OPEN"; letter: "↵"; onPressed: task.panel.action(task.row.action === "start" ? "start" : "open", task.row) }
            Key { visible: task.panel.canChange(task.row); filled: task.told; label: "DONE"; letter: "d"; onPressed: task.panel.change(task.row, "done") }
            Key { label: "MORE"; letter: "m"; picked: task.list.more; onPressed: task.list.more = !task.list.more }
        }
        Item { visible: task.picked && task.list.more; width: 1; height: 4 }
        Loader { active: task.picked && task.list.more; visible: active; width: parent.width; sourceComponent: Component { TaskMore { panel: task.panel; row: task.row } } }
    }
}
