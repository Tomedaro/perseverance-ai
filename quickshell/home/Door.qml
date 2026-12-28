import QtQuick

// The name of the room beside this one, set into the frame on that side.
Item {
    id: door
    property string label: ""
    property string badge: ""
    property point side  // -1, 0 is left; 0, 1 is below
    signal pressed()
    width: side.x !== 0 ? 22 : sign.implicitWidth + 26; height: side.x !== 0 ? sign.implicitWidth + 26 : 22
    Rectangle { anchors.fill: parent; color: Theme.p.bg }
    Glow {
        id: sign
        anchors.centerIn: parent; rotation: 90 * door.side.x; font.letterSpacing: 2; glow: mouse.containsMouse ? 0.8 : 0.4
        color: mouse.containsMouse ? Theme.p.glow : Theme.p.text
        text: (door.side.y < 0 ? "▲ " : door.side.y > 0 ? "▼ " : "") + door.label + (door.badge !== "" ? " " + door.badge : "")
    }
    MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { Theme.keyPressed(); door.pressed() } }
}
