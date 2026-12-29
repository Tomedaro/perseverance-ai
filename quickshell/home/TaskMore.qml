import QtQuick
import QtQuick.Layouts

// What is needed for a task now and then, the same wherever one is picked (docs/features/home.md): another day, its length,
// its note, what START opens, letting it go. Each press is written at once and can be undone.
ColumnLayout {
    id: more
    required property var panel  // shell.qml, which calls the engines
    property var row
    property string day: row.day || ""  // the day it has, where that is known
    property bool opens: true           // offer to change what START opens
    readonly property bool changes: panel.canChange(row)
    spacing: 7
    component Choices: RowLayout {  // what it is about, and the keys beside it, also when they need two lines
        id: choices
        property string about
        default property alias keys: flow.data
        Layout.fillWidth: true; spacing: 5
        Small { text: choices.about; Layout.preferredWidth: 42; Layout.preferredHeight: 26; Layout.alignment: Qt.AlignTop; verticalAlignment: Text.AlignVCenter }
        Flow { id: flow; Layout.fillWidth: true; spacing: 5 }
    }
    Choices {
        visible: more.changes; about: "WHEN"
        Repeater {
            model: 7
            Key {
                required property int index
                readonly property string day: more.panel.dayIn(index)
                label: index === 0 ? "TODAY" : index === 1 ? "TOMORROW" : Days.shortWhen(day).slice(0, 3)
                picked: more.day === day; onPressed: more.panel.change(more.row, "day:" + day)
            }
        }
        Key { visible: more.day !== "" || !!more.row.carried_from; label: "NO DAY"; onPressed: more.panel.change(more.row, "no-day") }
    }
    Choices {
        visible: more.changes && more.day !== ""; about: "AT"
        Repeater {
            model: [["MORNING", more.panel.hours.parts.morning], ["AFTERNOON", more.panel.hours.parts.afternoon], ["EVENING", more.panel.hours.parts.evening]]
            Key { required property var modelData; label: modelData[0]; picked: more.row.time === modelData[1]; onPressed: more.panel.change(more.row, "time:" + modelData[1]) }
        }
        Key { visible: more.day === more.panel.dayIn(0); label: "RIGHT NOW"; onPressed: more.panel.change(more.row, "time:" + Days.clockOf(more.panel.homeNow)) }
        Key { label: "NO TIME"; picked: more.row.time === "—"; onPressed: more.panel.change(more.row, "no-time") }
    }
    Choices {
        visible: more.changes; about: "TAKES"
        Repeater { model: Days.lengths; Key { required property int modelData; label: Days.lengthOf(modelData); picked: more.row.estimate === modelData; onPressed: more.panel.change(more.row, "length:" + modelData) } }
    }
    Choices {
        about: "OR"
        Key { label: "NOTE"; letter: "o"; onPressed: more.panel.action("open", more.row) }
        Key { visible: more.opens && more.row.action === "start"; label: "OPENS…"; onPressed: more.panel.editOpens(more.row) }
        Key { visible: more.changes; label: "LET GO"; letter: "l"; onPressed: more.panel.change(more.row, "let-go") }
    }
}
