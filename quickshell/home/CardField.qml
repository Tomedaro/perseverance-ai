import QtQuick

Rectangle {
    id: cardField
    property string hint: ""
    property alias text: cardInput.text
    signal entered()
    signal leave()
    implicitHeight: 32; radius: 2; color: Theme.p.surface; border.color: cardInput.activeFocus ? Theme.p.hi : Theme.p.line
    TextInput {
        id: cardInput
        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 11; rightMargin: 11 }
        clip: true; color: Theme.p.read; selectionColor: Theme.p.line; selectedTextColor: Theme.p.hi; font.family: Theme.mono; font.pixelSize: 13; maximumLength: 300; selectByMouse: true
        Component.onCompleted: { forceActiveFocus(); selectAll() }
        Keys.onPressed: event => {
            if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) cardField.entered();
            else if (event.key === Qt.Key_Escape) cardField.leave();
            else return;
            event.accepted = true;
        }
        Small { visible: cardInput.text === ""; width: parent.width; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; text: cardField.hint; font.pixelSize: 13 }
    }
    MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onPressed: event => { cardInput.forceActiveFocus(); event.accepted = false } }
}
