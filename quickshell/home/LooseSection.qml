import QtQuick
import QtQuick.Layouts

// Unfinished tasks from earlier days, and tasks without a day.
ColumnLayout {
    id: view
    required property var panel  // shell.qml, which holds what the rooms share and calls the engines
    required property var list   // CaughtRoom.qml, which holds the selection
    property int fit: 0          // minutes he has; 0 = not said
    readonly property var all: panel.viewData ? panel.viewData.loose : ({rows:[], more:0})
    readonly property var rows: all.rows.filter(r => fit === 0 || (r.estimate !== null && r.estimate <= fit))
    spacing: 2
    RowLayout {
        Layout.fillWidth: true; Layout.bottomMargin: 6; spacing: 5
        Glow { text: "LOOSE ENDS"; size: 22; font.letterSpacing: 2; color: Theme.p.hi }
        Item { Layout.fillWidth: true }
        Repeater { model: [5, 15, 45, 0]; Key { required property int modelData; label: modelData ? modelData + "m" : "ANY"; picked: view.fit === modelData; onPressed: view.fit = modelData } }
    }
    Repeater {
        model: view.rows
        Rectangle {
            id: loose; required property var modelData
            readonly property bool picked: view.list.isSelected(modelData.id)
            onPickedChanged: if (picked) view.panel.reveal(loose)
            Layout.fillWidth: true; implicitHeight: words.implicitHeight + 12; color: picked || hover.hovered ? Theme.p.selected : "transparent"; opacity: view.panel.reading ? 0.7 : 1
            HoverHandler { id: hover }
            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { view.list.select(loose.modelData.id); view.panel.focusKeys() } }
            Column {
                id: words; anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 10; rightMargin: 10 } spacing: 2
                RowLayout {
                    width: parent.width; spacing: 10
                    Glow { Layout.fillWidth: true; text: loose.modelData.title; wrapMode: Text.Wrap; maximumLineCount: loose.picked ? 3 : 1; elide: Text.ElideRight; size: 22 }
                    Small { text: loose.modelData.estimate ? Days.lengthOf(loose.modelData.estimate) : "" }
                }
                Small { visible: text !== ""; width: parent.width; elide: Text.ElideRight; text: [loose.modelData.project, loose.modelData.carried_from ? "from " + loose.modelData.carried_from : "", view.panel.readyMark(loose.modelData)].filter(x => x).join(" · ") }
                Small { visible: !!loose.modelData.line; width: parent.width; elide: Text.ElideRight; text: "↳ " + loose.modelData.line; color: Theme.p.read }
                Row {
                    visible: loose.picked; spacing: 5; topPadding: 4
                    Key { filled: true; label: "START"; onPressed: view.panel.action("start", loose.modelData) }
                    Key { label: "NOTE"; onPressed: view.panel.action("open", loose.modelData) }
                    Key { label: "OPENS…"; onPressed: view.panel.editOpens(loose.modelData) }
                    Key { label: "LET GO"; onPressed: view.panel.action("let-go", loose.modelData) }
                }
            }
        }
    }
    Small { visible: view.rows.length === 0; Layout.leftMargin: 10; text: view.fit && view.all.rows.length ? "Nothing here is known to fit in " + view.fit + " minutes." : "No loose ends." }
    Small { visible: view.all.more > 0; Layout.leftMargin: 10; Layout.topMargin: 4; text: view.all.more + " more in TaskNotes" }
}
