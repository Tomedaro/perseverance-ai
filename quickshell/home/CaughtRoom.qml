import QtQuick
import QtQuick.Layouts

// CAUGHT: what crossed his mind, and every open task that is not in today. Here he decides what becomes of them. One list
// for the keys, thoughts first.
Room {
    id: view
    name: "caught"; door: "CAUGHT"; hotkey: "c"; place: Qt.point(-1, 0); learns: true
    badge: thoughts.fresh > 0 ? thoughts.fresh : ""
    readonly property bool idle: thoughts.idle
    readonly property var entries: thoughts.rows.map(r => ({kind:"caught", row:r})).concat(loose.visible ? loose.rows.map(r => ({kind:"task", row:r})) : [])
    property int selection: 0
    property bool more: false    // the selected task shows what is needed now and then
    readonly property var selected: entries[Math.min(selection, entries.length - 1)] || null
    function select(id) { go(entries.findIndex(e => e.row.id === id)) }
    function go(index) { let next = Math.max(0, Math.min(entries.length - 1, index)); if (next !== selection) more = false; selection = next }
    function isSelected(id) { return !!selected && selected.row.id === id }
    function enter() { panel.showing = name; selection = 0; more = false }
    function reset() { thoughts.reset(); loose.reset(); selection = 0; more = false }
    function fold() { thoughts.opened = "" }
    function read() { thoughts.read() }
    function key(event) {
        if (thoughts.key(event)) { event.accepted = true; return }
        let s = selected;
        if (event.key === Qt.Key_Down || event.key === Qt.Key_Up) go(selection + (event.key === Qt.Key_Down ? 1 : -1));
        else if (s && (event.key === Qt.Key_Return || event.key === Qt.Key_Enter)) { if (s.kind === "caught") thoughts.toggle(s.row); else panel.action("start", s.row) }
        else if (event.text === "c") line.start();
        else if (s && s.kind === "task" && event.text === "m") more = !more;
        else if (!s || s.kind !== "task" || !panel.taskKey(event.text, s.row)) return;
        event.accepted = true;
    }
    CatchLine {
        id: line
        Layout.fillWidth: true; onLeave: view.panel.focusKeys()
        onCaught: text => thoughts.add(text, line)
        onTask: text => { if (text.trim() !== "") view.panel.tell(["add"], {text:text}, r => { if (r.ok) line.stored(text) }) }
    }
    Loader { active: view.here && view.panel.shown && view.panel.learning !== null; visible: active; Layout.fillWidth: true; sourceComponent: Component { Choice { panel: view.panel } } }
    RowLayout {
        Layout.fillWidth: true; spacing: 22
        CaughtSection { id: thoughts; panel: view.panel; list: view; Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignTop }
        // A thought that is open gets the whole room.
        Rectangle { visible: loose.visible; Layout.fillHeight: true; implicitWidth: 1; color: Theme.p.border }
        LooseSection { id: loose; visible: thoughts.opened === ""; panel: view.panel; list: view; Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.alignment: Qt.AlignTop }
    }
}
