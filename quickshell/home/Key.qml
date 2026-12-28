import QtQuick

Rectangle {
    id: key
    property string label: ""
    property bool filled: false
    property bool big: false
    property bool picked: false
    signal pressed()
    // Extra padding: at fractional scales the hinted pixel font draws wider than its measured width.
    implicitWidth: labelText.implicitWidth + (big ? 42 : 26); implicitHeight: big ? 48 : 26
    radius: 2; color: filled ? (mouse.containsMouse ? Theme.p.glow : Theme.p.hi) : picked ? Theme.p.line : (mouse.containsMouse ? Theme.p.selected : "transparent")
    border.color: filled || picked || mouse.containsMouse ? Theme.p.hi : Theme.p.control
    Glow { id: labelText; anchors.centerIn: parent; text: key.label; font.family: key.big ? Theme.face(key.label) : Theme.mono; font.pixelSize: key.big ? Theme.px(key.label, 28) : 11; color: key.filled ? Theme.p.bg : Theme.p.hi; glowing: !key.filled }
    MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { Theme.keyPressed(); key.pressed() } }
}
