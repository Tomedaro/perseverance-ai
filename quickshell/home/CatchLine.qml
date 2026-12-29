import QtQuick
import QtQuick.Layouts

// One line for what crosses his mind. CATCH gives it to the Council; + TASK makes it a loose end, and nobody is asked.
RowLayout {
    id: line
    property bool hidden: false  // private: no model gets it
    signal caught(string text)
    signal task(string text)
    signal leave()
    function start() { field.start() }
    // The text stays in the field until it is safely stored.
    function stored(text) { if (field.text === text) field.text = ""; hidden = false }
    spacing: 8
    CardField {
        id: field
        Layout.fillWidth: true; eager: false; downLeaves: true; maximumLength: 8000; hint: "What crossed your mind?"
        onEntered: line.caught(text)
        onLeave: line.leave()  // the text stays; Esc again leaves the room
    }
    Item {
        implicitWidth: words.implicitWidth; implicitHeight: 32
        Row {
            id: words; anchors.verticalCenter: parent.verticalCenter; spacing: 7
            Rectangle { width: 13; height: 13; anchors.verticalCenter: parent.verticalCenter; color: "transparent"; border.color: Theme.p.control; Rectangle { visible: line.hidden; anchors.fill: parent; anchors.margins: 3; color: Theme.p.hi } }
            Small { text: "private"; color: line.hidden ? Theme.p.hi : Theme.p.muted }
        }
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: line.hidden = !line.hidden }
    }
    Key { implicitHeight: 32; label: "CATCH"; onPressed: line.caught(field.text) }
    Key { visible: !line.hidden; implicitHeight: 32; label: "+ TASK"; onPressed: line.task(field.text) }  // a task's name goes to ChatGPT when he asks for suggestions
}
