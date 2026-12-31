import QtQuick
import QtQuick.Layouts

// LAB: questions about himself that he answers by trying (docs/features/lab.md). One lies ready; what he found, and what it changed,
// stand behind it. The engine knows the answers and says what came out.
Room {
    id: room
    name: "lab"; door: "LAB"; hotkey: "f"; place: Qt.point(1, 1); fills: true
    badge: lab.test ? "1" : ""
    readonly property var lab: panel.viewData && panel.viewData.lab || ({problem:"", bench:[], found:[], on:[], test:false})
    property string at: "bench"   // "bench", "known", "changed", "do" and "found"
    property string doing: ""     // the experiment under way; it waits for him when he looks elsewhere
    property var given: null      // what the engine gave for it
    property var fresh: null      // a result, until home was read again
    property string shown: ""
    property bool busy: false
    property string forgetting: ""  // DELETE was pressed once
    readonly property var row: lab.found.find(r => r.id === shown) || (fresh && fresh.id === shown ? fresh : null)
    readonly property var next: lab.bench.find(b => b.state === "ready") || null
    readonly property var changed: lab.found.filter(r => r.change && r.change.on)
    readonly property var tabs: [["bench", "THE BENCH", ""], ["known", "WHAT WE KNOW NOW", "k"], ["changed", "WHAT IT CHANGED", "w"]]
    readonly property string headline: lab.test ? "Eight French words ask what you still know." : next ? (lab.found.length ? "The next one lies ready." : "One question about you lies ready. Nobody knows the answer yet, not even you.")
        : lab.bench.some(b => b.state === "planted") ? "The words are planted. Until their day there is nothing to do here." : "All four are open. What they changed, you meet where you work."
    readonly property var sheet: experiment.item
    function enter() { panel.showing = name; if (at !== "do") open("bench") }
    function open(tab) { at = tab; forgetting = ""; fresh = null }
    function ask(args, input, broken, done) {
        if (busy) return;
        busy = true;
        panel.callHome(args, input, broken, r => { busy = false; if (r.ok) done(r); else panel.say(r.error) });
    }
    function begin(id) { panel.showing = name; ask(["lab-begin", id], null, "Couldn't open that. Try again.", r => { panel.focusKeys(); given = r; doing = id; at = "do" }) }
    function press(b) { if (b.state === "done") { at = "found"; shown = b.id } else if (b.state === "ready" || (b.state === "planted" && lab.test)) begin(b.id) }
    function leave() { open("bench"); doing = ""; given = null; panel.focusKeys() }
    function plant(expected) { ask(["lab-plant"], {expected:expected}, "Couldn't save that. Try again.", r => { leave(); panel.say(r.said); panel.refresh() }) }
    function finish(did) {
        ask(["lab-finish", doing], did, "Couldn't save that. It is still here.", r => { leave(); fresh = r.found; shown = r.found.id; at = "found"; panel.refresh() });
    }
    function turn(id, yes) { ask(["lab-change", id, yes ? "yes" : "no"], null, "Couldn't save that. Try again.", r => { panel.say(r.said); panel.refresh() }) }
    function forget(id) {
        if (forgetting !== id) { forgetting = id; return }
        forgetting = "";
        ask(["lab-forget", id], null, "Couldn't delete that. Try again.", r => { panel.say(r.said); panel.refresh() });
    }
    function key(event) {
        const enter = event.key === Qt.Key_Return || event.key === Qt.Key_Enter, tab = event.text === "" ? null : tabs.find(t => t[2] === event.text);
        if (at === "do") { if (event.key === Qt.Key_Escape) leave(); else if (!sheet || !sheet.key(event)) return }
        else if (event.key === Qt.Key_Escape && at !== "bench") open("bench");
        else if (tab) open(tab[0]);
        else if (at === "bench" && enter) { if (lab.test) begin("week"); else if (next) begin(next.id) }
        else if (at === "found" && enter) open("bench");
        else if (at === "found" && row && row.change && row.change.on === null && ["y", "n"].includes(event.text)) turn(row.id, event.text === "y");
        else return;
        event.accepted = true;
    }

    RowLayout {
        visible: room.at !== "do"; spacing: 8
        Repeater { model: room.tabs; Key { required property var modelData; label: modelData[1]; letter: modelData[2]; picked: room.at === modelData[0]; onPressed: room.open(modelData[0]) } }
    }
    Told { visible: room.lab.problem !== ""; text: room.lab.problem }
    ColumnLayout {
        visible: room.at === "bench" && room.lab.problem === "" && room.lab.bench.length > 0; Layout.fillWidth: true; spacing: 12
        Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: room.headline; size: 28; color: Theme.p.hi }
        Item {
            id: bench; Layout.fillWidth: true; implicitHeight: LabArt.tall * 3 + 84
            Image { width: parent.width; height: LabArt.tall * 3; smooth: false; cache: false; source: room.here && room.lab.bench.length ? LabArt.bench(room.lab.bench) : "" }
            Repeater {
                model: room.lab.bench
                Item {
                    id: glass; required property var modelData; required property int index
                    readonly property bool opens: modelData.state === "done" || modelData.state === "ready" || room.lab.test && modelData.state === "planted"
                    width: bench.width / 4 - 12; height: bench.height; x: LabArt.places[index] / LabArt.wide * bench.width - width / 2
                    Column {
                        y: LabArt.tall * 3 + 8; width: parent.width; spacing: 4
                        Glow { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; text: glass.modelData.ask; size: 20; glowing: glass.modelData.state === "ready"; color: glass.opens && (glassMouse.containsMouse || glass.modelData.state === "ready") ? Theme.p.hi : Theme.p.text }
                        Small { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: (glass.modelData.state === "done" ? "✓ " : "") + glass.modelData.side }
                    }
                    MouseArea { id: glassMouse; anchors.fill: parent; enabled: glass.opens; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { room.panel.focusKeys(); room.press(glass.modelData) } }
                }
            }
        }
        Key { visible: room.lab.test || room.next !== null; Layout.alignment: Qt.AlignHCenter; big: true; filled: true; letter: "↵"; label: room.lab.test ? "ANSWER THEM" : "LIFT THE GLASS"; onPressed: room.begin(room.lab.test ? "week" : room.next.id) }
    }
    RowLayout {
        visible: room.at === "do" || room.at === "found"; Layout.fillWidth: true
        Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; size: 30; color: Theme.p.hi; text: { const b = room.lab.bench.find(b => b.id === (room.at === "do" ? room.doing : room.shown)); return b ? b.ask : "" } }
        Quiet { visible: room.at === "do"; letter: "Esc"; label: "leave it"; onPressed: room.leave() }
    }
    Loader {
        id: experiment
        active: room.doing !== "" && !!room.given; visible: active && room.at === "do"; Layout.fillWidth: true
        sourceComponent: ({rule:ruleView, sure:sureView, week:weekView, bike:bikeView})[room.doing] || null
        Component { id: ruleView; LabRule { lab: room } }
        Component { id: sureView; LabSure { lab: room } }
        Component { id: weekView; LabWeek { lab: room } }
        Component { id: bikeView; LabBike { lab: room } }
    }
    Loader { active: room.at === "found" && !!room.row; visible: active; Layout.fillWidth: true; sourceComponent: Component { LabFound { lab: room; row: room.row || room.fresh } } }
    Repeater {
        model: room.at === "known" ? room.lab.found : []
        RowLayout {
            id: fact; required property var modelData; Layout.fillWidth: true; spacing: 14
            ColumnLayout {
                Layout.fillWidth: true; spacing: 4
                Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: fact.modelData.line; size: 24; color: Theme.p.hi }
                Small { text: "TRIED ONCE · " + Days.dayMonth(fact.modelData.day).toUpperCase() + " · " + fact.modelData.ask }
            }
            Key { label: "LOOK"; onPressed: { room.shown = fact.modelData.id; room.at = "found" } }
            Quiet { label: room.forgetting === fact.modelData.id ? "really delete it, and what it changed?" : "delete"; onPressed: room.forget(fact.modelData.id) }
        }
    }
    Repeater {
        model: room.at === "changed" ? room.changed : []
        RowLayout {
            id: effect; required property var modelData; Layout.fillWidth: true; spacing: 14
            ColumnLayout {
                Layout.fillWidth: true; spacing: 5
                RowLayout { spacing: 12; Glow { text: effect.modelData.change.title; size: 24; color: Theme.p.hi } Small { text: effect.modelData.change.where } }
                Told { text: effect.modelData.change.what }
                Small { Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; text: "Because: " + effect.modelData.line }
                Small { visible: effect.modelData.change.helps !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 12; color: Theme.p.read; text: "Does it help? " + effect.modelData.change.helps }
            }
            Quiet { label: "switch off"; onPressed: room.turn(effect.modelData.id, false) }
        }
    }
    Told {
        visible: text !== ""
        text: room.at === "known" ? (room.lab.found.length ? "Only what you tried yourself. One try is a first hint, not a trait." : "Nothing yet. It begins with the one that lies ready on the bench.")
            : room.at === "changed" ? (room.changed.length ? "Each follows from something you tried. When the result goes, the change goes too." : "Nothing is different yet. Each experiment ends with one thing it could change, and you say yes or no.") : ""
    }
    Item { Layout.fillHeight: true }
    RowLayout { visible: room.at === "found"; Key { label: "BACK TO THE BENCH"; letter: "↵"; onPressed: room.open("bench") } }
}
