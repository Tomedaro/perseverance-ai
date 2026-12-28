import QtQuick

// A second thing to do, less loud than a Key, with the letter that does the same.
Item {
    id: quiet
    property string letter: ""
    property string label: ""
    signal pressed()
    implicitWidth: words.implicitWidth; implicitHeight: 26
    Row {
        id: words; anchors.verticalCenter: parent.verticalCenter; spacing: 7
        Rectangle {
            visible: quiet.letter !== ""; width: letterText.implicitWidth + 10; height: 18; radius: 2; color: "transparent"; border.color: mouse.containsMouse ? Theme.p.hi : Theme.p.line
            Small { id: letterText; anchors.centerIn: parent; text: quiet.letter; color: Theme.p.read }
        }
        Small { anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 12; text: quiet.label; color: mouse.containsMouse ? Theme.p.hi : Theme.p.muted }
    }
    MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { Theme.keyPressed(); quiet.pressed() } }
}
