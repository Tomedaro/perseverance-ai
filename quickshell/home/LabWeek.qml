import QtQuick
import QtQuick.Layouts

// How much of it is left in a week? Eight words, read once; in a week they ask back (docs/features/lab.md).
ColumnLayout {
    id: week
    required property var lab  // LabRoom.qml
    readonly property bool test: lab.given.test
    readonly property var words: lab.given.words
    property bool gone: false  // he has read them
    property int expected: -1
    property var answers: []
    readonly property bool last: answers.length === words.length - 1
    Component.onCompleted: if (test) typed.start()
    function read() { gone = true }
    function seal() { if (expected >= 0) lab.plant(expected) }
    function next() {
        if (lab.busy) return;
        const all = answers.concat([typed.text]);
        if (last) { lab.finish({answers:all}); return }
        answers = all; typed.text = ""; typed.start();
    }
    function key(event) {
        if (!test && gone && numbers.key(event)) return true;
        if (event.key !== Qt.Key_Return && event.key !== Qt.Key_Enter) return false;
        if (test) typed.resume(); else if (!gone) read(); else seal();
        return true;
    }
    spacing: 12
    ColumnLayout {
        visible: !week.test && !week.gone; Layout.fillWidth: true; spacing: 12
        Told { text: "Eight French words for offices and phone calls. Read them once in peace, as you usually would. Then they go away." }
        GridLayout {
            Layout.fillWidth: true; columns: 2; columnSpacing: 30; rowSpacing: 10
            Repeater { model: week.gone || week.test ? [] : week.words; ColumnLayout { id: pair; required property var modelData; Layout.fillWidth: true; Layout.preferredWidth: 1; spacing: 1; Glow { text: pair.modelData.say; size: 26; color: Theme.p.hi } Small { font.pixelSize: 12; text: pair.modelData.hint } } }
        }
        Key { Layout.topMargin: 6; filled: true; label: "I HAVE READ THEM"; letter: "↵"; onPressed: week.read() }
    }
    ColumnLayout {
        visible: !week.test && week.gone; Layout.fillWidth: true; spacing: 12
        Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "How many of the 8 will you still know on " + week.lab.given.day + "?"; size: 30; color: Theme.p.hi }
        Told { text: "Without looking at them again, from English into French." }
        LabScale { id: numbers; value: week.expected; onChosen: n => week.expected = n }
        Key { visible: week.expected >= 0; Layout.topMargin: 6; big: true; filled: true; letter: "↵"; label: "SEAL IT"; onPressed: week.seal() }
    }
    ColumnLayout {
        visible: week.test; Layout.fillWidth: true; spacing: 12
        Small { text: (week.answers.length + 1) + " OF " + week.words.length }
        Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: week.words[week.answers.length].hint; size: 32; color: Theme.p.hi }
        CardField { id: typed; eager: false; large: true; maximumLength: 80; Layout.fillWidth: true; hint: "In French"; onEntered: week.next(); onLeave: week.lab.panel.focusKeys() }
        RowLayout { spacing: 12; Key { filled: true; label: week.last ? "BREAK THE SEAL" : "NEXT"; letter: "↵"; onPressed: week.next() } Small { text: "Empty is allowed. Accents don’t count." } }
    }
}
