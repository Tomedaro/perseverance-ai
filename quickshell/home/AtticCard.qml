import QtQuick
import QtQuick.Layouts

// One thought or one paper in full, with what can be done about it. The numbers are keys: AtticRoom.qml has them.
Rectangle {
    id: card
    required property var attic     // AtticRoom.qml
    required property var row       // a thought, or a paper of the Desk: {path, title, days}
    property string note: ""        // beside its name, such as where the round is
    readonly property bool paper: !!row && row.path !== undefined
    readonly property bool shut: !!row && row.kind === "private" && row.text === ""
    implicitHeight: parts.implicitHeight + 36; radius: 2; color: Theme.p.bg; border.color: Theme.p.hi
    MouseArea { anchors.fill: parent }  // a press beside its keys changes nothing behind it
    ColumnLayout {
        id: parts
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 18 } spacing: 10
        RowLayout {
            Layout.fillWidth: true
            Small { Layout.fillWidth: true; elide: Text.ElideRight; text: !card.row ? "" : card.paper ? "ON THE DESK · untouched for " + (card.row.days === 1 ? "a day" : card.row.days + " days") : (card.attic.names[card.row.kind].toUpperCase() + " · " + card.row.when + " · " + card.row.from) }
            Small { visible: text !== ""; text: card.note }
        }
        Glow {
            Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 5; elide: Text.ElideRight; color: Theme.p.hi
            text: !card.row ? "" : card.paper ? card.row.title : card.shut ? "Something only you know" : card.attic.called(card.row)
            size: text.length > 160 ? 22 : text.length > 60 ? 26 : 32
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
                Key { required property var modelData; required property int index; filled: index === 0; letter: index + 1; label: modelData[0]; onPressed: card.attic.choose(index) }
            }
        }
        Flow {  // which shelf
            visible: card.attic.shelving; Layout.fillWidth: true; spacing: 6
            Repeater { model: card.attic.shelving ? card.attic.view.shelves : []; Key { required property string modelData; label: modelData; onPressed: card.attic.decide("paper-shelf", modelData) } }
        }
    }
}
