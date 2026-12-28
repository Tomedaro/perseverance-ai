import QtQuick

Rectangle {
    property int n
    property bool mine
    implicitWidth: 20; implicitHeight: 17; color: mine ? Theme.p.hi : "transparent"; border.color: Theme.p.hi
    Text { anchors.centerIn: parent; text: parent.n; font.family: Theme.crt; font.pixelSize: 16; color: parent.mine ? Theme.p.bg : Theme.p.hi; textFormat: Text.PlainText }
}
