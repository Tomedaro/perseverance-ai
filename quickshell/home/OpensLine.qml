import QtQuick

// What START opens for a task. Pressing it opens the choice.
Small {
    required property var panel  // shell.qml, which holds the state and calls the engines
    property var row
    property string verb: "START"
    elide: Text.ElideRight; color: opensMouse.containsMouse ? Theme.p.hi : Theme.p.muted
    text: (panel.learning && panel.learning.id === row.id ? "▾ " : "▸ ") + (row.opens ? verb + " OPENS  " + row.opens : row.kit ? verb + " OPENS NOTHING" : "OPENS NOTHING YET. IT LEARNS WHAT YOU USE") + (row.kit && row.kit.workspace ? "  · ON WORKSPACE " + row.kit.workspace : "") + (row.kit && !row.kit.all && row.scope ? "  · ONLY FOR THIS TASK" : "")
    MouseArea { id: opensMouse; anchors.fill: parent; anchors.margins: -3; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { panel.focusKeys(); if (panel.learning && panel.learning.id === parent.row.id) panel.learning = null; else panel.editOpens(parent.row) } }
}
