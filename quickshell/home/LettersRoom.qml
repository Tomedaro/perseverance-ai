import QtQuick
import QtQuick.Layouts

// LETTERS: what he expects, sealed until its day (docs/features/letters.md). On that day the letter lies on NOW (LetterCard.qml).
Room {
    id: view
    name: "letters"; door: "LETTERS"; hotkey: "i"; place: Qt.point(-1, 1); fills: true
    readonly property var letters: panel.viewData && panel.viewData.letters || ({sure:[], days:[], due:[], sealed:[], problem:""})
    property int sure: -1        // the seal he chose; -1 = none yet
    property string chosen: ""   // the day he chose; "" = in a week
    readonly property string day: chosen || (letters.days.length ? letters.days[1][1] : "")
    property var last: null      // the letter that was sealed just now
    property var turned: null    // the opened letters, read only when he asks for them
    property int pile: 0
    property bool busy: false
    property bool doubting: false  // asked once before the largest seal, when he wanted that in the lab: what could come between?
    readonly property bool asksFirst: sure === 3 && !!panel.viewData && !!panel.viewData.lab && panel.viewData.lab.on.includes("sure")
    onSureChanged: doubting = false
    readonly property bool ready: field.text.trim() !== "" && sure >= 0 && day !== ""
    readonly property var shelf: letters.sealed.slice(0, LetterArt.most)
    function enter() { panel.showing = name; last = null; turned = null }
    function another() { last = null; field.start() }
    function seal() {
        if (!ready || busy) return;
        if (asksFirst && !doubting) { doubting = true; between.resume(); return }
        busy = true;
        panel.callHome(["letter-seal"], {text:field.text, sure:sure, day:day, between:asksFirst ? between.text : ""}, "Couldn't seal that. It is still here.", r => {
            busy = false; panel.focusKeys();
            if (!r.ok) { panel.say(r.error); return }
            last = r; field.text = ""; between.text = ""; sure = -1; chosen = ""; panel.refresh();
        });
    }
    function unseal() {
        panel.callHome(["letter-undo"], null, "Couldn't take that back.", r => {
            if (!r.ok) { panel.say(r.error); return }
            last = null; if (r.letter) { field.text = r.letter.text; between.text = r.letter.between || ""; sure = r.letter.sure; chosen = r.letter.day }
            panel.refresh();
        });
    }
    function look() {
        if (turned) { turned = null; return }
        panel.callHome(["letters"], null, "Couldn't read your letters.", r => { if (r.ok) { pile = r.first; turned = r } else panel.say(r.error) });
    }
    function later(days) { const next = Days.before(day, -days); if (letters.days.length && next >= letters.days[0][1]) chosen = next }
    function key(event) {
        const t = event.text, enter = event.key === Qt.Key_Return || event.key === Qt.Key_Enter, place = "1234".indexOf(t), when = "twm".indexOf(t);
        if (t === "o") look();
        else if (turned) { if (event.key === Qt.Key_Escape) turned = null; else if (t !== "" && place >= 0) pile = place; else return }
        else if (last) { if (enter || t === "i") another(); else if (t === "u") unseal(); else return }
        else if (enter) { if (ready) seal(); else field.start() }
        else if (t === "i") field.start();
        else if (t !== "" && place >= 0) sure = place;
        else if (t !== "" && when >= 0 && letters.days.length) chosen = letters.days[when][1];
        else if (t === "+" || t === "-") later(t === "+" ? 1 : -1);
        else return;
        event.accepted = true;
    }

    Told { visible: view.letters.problem !== ""; text: view.letters.problem }
    Rectangle {
        visible: !view.last && !view.turned; Layout.fillWidth: true; implicitHeight: sheet.implicitHeight + 36; radius: 2; color: Theme.p.surface; border.color: Theme.p.control
        ColumnLayout {
            id: sheet; x: 22; y: 16; width: parent.width - 44; spacing: 6
            Glow { text: "I expect that…"; size: 22; color: Theme.p.hi }
            CardField { id: field; Layout.fillWidth: true; eager: false; large: true; maximumLength: 200; hint: "the dentist costs less than 100 €"; onEntered: { if (view.ready) view.seal(); else view.panel.focusKeys() } onLeave: view.panel.focusKeys() }
            RowLayout {
                Layout.topMargin: 12; spacing: 6
                Repeater {
                    model: view.letters.sure
                    Rectangle {
                        id: wax; required property string modelData; required property int index
                        readonly property bool on: view.sure === index
                        implicitWidth: 118; implicitHeight: 106; radius: 2; color: waxMouse.containsMouse ? Theme.p.selected : "transparent"; border.color: on ? Theme.p.line : "transparent"
                        Image { anchors.horizontalCenter: parent.horizontalCenter; y: 4; width: 75; height: 75; smooth: false; source: LetterArt.seals[wax.index][wax.on ? 1 : 0] }
                        Row { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 6 } spacing: 7
                            Small { font.pixelSize: 13; text: wax.modelData; color: wax.on ? Theme.p.hi : Theme.p.muted } Small { anchors.verticalCenter: parent.verticalCenter; text: wax.index + 1; opacity: 0.65 } }
                        MouseArea { id: waxMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { view.panel.focusKeys(); view.sure = wax.index } }
                    }
                }
                Item { Layout.fillWidth: true }
                Rectangle {  // the postmark: the day it is opened
                    visible: view.day !== ""; Layout.rightMargin: 14; implicitWidth: 104; implicitHeight: 104; radius: 52; rotation: -7; color: "transparent"; border { width: 2; color: Theme.p.text }
                    Column {
                        anchors.centerIn: parent; spacing: -4
                        Repeater { model: view.day === "" ? [] : Days.dayMonth(view.day).toUpperCase().split(" "); Glow { required property string modelData; anchors.horizontalCenter: parent.horizontalCenter; text: modelData; size: 22; glowing: false } }
                    }
                }
            }
            RowLayout {
                Layout.topMargin: 10; spacing: 8
                Small { text: "OPEN IT" }
                Repeater { model: view.letters.days; Key { required property var modelData; required property int index; label: modelData[0]; letter: "twm"[index]; picked: view.day === modelData[1]; onPressed: view.chosen = modelData[1] } }
                Key { label: "A DAY EARLIER"; letter: "-"; onPressed: view.later(-1) }
                Key { label: "A DAY LATER"; letter: "+"; onPressed: view.later(1) }
            }
        }
    }
    ColumnLayout {
        visible: view.doubting && !view.last && !view.turned; Layout.fillWidth: true; spacing: 6
        Glow { text: "What could come between?"; size: 22; color: Theme.p.hi }
        CardField { id: between; Layout.fillWidth: true; eager: false; maximumLength: 200; hint: "You may leave it empty"; onEntered: view.seal(); onLeave: view.panel.focusKeys() }
    }
    RowLayout {
        visible: !view.last && !view.turned; Layout.preferredHeight: 48; spacing: 14
        Key { visible: view.ready; big: true; filled: true; letter: "↵"; label: "SEAL IT"; onPressed: view.seal() }
        Small { visible: !view.ready; text: field.text.trim() === "" ? "Write it (↵), and choose a seal. Until its day you will not see it." : "How sure are you? Choose a seal." }
    }
    ColumnLayout {
        visible: !!view.last; Layout.fillWidth: true; Layout.topMargin: 6; spacing: 14
        Image { Layout.alignment: Qt.AlignHCenter; Layout.preferredWidth: 312; Layout.preferredHeight: 204; smooth: false; source: view.last ? LetterArt.sealed(102, 66, view.last.size) : "" }
        Glow { Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter; text: view.last ? view.last.said : ""; size: 30; color: Theme.p.hi }
        RowLayout { Layout.alignment: Qt.AlignHCenter; spacing: 8; Key { label: "WRITE ANOTHER"; letter: "↵"; onPressed: view.another() } Key { label: "UNDO"; letter: "u"; onPressed: view.unseal() } }
    }

    // How they turned out: only when he asks, one sentence for each word, no total.
    ColumnLayout {
        id: after
        readonly property var piles: view.turned ? view.turned.piles : []
        readonly property var pile: piles[view.pile] || ({said:"", near:"", letters:[]})
        visible: !!view.turned; Layout.fillWidth: true; spacing: 6
        Item {
            id: row; Layout.fillWidth: true; implicitHeight: 58 * 3 + 30
            Image { width: parent.width; height: 58 * 3; smooth: false; cache: false; source: after.piles.length ? LetterArt.piles(after.piles, view.pile) : "" }
            Repeater {
                model: after.piles
                Item {
                    id: word; required property var modelData; required property int index
                    x: LetterArt.places[index] / LetterArt.wide * row.width - width / 2; width: row.width / 4 - 8; height: row.height
                    Glow { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom } text: word.modelData.word; size: 22; glowing: view.pile === word.index; color: view.pile === word.index || wordMouse.containsMouse ? Theme.p.hi : Theme.p.muted }
                    MouseArea { id: wordMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { view.panel.focusKeys(); view.pile = word.index } }
                }
            }
        }
        Small { text: "STANDING: IT CAME TRUE. LYING: IT DIDN’T." }
        Glow { Layout.topMargin: 12; Layout.fillWidth: true; wrapMode: Text.Wrap; text: after.pile.said; size: 32; color: Theme.p.hi }
        Glow { visible: text !== ""; text: after.pile.near; size: 22; color: Theme.p.hi }
        Item { implicitHeight: 6 }
        Repeater {
            model: after.pile.letters
            RowLayout {
                id: old; required property var modelData; Layout.fillWidth: true; spacing: 14
                Told { text: old.modelData.text; wrapMode: Text.NoWrap; elide: Text.ElideRight }
                Small { font.pixelSize: 13; text: old.modelData.yes ? "it happened" : "it didn’t" }
                Small { Layout.preferredWidth: 90; horizontalAlignment: Text.AlignRight; text: Days.dayMonth(old.modelData.day) }
            }
        }
    }
    Item { Layout.fillHeight: true }
    Item {
        id: board
        visible: !view.turned && view.shelf.length > 0; Layout.fillWidth: true; implicitHeight: 31 * 3 + 22
        Image { width: parent.width; height: 31 * 3; smooth: false; cache: false; source: view.here && view.shelf.length ? LetterArt.shelf(view.shelf.map(l => l.size)) : "" }
        Repeater {
            model: view.shelf
            Small { required property var modelData; required property int index; y: 31 * 3 + 6; x: LetterArt.along(view.shelf.length)[index] / LetterArt.wide * board.width - width / 2; text: Days.dayMonth(modelData.day) }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        Quiet { letter: "o"; label: view.turned ? "back to writing" : "how they turned out"; onPressed: view.look() }
        Item { Layout.fillWidth: true }
        Small { visible: !view.turned && view.letters.sealed.length > view.shelf.length; text: "and " + (view.letters.sealed.length - view.shelf.length) + " more, for later days" }
    }
}
