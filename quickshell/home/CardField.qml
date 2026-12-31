import QtQuick

// A line of text. Enter and Esc never reach the view behind it, where they would open or close something.
Rectangle {
    id: cardField
    property string hint: ""
    property bool eager: true  // takes the keyboard as soon as it exists
    property bool downLeaves: false
    property bool large: false // a line that is itself what the view is about
    property alias text: cardInput.text
    property alias maximumLength: cardInput.maximumLength
    readonly property bool typing: cardInput.activeFocus
    signal entered(bool aside)  // aside: with ⇧
    signal tabbed()
    signal leave()
    signal edited()
    function resume() { cardInput.forceActiveFocus() }  // what was typed stays as it is
    function start() { cardInput.forceActiveFocus(); cardInput.selectAll() }
    implicitHeight: large ? 42 : 32; radius: 2; color: Theme.p.surface; border.color: typing ? Theme.p.hi : Theme.p.line
    TextInput {
        id: cardInput
        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 11; rightMargin: 11 }
        clip: true; color: Theme.p.read; selectionColor: Theme.p.line; selectedTextColor: Theme.p.hi; font.family: cardField.large ? Theme.face(text) : Theme.mono; font.pixelSize: cardField.large ? Theme.px(text, 26) : 13; maximumLength: 300; selectByMouse: true
        Component.onCompleted: if (cardField.eager) cardField.start()
        onTextEdited: cardField.edited()
        Keys.onPressed: event => {
            if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) cardField.entered(!!(event.modifiers & Qt.ShiftModifier));
            else if (event.key === Qt.Key_Escape || (cardField.downLeaves && event.key === Qt.Key_Down)) cardField.leave();
            else if (event.key === Qt.Key_Tab) cardField.tabbed();
            else return;
            event.accepted = true;
        }
        Small { visible: cardInput.text === ""; width: parent.width; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; text: cardField.hint; font.family: cardField.large ? Theme.face(text) : Theme.mono; font.pixelSize: cardField.large ? Theme.px(text, 26) : 13 }
    }
    MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onPressed: event => { cardInput.forceActiveFocus(); event.accepted = false } }
}
