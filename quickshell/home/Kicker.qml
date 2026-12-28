import QtQuick
import QtQuick.Layouts

RowLayout {
    property string label: ""
    property string side: ""
    Layout.fillWidth: true; spacing: 10
    Glow { text: parent.label; font.family: Theme.face(text); font.pixelSize: Theme.px(text, 22); font.letterSpacing: 2; color: Theme.p.hi }
    Rectangle { Layout.fillWidth: true; height: 1; color: Theme.p.border }
    Small { text: parent.side; visible: text !== "" }
}
