import QtQuick
import QtQuick.Layouts

RowLayout {
    property string text: ""
    Layout.fillWidth: true; spacing: 10
    Rectangle { Layout.fillHeight: true; implicitWidth: 2; color: Theme.p.line }
    Text { Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText; font.family: Theme.mono; font.pixelSize: 15; color: Theme.p.read; text: parent.text }
}
