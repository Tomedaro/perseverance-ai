import QtQuick
import QtQuick.Layouts

// Asked once for each language: may something be prepared for it? (change 0027)
Rectangle {
    id: ask
    required property var panel  // shell.qml, which holds the state and calls the engines
    required property var row    // the task it was asked for
    readonly property string language: row.prepare.language
    implicitHeight: body.implicitHeight + 28; radius: 2; color: "transparent"; border.color: Theme.p.line
    ColumnLayout {
        id: body; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14; leftMargin: 23 } spacing: 10
        Loud { text: "Shall I have something ready for " + ask.language + "?" }
        Told { text: "For your " + ask.language + " tasks: a question to answer aloud, a few words, a way to begin. It is prepared when you put the task on a day or press START, and waits on the card." }
        RowLayout {
            Layout.fillWidth: true; spacing: 22
            ColumnLayout { Layout.fillWidth: true; Layout.fillHeight: false; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignTop; spacing: 4
                Small { font.pixelSize: 10; text: "GOES TO CHATGPT" }
                Line { text: "The task's name, the " + ask.language + " part of your goals note, words you said you were missing, and its last questions." }
            }
            ColumnLayout { Layout.fillWidth: true; Layout.fillHeight: false; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignTop; spacing: 4
                Small { font.pixelSize: 10; text: "STAYS HERE" }
                Line { text: "Your lines, your other goals, your apps and your task notes." }
            }
        }
        Flow {
            Layout.fillWidth: true; spacing: 8
            Key { filled: true; label: "YES, FOR " + ask.language.toUpperCase(); onPressed: ask.panel.allowPreparing(ask.language, true, ask.row.id) }
            Key { label: "SHOW ME ONE FIRST"; onPressed: ask.panel.showOne(ask.row) }
            Key { label: "NO"; onPressed: ask.panel.allowPreparing(ask.language, false, "") }
        }
        Small { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "“Show me one” prepares one for “" + ask.row.title + "” and starts it. You can change your answer under “more” at any time." }
    }
}
