import QtQuick
import QtQuick.Layouts

// Do you know how a bicycle works? He says how well, draws one, and judges it himself (docs/features/lab.md). The drawing is not kept.
ColumnLayout {
    id: bike
    required property var lab  // LabRoom.qml
    property int stage: 0      // before it, drawing, judging
    property int expected: -1
    property int after: -1
    property var judged: lab.given.parts.map(() => null)
    readonly property bool ready: after > 0 && judged.every(one => one !== null)
    function begin() { if (expected > 0) stage = 1 }
    function drawn() { if (paper.strokes.length) stage = 2 }
    function done() { if (ready) lab.finish({expected:expected, after:after, judged:judged}) }
    function judge(i, fine) { judged = judged.map((one, k) => k === i ? fine : one) }
    function key(event) {
        if (stage === 0 && before.key(event) || stage === 2 && now.key(event)) return true;
        if (stage === 1 && event.key === Qt.Key_Backspace) { paper.less(); return true }
        if (event.key !== Qt.Key_Return && event.key !== Qt.Key_Enter) return false;
        if (stage === 0) begin(); else if (stage === 1) drawn(); else done();
        return true;
    }
    spacing: 11
    ColumnLayout {
        visible: bike.stage === 0; Layout.fillWidth: true; spacing: 12
        Told { text: "You have seen thousands of them." }
        Glow { text: "How well do you understand how a bicycle works?"; size: 24; color: Theme.p.hi }
        LabScale { id: before; from: 1; to: 7; low: "HARDLY"; high: "THOROUGHLY"; value: bike.expected; onChosen: n => bike.expected = n }
        Key { visible: bike.expected > 0; Layout.topMargin: 6; big: true; filled: true; letter: "↵"; label: "SEAL IT, AND BEGIN"; onPressed: bike.begin() }
    }
    Told { visible: bike.stage > 0; text: bike.stage === 1 ? "Draw what is missing: the frame, the pedals, the chain. It need not be pretty." : "The bright one is a real bicycle. Judge your own, honestly:" }
    LabBicycle { id: paper; visible: bike.stage > 0; real: bike.stage === 2; Layout.fillWidth: true; Layout.preferredHeight: width * 300 / 820 * (real ? 0.74 : 1) }
    RowLayout {
        visible: bike.stage === 1 && paper.strokes.length > 0; spacing: 12
        Key { filled: true; label: "IT IS DRAWN"; letter: "↵"; onPressed: bike.drawn() }
        Quiet { letter: "⌫"; label: "last line away"; onPressed: paper.less() }
    }
    ColumnLayout {
        visible: bike.stage === 2; Layout.fillWidth: true; spacing: 7
        Repeater {
            model: bike.lab.given.parts
            RowLayout {
                id: part; required property string modelData; required property int index; Layout.fillWidth: true; spacing: 8
                Told { text: part.modelData }
                Key { label: "MINE TOO"; picked: bike.judged[part.index] === true; onPressed: bike.judge(part.index, true) }
                Key { label: "NOT QUITE"; picked: bike.judged[part.index] === false; onPressed: bike.judge(part.index, false) }
            }
        }
        Glow { Layout.topMargin: 4; text: "And now: how well do you understand it?"; size: 24; color: Theme.p.hi }
        LabScale { id: now; from: 1; to: 7; low: "HARDLY"; high: "THOROUGHLY"; value: bike.after; onChosen: n => bike.after = n }
        Key { visible: bike.ready; filled: true; label: "BREAK THE SEAL"; letter: "↵"; onPressed: bike.done() }
    }
}
