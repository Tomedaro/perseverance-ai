import QtQuick
import QtQuick.Layouts

// What both views of DAY have above them: which day, and whether it is planned or closed.
RowLayout {
    id: head
    required property var panel  // shell.qml
    property string title: ""
    property string side: ""
    property string at: ""       // "today", "tomorrow" or "close"
    Layout.fillWidth: true; spacing: 8
    Glow { Layout.fillWidth: true; text: head.title; size: 32; elide: Text.ElideRight; color: Theme.p.hi }
    Small { visible: head.side !== ""; Layout.rightMargin: 8; text: head.side }
    Key { label: (head.at === "close" ? "PLAN " : "") + "TODAY"; picked: head.at === "today"; onPressed: head.panel.planDay(false) }
    Key { label: (head.at === "close" ? "PLAN " : "") + "TOMORROW"; picked: head.at === "tomorrow"; onPressed: head.panel.planDay(true) }
    Key { label: "CLOSE"; picked: head.at === "close"; onPressed: head.panel.closeDay() }
}
