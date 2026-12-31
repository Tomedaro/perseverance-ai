import QtQuick
import QtQuick.Layouts

// One thought or one paper in full, with what can be done about it. The numbers are keys: AtticRoom.qml has them. In the corner
// of the screen, while the paper itself is open in Obsidian, it is small and has no keys: the keyboard is his there.
Rectangle {
    id: card
    required property var attic     // AtticRoom.qml
    required property var row       // a thought, or a paper of the Desk: {path, title, days}
    property string note: ""        // beside its name, such as where the round is
    property bool corner: false
    readonly property bool paper: !!row && row.path !== undefined
    readonly property bool shut: !!row && row.kind === "private" && row.text === ""
    implicitHeight: parts.implicitHeight + 36; radius: 2; color: Theme.p.bg; border.color: Theme.p.hi
    MouseArea { anchors.fill: parent }  // a press beside its keys changes nothing behind it
    ColumnLayout {
        id: parts
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 18 } spacing: 10
        RowLayout {
            Layout.fillWidth: true
            Small { Layout.fillWidth: true; elide: Text.ElideRight; text: !card.row ? "" : card.paper ? (card.corner ? "THE ROUND WAITS" : "ON THE DESK · last changed " + (card.row.since || "")) + (card.corner ? "" : " · " + (card.row.words ? card.row.words + (card.row.words === 1 ? " word" : " words") + (card.row.whole === false ? " and more" : "") : card.row.picture ? "a picture" : "empty")) : (card.attic.names[card.row.kind].toUpperCase() + " · " + card.row.when + " · " + card.row.from) }
            Small { visible: text !== ""; text: card.note }
        }
        Glow {
            Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 5; elide: Text.ElideRight; color: Theme.p.hi
            text: !card.row ? "" : card.paper ? card.row.title : card.shut ? "Something only you know" : card.attic.called(card.row)
            size: text.length > 160 || card.corner ? 22 : text.length > 60 ? 26 : 32
        }
        Rectangle {  // the paper itself, lit by the lamp: often that is enough to decide
            id: sheet
            readonly property bool seen: card.paper && !card.corner
            readonly property string picture: seen && card.row.picture ? "file://" + card.row.picture.split("/").map(encodeURIComponent).join("/") : ""
            visible: seen; Layout.fillWidth: true; implicitHeight: Math.max(44, onIt.implicitHeight + 24); radius: 1; color: "#211606"; border.color: Theme.p.border
            Rectangle { width: 2; height: parent.height; color: Theme.p.control }
            Canvas {  // its corner is folded
                anchors { right: parent.right; top: parent.top } width: 15; height: 15
                onPaint: { let c = getContext("2d"); c.fillStyle = Theme.p.bg; c.beginPath(); c.moveTo(0, 0); c.lineTo(15, 0); c.lineTo(15, 15); c.fill(); c.fillStyle = Theme.p.line; c.beginPath(); c.moveTo(0, 0); c.lineTo(0, 15); c.lineTo(15, 15); c.fill() }
            }
            RowLayout {
                id: onIt; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12; leftMargin: 16; rightMargin: 22 } spacing: 14
                Text {
                    Layout.fillWidth: true; Layout.alignment: Qt.AlignTop; wrapMode: Text.Wrap; maximumLineCount: 7; elide: Text.ElideRight; textFormat: Text.PlainText; font.family: Theme.mono; font.pixelSize: 12; lineHeight: 1.25
                    readonly property string words: sheet.seen && card.row.lines ? card.row.lines.join("\n") : ""
                    text: words !== "" ? words : sheet.picture !== "" ? "Only a picture." : "Nothing is written on it."; color: words !== "" ? Theme.p.read : Theme.p.muted
                }
                Image {
                    visible: sheet.picture !== "" && status !== Image.Error; source: sheet.picture; asynchronous: true; autoTransform: true; fillMode: Image.PreserveAspectFit; sourceSize.height: 260
                    Layout.preferredHeight: 118; Layout.preferredWidth: status === Image.Ready && implicitHeight > 0 ? Math.min(190, 118 * implicitWidth / implicitHeight) : 60
                }
            }
            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: card.attic.openPaper(card.row) }
        }
        Small { visible: !!card.row && !card.paper && card.row.address !== ""; Layout.fillWidth: true; elide: Text.ElideMiddle; text: visible ? (card.row.words && card.row.title ? card.row.title + " · " + card.row.site : card.row.address) : "" }
        Glow { visible: !!card.row && !card.paper && card.row.lead !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight; text: visible ? card.row.lead : ""; size: 22; color: Theme.p.read; glowing: false }
        Text {
            visible: text !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 6; elide: Text.ElideRight; textFormat: Text.PlainText; font.family: Theme.mono; font.pixelSize: 12; lineHeight: 1.3; color: Theme.p.read
            text: !card.row || card.paper ? "" : card.row.why || ({private: "No model has seen it.", link: "Not opened since you caught it.", waiting: "Not answered yet.", failed: "The Council couldn't answer this one.", added: "It is in your plan."})[card.row.state] || ""
        }
        Flow {
            Layout.fillWidth: true; Layout.topMargin: 4; spacing: 8
            Repeater {
                model: card.attic.choices(card.row)
                Key { required property var modelData; required property int index; filled: index === 0; letter: card.corner ? "" : index + 1; label: modelData[0]; onPressed: card.attic.choose(index) }
            }
            Key { visible: card.paper && !card.corner; letter: "o"; label: "OPEN IT"; onPressed: card.attic.openPaper(card.row) }
        }
        Flow {  // which shelf
            visible: card.attic.shelving; Layout.fillWidth: true; spacing: 6
            Repeater { model: card.attic.shelving ? card.attic.view.shelves : []; Key { required property string modelData; label: modelData; onPressed: card.attic.decide("paper-shelf", modelData) } }
        }
        Small { visible: card.paper && card.attic.deciding && card.attic.seen.includes(card.row.path); text: "Obsidian saves it first…" }
        Small { visible: card.corner && !card.attic.deciding && card.attic.told !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.p.hi; text: card.attic.told }
        Quiet { visible: card.corner; label: "back to the round, leave it for now"; onPressed: card.attic.panel.showPanel() }
    }
}
