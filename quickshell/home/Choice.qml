import QtQuick
import QtQuick.Layouts

// What START should open: asked once after a stop, or changed by hand (change 0024).
Rectangle {
    id: choice
    required property var panel  // shell.qml, which holds the choice
    implicitHeight: asked.implicitHeight + 28; radius: 2; color: "transparent"; border.color: Theme.p.line
    ColumnLayout {
        id: asked; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14; leftMargin: 23 } spacing: 9
        Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: choice.panel.learnTitle; size: 26; color: Theme.p.hi }
        Opens { panel: choice.panel; Layout.fillWidth: true; onLeave: choice.panel.focusKeys() }
    }
}
