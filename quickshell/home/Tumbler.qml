import QtQuick

// A switch between two things, with their names on either side. `second`: that one is on.
Item {
    id: tumbler
    required property var names
    property bool second: false
    signal flipped()
    implicitWidth: row.implicitWidth; implicitHeight: 26
    component Name: Small {
        property bool on: false
        anchors.verticalCenter: parent.verticalCenter; color: on ? Theme.p.hi : mouse.containsMouse ? Theme.p.text : Theme.p.muted
    }
    Row {
        id: row
        anchors.verticalCenter: parent.verticalCenter; spacing: 9
        Name { text: tumbler.names[0]; on: !tumbler.second }
        Rectangle {
            anchors.verticalCenter: parent.verticalCenter; width: 40; height: 18; radius: 2; color: Theme.p.bg; border.color: mouse.containsMouse ? Theme.p.hi : Theme.p.control
            Rectangle {
                x: tumbler.second ? parent.width - width - 3 : 3; y: 3; width: 17; height: 12; radius: 1; color: mouse.containsMouse ? Theme.p.glow : Theme.p.hi
                Behavior on x { enabled: !Theme.reducedMotion; NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
                Row { anchors.centerIn: parent; spacing: 2; Repeater { model: 3; Rectangle { width: 1; height: 6; color: Theme.p.bg } } }
            }
        }
        Name { text: tumbler.names[1]; on: tumbler.second }
    }
    MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { Theme.keyPressed(); tumbler.flipped() } }
}
