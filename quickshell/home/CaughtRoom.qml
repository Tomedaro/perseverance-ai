import QtQuick
import QtQuick.Layouts

// CAUGHT: what crossed his mind, and what becomes of it (docs/features/catch.md).
Room {
    id: view
    name: "caught"; door: "CAUGHT"; hotkey: "c"; place: Qt.point(-1, 0)
    badge: thoughts.fresh > 0 ? thoughts.fresh : ""
    readonly property bool idle: thoughts.idle
    readonly property var entries: thoughts.rows.map(r => ({kind:"caught", row:r}))
    property int selection: 0
    readonly property var selected: entries[Math.min(selection, entries.length - 1)] || null
    function select(id) { go(entries.findIndex(e => e.row.id === id)) }
    function go(index) { selection = Math.max(0, Math.min(entries.length - 1, index)) }
    function isSelected(id) { return !!selected && selected.row.id === id }
    function enter() { panel.showing = name; selection = 0 }
    function write() { enter(); line.start() }
    function reset() { thoughts.reset(); selection = 0 }
    function fold() { thoughts.opened = "" }
    function read() { thoughts.read() }
    function key(event) {
        if (thoughts.key(event)) { event.accepted = true; return }
        let s = selected;
        if (event.key === Qt.Key_Down || event.key === Qt.Key_Up) go(selection + (event.key === Qt.Key_Down ? 1 : -1));
        else if (s && (event.key === Qt.Key_Return || event.key === Qt.Key_Enter)) thoughts.toggle(s.row);
        else if (event.text === "c") line.start();
        else return;
        event.accepted = true;
    }
    CatchLine {
        id: line
        Layout.fillWidth: true; onLeave: view.panel.focusKeys()
        onCaught: text => thoughts.add(text, line)
        onTask: text => { if (text.trim() !== "") view.panel.tell(["add"], {text:text}, r => { if (r.ok) line.stored(text) }) }
    }
    CaughtSection { id: thoughts; panel: view.panel; list: view; Layout.fillWidth: true }
}
