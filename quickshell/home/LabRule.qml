import QtQuick
import QtQuick.Layouts

// How do you test an idea you like? He looks for a rule behind three numbers (docs/features/lab.md). The engine knows the rule.
ColumnLayout {
    id: rule
    required property var lab  // LabRoom.qml
    property int stage: 0      // before it, trying, saying the rule, what it would allow
    property var expected: null
    property var tries: []     // {numbers, shown, expected, follows}, the newest first
    property var says: lab.given.checks.map(() => null)
    readonly property var typed: [a, b, c].map(field => field.text.trim())
    readonly property bool whole: typed.every(text => text !== "")
    readonly property bool judged: says.every(one => one !== null)
    function begin() { if (expected !== null) { stage = 1; a.start() } }
    function attempt(follows) {
        if (!whole || lab.busy) return;
        lab.ask(["lab-try"], {numbers:typed}, "Couldn't check that. Try again.", r => {
            tries = [{numbers:r.numbers, shown:r.shown, expected:follows, follows:r.follows}].concat(tries);
            a.text = b.text = c.text = ""; a.start();
        });
    }
    function name() { if (words.text.trim().length > 2) { stage = 3; lab.panel.focusKeys() } }
    function answer(i, yes) { says = says.map((one, k) => k === i ? yes : one) }
    function done() { if (judged) lab.finish({expected:expected, tries:tries.slice().reverse(), rule:words.text, says:says}) }
    function key(event) {
        const enter = event.key === Qt.Key_Return || event.key === Qt.Key_Enter, yes = event.text === "y", no = event.text === "n";
        if (stage === 0 && (yes || no)) expected = yes;
        else if (stage === 0 && enter) begin();
        else if (stage === 1 && (yes || no) && whole) attempt(yes);
        else if (stage === 1 && enter) a.start();
        else if (stage === 2 && enter) name();
        else if (stage === 3 && (yes || no) && !judged) answer(says.indexOf(null), yes);
        else if (stage === 3 && enter) done();
        else return false;
        return true;
    }
    spacing: 12
    Told { visible: rule.stage === 0; text: "You get three numbers that follow a rule. You find the rule: you name three numbers of your own, as often as you like, and hear whether they follow it. When you are sure, you say what the rule is. There is no trick in it." }
    RowLayout { visible: rule.stage < 2; spacing: 16; Glow { text: rule.lab.given.shown.join("   "); size: 34; color: Theme.p.hi } Small { text: "FOLLOWS THE RULE" } }
    ColumnLayout {
        visible: rule.stage === 0; spacing: 12; Layout.topMargin: 8
        Glow { text: "Before you begin: will you have it at the first go?"; size: 24; color: Theme.p.hi }
        RowLayout { spacing: 8; Key { label: "YES"; letter: "y"; picked: rule.expected === true; onPressed: rule.expected = true } Key { label: "NO"; letter: "n"; picked: rule.expected === false; onPressed: rule.expected = false } }
        Key { visible: rule.expected !== null; big: true; filled: true; letter: "↵"; label: "SEAL IT, AND BEGIN"; onPressed: rule.begin() }
    }
    ColumnLayout {
        visible: rule.stage === 1; Layout.fillWidth: true; spacing: 12
        Told { text: "Three numbers of your own. Before you hear it, say what you expect." }
        RowLayout {
            spacing: 8
            CardField { id: a; eager: false; large: true; maximumLength: 12; Layout.preferredWidth: 110; onEntered: b.start(); onTabbed: b.start(); onLeave: rule.lab.panel.focusKeys() }
            CardField { id: b; eager: false; large: true; maximumLength: 12; Layout.preferredWidth: 110; onEntered: c.start(); onTabbed: c.start(); onLeave: rule.lab.panel.focusKeys() }
            CardField { id: c; eager: false; large: true; maximumLength: 12; Layout.preferredWidth: 110; onEntered: rule.lab.panel.focusKeys(); onTabbed: a.start(); onLeave: rule.lab.panel.focusKeys() }
            Key { visible: rule.whole; filled: true; label: "I THINK IT FOLLOWS"; letter: "y"; onPressed: rule.attempt(true) }
            Key { visible: rule.whole; filled: true; label: "I THINK IT DOESN’T"; letter: "n"; onPressed: rule.attempt(false) }
        }
        GridLayout {
            Layout.fillWidth: true; columns: 3; columnSpacing: 12; rowSpacing: 6
            Repeater {
                model: rule.tries.slice(0, 18)
                Rectangle {
                    id: one; required property var modelData
                    Layout.fillWidth: true; Layout.preferredWidth: 1; implicitHeight: 34; color: "transparent"; border.color: modelData.follows ? Theme.p.control : Theme.p.border
                    RowLayout {
                        anchors { fill: parent; leftMargin: 10; rightMargin: 10 }
                        Glow { Layout.fillWidth: true; elide: Text.ElideRight; text: one.modelData.shown; size: 21; glowing: one.modelData.follows; color: one.modelData.follows ? Theme.p.hi : Theme.p.text }
                        Small { text: (one.modelData.follows ? "✓ follows" : "✗ does not") + (one.modelData.follows === one.modelData.expected ? "" : " · a surprise") }
                    }
                }
            }
        }
        Key { visible: rule.tries.length > 0; label: "I KNOW THE RULE"; onPressed: { rule.stage = 2; words.resume() } }
    }
    ColumnLayout {
        visible: rule.stage === 2; Layout.fillWidth: true; spacing: 12
        Glow { text: "The rule is:"; size: 30; color: Theme.p.hi }
        CardField { id: words; eager: false; large: true; maximumLength: 200; Layout.fillWidth: true; hint: "In your own words"; onEntered: rule.name(); onLeave: rule.lab.panel.focusKeys() }
        RowLayout { spacing: 8; Key { visible: words.text.trim().length > 2; filled: true; label: "THAT IS IT"; letter: "↵"; onPressed: rule.name() } Key { label: "I WANT TO TRY MORE"; onPressed: { rule.stage = 1; a.start() } } }
    }
    ColumnLayout {
        visible: rule.stage === 3; Layout.fillWidth: true; spacing: 9
        Line { text: words.text }
        Glow { text: "By your rule, would these follow it?"; size: 24; color: Theme.p.hi }
        Repeater {
            model: rule.lab.given.checks
            RowLayout {
                id: check; required property var modelData; required property int index; spacing: 8
                Glow { Layout.preferredWidth: 190; text: check.modelData.join("   "); size: 24 }
                Key { label: "YES"; picked: rule.says[check.index] === true; onPressed: rule.answer(check.index, true) }
                Key { label: "NO"; picked: rule.says[check.index] === false; onPressed: rule.answer(check.index, false) }
            }
        }
        Key { visible: rule.judged; Layout.topMargin: 6; big: true; filled: true; letter: "↵"; label: "BREAK THE SEAL"; onPressed: rule.done() }
    }
}
