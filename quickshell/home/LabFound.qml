import QtQuick
import QtQuick.Layouts

// What came out of one experiment: expected, was, most people; and the one thing it could change (docs/features/lab.md).
ColumnLayout {
    id: found
    required property var lab  // LabRoom.qml
    required property var row  // as the engine gives it
    readonly property var change: row.change
    component Box: Rectangle {
        id: box
        property string head: ""
        property string value: ""
        property string source: ""
        property bool mine: false
        Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.fillHeight: true; implicitHeight: inside.implicitHeight + 24; radius: 2; color: "transparent"; border.color: mine ? Theme.p.hi : Theme.p.line
        ColumnLayout {
            id: inside; x: 14; y: 12; width: parent.width - 28; spacing: 4
            Small { text: box.head }
            Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: box.value; size: box.source !== "" ? 24 : 34; color: box.mine ? Theme.p.hi : Theme.p.text; glowing: box.mine }
            Small { visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; text: box.source }
        }
    }
    spacing: 10
    RowLayout {
        Layout.fillWidth: true; spacing: 12
        Box { head: "YOU EXPECTED"; value: found.row.expected }
        Box { head: found.row.id === "bike" ? "AFTER DRAWING IT" : "IT WAS"; value: found.row.was; mine: true }
        Box { head: "OTHERS"; value: found.row.most; source: found.row.source }
    }
    Glow { Layout.fillWidth: true; Layout.topMargin: 4; wrapMode: Text.Wrap; text: found.row.said; size: 30; color: Theme.p.hi }
    Told { text: found.row.why }
    ColumnLayout {  // his ranges, and where the truth lies
        visible: found.row.ranges.length > 0; Layout.fillWidth: true; spacing: 1
        Repeater {
            model: found.row.ranges
            RowLayout {
                id: range; required property var modelData
                readonly property real from: Math.min(modelData.low, modelData.truth)
                readonly property real span: Math.max(modelData.high, modelData.truth) - from || 1
                Layout.fillWidth: true; spacing: 14
                Small { Layout.preferredWidth: 270; elide: Text.ElideRight; font.pixelSize: 12; text: range.modelData.ask; color: Theme.p.read }
                Item {
                    id: bar; Layout.fillWidth: true; implicitHeight: 19
                    function along(n) { return (0.06 + 0.88 * (n - range.from) / range.span) * width }
                    Rectangle { x: bar.along(range.modelData.low); y: 6; height: 7; width: Math.max(4, bar.along(range.modelData.high) - x); color: range.modelData.held ? Theme.p.hi : Theme.p.faint }
                    Rectangle { x: bar.along(range.modelData.truth) - 1; y: 1; width: 3; height: 17; color: "#ffdc8a" }
                }
                Small { Layout.preferredWidth: 70; horizontalAlignment: Text.AlignRight; font.pixelSize: 13; text: range.modelData.truth; color: range.modelData.held ? Theme.p.hi : Theme.p.muted }
            }
        }
    }
    Told { visible: found.row.missed.length > 0; color: Theme.p.text; text: "Missing: " + found.row.missed.join(" · ") }
    Small { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; text: found.row.note }
    Rectangle {
        visible: !!found.change; Layout.fillWidth: true; Layout.topMargin: 4; implicitHeight: offer.implicitHeight + 26; radius: 2; color: Theme.p.surface; border.color: Theme.p.line
        ColumnLayout {
            id: offer; x: 16; y: 13; width: parent.width - 32; spacing: 7
            RowLayout { Layout.fillWidth: true; Glow { Layout.fillWidth: true; text: found.change ? found.change.title : ""; size: 22; color: Theme.p.hi } Small { text: found.change ? found.change.where : "" } }
            Told { text: found.change ? found.change.what : "" }
            RowLayout {
                spacing: 8
                Key { visible: !!found.change && found.change.on === null; filled: true; label: "YES, DO THAT"; letter: "y"; onPressed: found.lab.turn(found.row.id, true) }
                Key { visible: !!found.change && found.change.on === null; label: "NO, THANKS"; letter: "n"; onPressed: found.lab.turn(found.row.id, false) }
                Small { visible: !!found.change && found.change.on !== null; font.pixelSize: 13; color: Theme.p.read; text: found.change && found.change.on ? "✓ It does that now." : "It changes nothing." }
                Quiet { visible: !!found.change && found.change.on !== null; label: found.change && found.change.on ? "switch it off" : "switch it on after all"; onPressed: found.lab.turn(found.row.id, !found.change.on) }
            }
        }
    }
}
