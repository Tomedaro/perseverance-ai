import QtQuick

// The case: everything that was caught, pinned up. What an answer or a word rules out falls off the board.
Item {
    id: board
    required property var attic  // AtticRoom.qml
    readonly property var remain: attic.alive
    // Few enough to be seen falling; with more, only what is left is pinned up, as far as it fits.
    readonly property int most: 48
    readonly property var pinned: attic.view.rows.length <= most ? attic.view.rows : remain.slice(0, most)
    readonly property int count: Math.min(remain.length, most)
    readonly property int across: count > 30 ? 8 : count > 15 ? 6 : count > 8 ? 4 : count > 4 ? 3 : count > 1 ? 2 : 1
    readonly property int down: Math.max(1, Math.ceil(count / across))
    readonly property int under: AtticArt.beam * AtticArt.unit
    readonly property real cellW: (width - 24) / across
    readonly property real cellH: Math.min((height - under - 22) / down, 150)
    Image { anchors.fill: parent; smooth: false; source: AtticArt.cork }
    Glow { x: 14; y: 3; size: 21; color: Theme.p.hi; text: "The case" }
    Row {
        anchors { right: parent.right; rightMargin: 8; top: parent.top; topMargin: 2 } spacing: 12
        Small { anchors.verticalCenter: parent.verticalCenter; text: board.remain.length + " of " + board.attic.view.rows.length + (board.remain.length > board.most ? ", " + board.most + " pinned up" : "") }
        Quiet { visible: board.attic.asked.length > 0 || board.attic.words !== ""; letter: "⌫"; label: "begin again"; onPressed: board.attic.begin() }
    }
    Glow { anchors.centerIn: parent; visible: board.remain.length === 0; size: 26; color: Theme.p.hi; text: board.attic.view.rows.length ? "Nothing fits all that" : "Nothing has been caught yet" }
    Repeater {
        model: board.pinned
        Rectangle {
            id: pin; required property var modelData; required property int index
            readonly property int place: board.remain.findIndex(r => r.id === modelData.id)
            readonly property bool fell: place < 0 || place >= board.most
            readonly property bool face: modelData.kind === "private" && modelData.text === ""
            property real lastX: 0; property real lastY: 0
            function settle() { if (!fell) { lastX = 12 + place % board.across * board.cellW + 5; lastY = board.under + 10 + (board.height - board.under - 22 - board.down * board.cellH) / 2 + Math.floor(place / board.across) * board.cellH + 4 } }
            onPlaceChanged: settle()
            Component.onCompleted: settle()
            Connections { target: board; function onCellWChanged() { pin.settle() } function onCellHChanged() { pin.settle() } function onAcrossChanged() { pin.settle() } }
            x: lastX; y: fell ? lastY + 420 : lastY; width: Math.min(board.cellW - 10, 260); height: Math.min(board.cellH - 9, 120)
            rotation: fell ? 24 : (AtticArt.seed(modelData.id) - 0.5) * 3; opacity: fell ? 0 : 1; visible: opacity > 0; enabled: !fell; z: pinArea.containsMouse ? 2 : 1
            color: face ? "#4a3416" : pinArea.containsMouse ? "#ffcf7a" : modelData.settled ? "#a8783c" : "#d9a45a"
            Behavior on x { enabled: !Theme.reducedMotion; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
            Behavior on y { enabled: !Theme.reducedMotion; NumberAnimation { duration: pin.fell ? 560 : 420; easing.type: pin.fell ? Easing.InQuad : Easing.OutCubic } }
            Behavior on width { enabled: !Theme.reducedMotion; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
            Behavior on height { enabled: !Theme.reducedMotion; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
            Behavior on rotation { enabled: !Theme.reducedMotion; NumberAnimation { duration: 560 } }
            Behavior on opacity { enabled: !Theme.reducedMotion; NumberAnimation { duration: 560 } }
            Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: 3; width: 5; height: 5; color: "#5a1f05" }
            Glow {
                x: 7; y: 10; width: parent.width - 14; height: parent.height - (stamp.visible ? 26 : 12); clip: true; wrapMode: Text.WrapAtWordBoundaryOrAnywhere; elide: Text.ElideRight; glowing: false
                size: board.count > 30 ? 13 : board.count > 8 ? 16 : 20; color: pin.face ? "#c98f3c" : "#1b0f02"
                text: pin.face ? "private" : board.attic.called(pin.modelData)
            }
            Small { id: stamp; visible: pin.height > 58; x: 7; width: parent.width - 14; elide: Text.ElideRight; anchors.bottom: parent.bottom; anchors.bottomMargin: 4; font.pixelSize: 10; color: pin.face ? "#a87830" : "#5a3208"; text: pin.modelData.when }
            MouseArea { id: pinArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: board.attic.open(pin.modelData) }
        }
    }
}
