import QtQuick

// Behind the curtain: one corner of the attic in the large. Each kind of thing has its own piece of furniture with room
// for a few; every text stands still. The case, a corkboard with everything, is AtticCase.qml.
Item {
    id: stage
    required property var attic  // AtticRoom.qml
    required property string corner
    property int page: 0
    readonly property int unit: AtticArt.unit
    readonly property int under: AtticArt.beam * unit
    readonly property var things: attic.inCorner(corner)
    readonly property int fits: corner === "word" ? 8 : 6
    readonly property int pages: Math.max(1, Math.ceil(things.length / fits))
    readonly property var shown: things.slice(page % pages * fits, page % pages * fits + fits)
    readonly property bool shut: corner === "private" && !attic.unlocked
    onCornerChanged: page = 0
    readonly property var lands: ({question:"What ends in a question mark", link:"What holds a web address", word:"A word or two, like the name of an app", remark:"Everything else", private:"What you mark as private"})

    Image {
        anchors.fill: parent; smooth: false; cache: false; retainWhileLoading: true
        source: ({question: () => AtticArt.garden(stage.shown.length), link: () => AtticArt.shelf, word: () => AtticArt.cabinet, remark: () => AtticArt.trunk, private: () => AtticArt.velvet, write: () => AtticArt.paper})[stage.corner]()
    }
    Glow { x: 14; y: 3; size: 21; color: Theme.p.hi; text: stage.attic.names[stage.corner] }
    Row {
        anchors { right: parent.right; rightMargin: 8; top: parent.top; topMargin: 2 } spacing: 10
        Small { anchors.verticalCenter: parent.verticalCenter; visible: stage.corner !== "write" && stage.things.length > 0; text: stage.pages > 1 ? (stage.page % stage.pages + 1) + " of " + stage.pages : stage.things.length + (stage.things.length === 1 ? " thing" : " things") }
        Quiet { visible: stage.pages > 1 && !stage.shut; letter: "+"; label: "more"; onPressed: stage.page++ }
    }
    Rectangle {
        anchors.centerIn: parent; visible: stage.corner !== "write" && stage.things.length === 0; width: 420; height: 74; color: Theme.p.bg; border.color: Theme.p.line
        Glow { anchors.horizontalCenter: parent.horizontalCenter; y: 12; size: 26; text: "Nothing in here now"; color: Theme.p.hi }
        Small { anchors.horizontalCenter: parent.horizontalCenter; y: 46; font.pixelSize: 12; text: stage.lands[stage.corner] ? stage.lands[stage.corner] + " lands here." : "" }
    }

    // Open questions: a firefly on its stalk in each pane, brighter when an answer waits. Only its light breathes.
    Repeater {
        model: stage.corner === "question" ? stage.shown : []
        Item {
            id: pane; required property var modelData; required property int index
            readonly property bool answered: modelData.lead !== ""
            x: index % 3 * AtticArt.pane.w * stage.unit + 6; y: stage.under + Math.floor(index / 3) * AtticArt.pane.h * stage.unit + 6
            width: AtticArt.pane.w * stage.unit - 6; height: AtticArt.pane.h * stage.unit - 6
            Item {
                x: 22; y: 24
                Rectangle { anchors.centerIn: parent; width: pane.answered ? 54 : 34; height: width; radius: width / 2; color: Theme.p.hi; opacity: breath.level * (pane.answered ? 0.22 : 0.12) }
                Rectangle { anchors.centerIn: parent; width: pane.answered ? 30 : 18; height: width; radius: width / 2; color: Theme.p.hi; opacity: breath.level * 0.3 }
                Rectangle { anchors.centerIn: parent; width: pane.answered ? 9 : 6; height: width; color: "#ffdc8a"; opacity: 0.6 + breath.level * 0.4 }
                Item {
                    id: breath; property real level: 1
                    SequentialAnimation on level {
                        running: stage.visible && !Theme.reducedMotion; loops: Animation.Infinite
                        PauseAnimation { duration: 400 + AtticArt.seed(pane.modelData.id) * 2600 }
                        NumberAnimation { to: 0.45; duration: 1700; easing.type: Easing.InOutSine }
                        NumberAnimation { to: 1; duration: 1500; easing.type: Easing.InOutSine }
                    }
                }
            }
            Glow { x: 44; y: 14; width: parent.width - 54; wrapMode: Text.Wrap; maximumLineCount: 5; elide: Text.ElideRight; size: 20; text: pane.modelData.text; color: area.containsMouse ? Theme.p.glow : Theme.p.read; glowing: area.containsMouse }
            Rectangle { x: 38; anchors.bottom: parent.bottom; anchors.bottomMargin: 10; width: since.implicitWidth + 12; height: 18; color: Theme.p.bg; Small { id: since; anchors.centerIn: parent; text: pane.answered ? "an answer waits" : pane.modelData.when; color: pane.answered ? Theme.p.hi : Theme.p.muted } }
            MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: stage.attic.open(pane.modelData) }
        }
    }

    // Unread letters: the page's title is the address, its site the sender, sealed until it is opened.
    Repeater {
        model: stage.corner === "link" ? stage.shown : []
        Rectangle {
            id: letter; required property var modelData; required property int index
            x: index % 3 * 186 + 12; y: stage.under + Math.floor(index / 3) * 168 + 22; width: 168; height: 134; color: mail.containsMouse ? "#ffcf7a" : "#d9a45a"
            Image { width: parent.width; height: 48; smooth: false; source: AtticArt.flap }
            Image { x: (parent.width - width) / 2; y: 30; width: 27; height: 27; smooth: false; source: AtticArt.seal }
            Glow { x: 10; y: 60; width: parent.width - 20; wrapMode: Text.WrapAtWordBoundaryOrAnywhere; maximumLineCount: 3; elide: Text.ElideRight; size: 17; glowing: false; text: stage.attic.called(letter.modelData); color: "#1b0f02" }
            Small { x: 10; width: parent.width - 26 - sent.width; elide: Text.ElideRight; anchors.bottom: parent.bottom; anchors.bottomMargin: 5; font.pixelSize: 10; color: "#5a3208"; text: letter.modelData.site }
            Small { id: sent; anchors { right: parent.right; rightMargin: 9; bottom: parent.bottom; bottomMargin: 5 } font.pixelSize: 10; color: "#5a3208"; text: letter.modelData.when }
            MouseArea { id: mail; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: stage.attic.open(letter.modelData) }
        }
    }

    // Loose keys: a word alone opens something. Each hangs on its hook with a label.
    Repeater {
        model: stage.corner === "word" ? stage.shown : []
        Item {
            id: hook; required property var modelData; required property int index
            x: index % 4 * 141 + 3; y: stage.under + Math.floor(index / 4) * 168 + 24; width: 138; height: 136
            Image { anchors.horizontalCenter: parent.horizontalCenter; width: 45; height: 102; smooth: false; source: AtticArt.keys[Math.floor(AtticArt.seed(hook.modelData.id) * 3)]; opacity: latch.containsMouse ? 1 : 0.88 }
            Rectangle {
                anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: 6; rightMargin: 6 } height: 44; color: latch.containsMouse ? "#ffcf7a" : "#d9a45a"
                Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: 3; width: 5; height: 5; color: "#432609" }
                Glow { x: 6; y: 8; width: parent.width - 12; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; size: 19; glowing: false; color: "#1b0f02"; text: hook.modelData.text }
                Small { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 2 } font.pixelSize: 9; color: "#5a3208"; text: hook.modelData.lead !== "" ? "an answer waits" : hook.modelData.when }
            }
            MouseArea { id: latch; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: stage.attic.open(hook.modelData) }
        }
    }

    // The trunk and the locked box: written notes in two columns.
    Repeater {
        model: ["remark", "private"].includes(stage.corner) && !stage.shut ? stage.shown : []
        Rectangle {
            id: scrap; required property var modelData; required property int index
            readonly property bool dark: stage.corner === "private"
            x: index % 2 * 270 + 20; y: stage.under + Math.floor(index / 2) * 92 + 12; width: 252; height: 80
            color: dark ? (note.containsMouse ? "#6b3c0c" : "#432609") : (note.containsMouse ? "#ffcf7a" : "#c98f45")
            Rectangle { visible: !scrap.dark; width: parent.width; height: 3; color: "#a05a10" }
            Glow { x: 10; y: 8; width: parent.width - 20; wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; size: 19; glowing: false; color: scrap.dark ? "#ffdc8a" : "#1b0f02"; text: scrap.modelData.text }
            Small { x: 10; anchors.bottom: parent.bottom; anchors.bottomMargin: 5; font.pixelSize: 10; color: scrap.dark ? "#c98f3c" : "#5a3208"; text: scrap.modelData.when + (scrap.modelData.lead !== "" ? " · an answer waits" : "") }
            MouseArea { id: note; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: stage.attic.open(scrap.modelData) }
        }
    }
    Column {
        visible: stage.shut && stage.things.length > 0; anchors.horizontalCenter: parent.horizontalCenter; y: stage.under + 34; spacing: 12
        Image { anchors.horizontalCenter: parent.horizontalCenter; width: 180; height: 132; smooth: false; source: AtticArt.lid }
        Glow { anchors.horizontalCenter: parent.horizontalCenter; size: 26; color: Theme.p.hi; text: stage.things.length + (stage.things.length === 1 ? " thing" : " things") + " only you know" }
        Key { anchors.horizontalCenter: parent.horizontalCenter; filled: true; letter: "⏎"; label: "TURN THE KEY"; onPressed: stage.attic.turnKey() }
    }

    // The typewriter: the same as CAUGHT's own field, for whoever is up here already.
    Item {
        visible: stage.corner === "write"; x: 100; y: stage.under + 24; width: 360; height: 190
        Rectangle { x: -22; y: -22; width: parent.width + 44; height: 252 - stage.under; color: "#d9a45a" }
        Small { color: "#6b3c0c"; text: stage.attic.panel.viewData ? stage.attic.panel.viewData.date + " · " + stage.attic.panel.viewData.clock : "" }
        TextInput {
            id: sheet; y: 34; width: parent.width; clip: true; maximumLength: 8000; color: "#1b0f02"; selectionColor: "#a05a10"; font.family: Theme.mono; font.pixelSize: 18; selectByMouse: true
            Keys.onPressed: event => {
                if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) stage.attic.write(text); else if (event.key === Qt.Key_Escape) stage.attic.leaveField(); else if (event.key === Qt.Key_Tab) stage.attic.along(1); else return;
                event.accepted = true;
            }
            onVisibleChanged: if (visible) forceActiveFocus()
            Component.onCompleted: if (visible) forceActiveFocus()
            Text { visible: sheet.text === ""; text: "Just the fragment is enough"; font: sheet.font; color: "#8a5a20" }
        }
        Rectangle { y: 62; width: parent.width; height: 2; color: "#6b3c0c" }
        Item {
            y: 74; width: secret.implicitWidth; height: 20
            Row { id: secret; spacing: 7; Rectangle { width: 13; height: 13; y: 2; color: "transparent"; border.color: "#6b3c0c"; Rectangle { visible: stage.attic.writePrivate; anchors.fill: parent; anchors.margins: 3; color: "#432609" } } Small { text: "private: into the locked box"; font.pixelSize: 12; color: "#432609" } }
            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: stage.attic.writePrivate = !stage.attic.writePrivate }
        }
        Text { y: 110; width: parent.width; wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight; textFormat: Text.PlainText; font.family: Theme.mono; font.pixelSize: 12; color: "#432609"; text: stage.attic.written }
        Connections { target: stage.attic; function onWrittenChanged() { if (stage.attic.written !== "") sheet.text = "" } }
    }
}
