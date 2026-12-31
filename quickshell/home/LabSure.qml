import QtQuick
import QtQuick.Layouts

// When you are 90% sure, are you right? Eight ranges (docs/features/lab.md). The engine keeps the answers.
ColumnLayout {
    id: sure
    required property var lab  // LabRoom.qml
    property int expected: -1
    property int at: -1        // the question; -1 = before the first
    property var ranges: []
    readonly property var question: lab.given.questions[Math.max(0, at)]
    readonly property bool last: at === lab.given.questions.length - 1
    readonly property var range: [number(low.text), number(high.text)]
    readonly property bool ready: range.every(n => n >= 0) && range[0] <= range[1]
    // Whole numbers, also written as 384 400 or 384.400; -1 = not one.
    function number(text) { const t = text.trim(); return /^(\d{1,15}|\d{1,3}([ .,’'\u00a0\u202f]\d{3}){1,4})$/.test(t) ? Number(t.replace(/\D/g, "")) : -1 }
    function begin() { if (expected >= 0) { at = 0; low.start() } }
    function next() {
        if (!ready || lab.busy) return;
        const all = ranges.concat([range]);
        if (last) { lab.finish({expected:expected, ranges:all}); return }
        ranges = all; low.text = high.text = ""; at++; low.start();
    }
    function key(event) {
        if (at < 0 && numbers.key(event)) return true;
        if (event.key !== Qt.Key_Return && event.key !== Qt.Key_Enter) return false;
        if (at < 0) begin(); else if (ready) next(); else low.start();
        return true;
    }
    spacing: 12
    ColumnLayout {
        visible: sure.at < 0; Layout.fillWidth: true; spacing: 12
        Told { text: "Eight questions you will not know exactly. For each you give a lowest and a highest number, so wide that you are 90% sure the truth lies between them. Very wide is allowed. Nothing to look up." }
        Glow { Layout.topMargin: 8; text: "Before you begin: in how many of the 8 will the truth lie between?"; size: 24; color: Theme.p.hi }
        LabScale { id: numbers; value: sure.expected; onChosen: n => sure.expected = n }
        Key { visible: sure.expected >= 0; Layout.topMargin: 6; big: true; filled: true; letter: "↵"; label: "SEAL IT, AND BEGIN"; onPressed: sure.begin() }
    }
    ColumnLayout {
        visible: sure.at >= 0; Layout.fillWidth: true; spacing: 12
        Small { text: (sure.at + 1) + " OF " + sure.lab.given.questions.length }
        Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: sure.question.ask; size: 32; color: Theme.p.hi }
        RowLayout {
            Layout.topMargin: 6; spacing: 10
            Small { text: "SURELY NOT BELOW" }
            CardField { id: low; eager: false; large: true; maximumLength: 20; Layout.preferredWidth: 150; onEntered: high.start(); onTabbed: high.start(); onLeave: sure.lab.panel.focusKeys() }
            Small { text: "SURELY NOT ABOVE" }
            CardField { id: high; eager: false; large: true; maximumLength: 20; Layout.preferredWidth: 150; onEntered: sure.next(); onTabbed: low.start(); onLeave: sure.lab.panel.focusKeys() }
            Small { font.pixelSize: 13; text: sure.question.unit }
        }
        Small { visible: text !== ""; color: Theme.p.read; text: low.text.trim() === "" || high.text.trim() === "" || sure.ready ? "" : sure.range.some(n => n < 0) ? "Whole numbers only." : "The first number is the lower one." }
        Key { visible: sure.ready; filled: true; label: sure.last ? "BREAK THE SEAL" : "NEXT"; letter: "↵"; onPressed: sure.next() }
    }
}
