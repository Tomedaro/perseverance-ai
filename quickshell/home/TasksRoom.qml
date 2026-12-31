import QtQuick
import QtQuick.Layouts

// TASKS: every open task in one list (docs/features/tasks.md). A tick puts one on the day; each press is written at once and
// can be undone. From late in the evening on, the day is tomorrow.
Room {
    id: view
    name: "tasks"; door: "TASKS"; hotkey: "p"; place: Qt.point(1, 0); learns: true; spacing: 9
    readonly property int first: 15       // loose ends shown before "more"
    property bool all: false
    property bool aheadShown: false
    property bool more: false             // the selected task shows what is needed now and then
    property string picked: ""
    property int at: 0                    // where it stood: when it leaves the list, the next one is selected
    property var moved: null              // {id, at}: a time being changed, not written yet
    // Suggestions, only when he asks.
    property var drafted: []
    property var leftOut: []
    property var over: []                 // what he told the Council is done: a press on DONE makes it so
    property string draftedFor: ""
    property double draftedAt: 0
    property string say: ""
    property bool asking: false
    property int turns: 0                 // an answer to an older question is ignored

    readonly property var home: panel.viewData
    readonly property bool late: panel.lateNow()
    readonly property string today: panel.dayIn(0)
    readonly property string day: panel.dayIn(late ? 1 : 0)
    readonly property var todays: home ? home.today.filter(r => r.status !== "done").map(r => Object.assign({}, r, {day:today})) : []
    readonly property var done: home ? home.today.filter(r => r.status === "done") : []
    readonly property var own: numbered(late ? (home ? home.ahead.filter(r => r.day === day) : []) : todays)  // what the day holds
    readonly property var remains: late ? todays : []                                                          // late: what today still held
    readonly property var suggested: drafted.filter(s => s.id.startsWith("new:") || (home && home.loose.some(r => r.id === s.id)))
    readonly property var loose: home ? home.loose.filter(r => !suggested.some(s => s.id === r.id)) : []
    readonly property var shownLoose: all ? loose : loose.slice(0, first)
    readonly property var ahead: home ? home.ahead.filter(r => r.day !== day) : []
    readonly property var entries: suggested.concat(own, remains, shownLoose, aheadShown ? ahead : [])
    readonly property int index: { let i = entries.findIndex(r => r.id === picked); return i >= 0 ? i : Math.min(at, entries.length - 1) }
    readonly property var selected: entries[index] || null
    readonly property int total: own.reduce((n, r) => n + (r.estimate || 0), 0)
    readonly property int chosen: own.filter(r => !r.repeats).length

    function numbered(rows) { return rows.map((r, k) => Object.assign({}, r, {n:k + 1}, moved && moved.id === r.id ? {time:Days.clockOf(moved.at)} : {})) }
    function isSelected(id) { return !!selected && selected.id === id }
    function select(id) { go(entries.findIndex(r => r.id === id)) }
    function go(i) {
        let next = Math.max(0, Math.min(entries.length - 1, i)), row = entries[next];
        if (!row) return;
        if (row.id !== picked) { more = false; settle() }
        picked = row.id; at = next;
    }
    function enter() { panel.showing = name; if (picked === "") go(0) }
    // From another room: this one, also when it is folded away.
    function show(id) {
        if (loose.some(r => r.id === id)) all = true; else if (ahead.some(r => r.id === id)) aheadShown = true;
        panel.showing = name; select(id);
    }
    function reset() {
        all = false; aheadShown = false; more = false; picked = ""; at = 0; say = "";
        if (Date.now() - draftedAt > 1800000) { drafted = []; leftOut = []; over = [] }
    }
    // --- the day
    readonly property int earliest: late ? panel.hours.first : Math.max(panel.hours.first, Math.ceil(panel.homeNow / panel.hours.step) * panel.hours.step)
    function freeTime(length) {
        let long = length || panel.hours.unknown;
        for (let t = Math.max(earliest, Days.minutesOf(panel.hours.parts.morning)); t <= panel.hours.last; t += panel.hours.step)
            if (!own.some(r => Days.minutesOf(r.time) >= 0 && t < Days.minutesOf(r.time) + (r.estimate || panel.hours.unknown) && t + long > Days.minutesOf(r.time))) return "T" + Days.clockOf(t);
        return "";
    }
    function isOn(row) { return own.some(r => r.id === row.id) }
    function tick(row) { panel.change(row, isOn(row) ? "no-day" : "day:" + day + freeTime(row.estimate)) }
    // A time that is being moved is written once it stands still.
    function move(id, minutes) { if (panel.canChange(own.find(r => r.id === id))) moved = {id:id, at:Math.max(earliest, Math.min(panel.hours.last, minutes))} }
    function shift(by) {
        let row = own.find(r => r.id === picked), step = panel.hours.step; if (!row) return;
        let m = Days.minutesOf(row.time), free = freeTime(row.estimate);
        move(row.id, m < 0 ? (free ? Days.minutesOf(free.slice(1)) : panel.hours.last) : by > 0 ? Math.floor(m / step) * step + step : Math.ceil(m / step) * step - step);
        still.restart();
    }
    function settle() {
        still.stop();
        if (!moved) return;
        let {id, at} = moved, row = (home ? home.today.concat(home.ahead) : []).find(r => r.id === id);
        if (row && row.time !== Days.clockOf(at)) panel.change(row, "day:" + day + "T" + Days.clockOf(at), r => { if (!r.ok) moved = null }); else moved = null;
    }
    onHomeChanged: if (!still.running && !panel.changing) moved = null
    onHereChanged: if (!here) settle()
    Timer { id: still; interval: 700; onTriggered: view.settle() }
    // --- the Council
    function suggest(words) {
        if (asking || !home) return;
        asking = true;
        let turn = ++turns;
        panel.callDay(["draft"], {words:words, drafted:suggested, left_out:leftOut}, "No suggestions came back. You can ask again.", r => {
            if (turn !== turns) return;
            asking = false;
            if (!r.ok) { say = r.error; return }
            drafted = r.suggestions; draftedFor = r.day; draftedAt = Date.now(); say = r.say; over = r.finished;
            if (over.length) all = true;
            if (suggested.length) go(0);
        });
    }
    function gone(s) { drafted = drafted.filter(d => d.id !== s.id) }
    function take(s) {
        let when = draftedFor + "T" + s.at, then = r => { if (r.ok) gone(s) };
        if (s.id.startsWith("new:")) panel.tell(["add"], {text:s.title, day:when, length:s.dur, project:s.project}, then);
        else panel.change({id:s.id}, "day:" + when + " length:" + s.dur, then);
    }
    function refuse(s) { leftOut = leftOut.concat([{id:s.id, title:s.title}]); gone(s) }
    function key(event) {
        let s = selected, draft = !!s && suggested.includes(s), enter = event.key === Qt.Key_Return || event.key === Qt.Key_Enter, space = event.key === Qt.Key_Space;
        if (event.key === Qt.Key_Down || event.key === Qt.Key_Up) go(index + (event.key === Qt.Key_Down ? 1 : -1));
        else if (event.modifiers & Qt.ShiftModifier && [Qt.Key_Left, Qt.Key_Right].includes(event.key)) shift(event.key === Qt.Key_Right ? 1 : -1);
        else if (event.text === "s") suggest("");
        else if (event.text === "w") words.start();
        else if (draft && (enter || space)) take(s);
        else if (draft && event.text === "x") refuse(s);
        else if (draft || !s) return;
        else if (space) tick(s);
        else if (enter) panel.action(s.action === "start" ? "start" : "open", s);
        else if (event.text === "m") more = !more;
        else if (!panel.taskKey(event.text, s)) return;
        event.accepted = true;
    }

    component Fold: Small {
        id: fold
        signal pressed()
        Layout.leftMargin: 10; Layout.topMargin: 4; color: foldMouse.containsMouse ? Theme.p.hi : Theme.p.muted
        MouseArea { id: foldMouse; anchors.fill: parent; anchors.margins: -5; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { view.panel.focusKeys(); fold.pressed() } }
    }
    component Rows: ColumnLayout {
        id: part
        property var rows
        Layout.fillWidth: true; spacing: 0
        Repeater { model: part.rows; TaskRow { required property var modelData; panel: view.panel; list: view; row: modelData } }
    }
    Landscape {
        hours: view.panel.hours
        Layout.fillWidth: true; Layout.topMargin: -4; editable: true; rows: 40; now: view.panel.homeNow; ahead: view.late
        readonly property var timed: view.own.filter(r => Days.minutesOf(r.time) >= 0)
        flags: timed.map(r => ({at:Days.minutesOf(r.time), dur:r.estimate, n:r.n, mine:true, picked:view.isSelected(r.id), past:!view.late && Days.minutesOf(r.time) + (r.estimate || 15) < view.panel.homeNow}))
        onPick: index => { view.panel.focusKeys(); view.select(timed[index].id) }
        onMove: minutes => view.move(view.picked, minutes)
        onDropped: view.settle()
    }
    RowLayout {
        Layout.fillWidth: true; spacing: 10
        Glow { Layout.fillWidth: true; size: 32; color: Theme.p.hi; elide: Text.ElideRight; text: "What would make " + (view.late ? "tomorrow" : "today") + " good?" }
        Small { visible: view.chosen > 0; text: view.chosen + (view.chosen === 1 ? " thing" : " things") + (view.total ? " · " + Days.lengthOf(view.total) : "") }
    }
    Told { visible: text !== ""; opacity: view.asking ? 0.7 : 1; text: view.asking ? "The Council is thinking. You can go on meanwhile." : view.say || (view.home && view.chosen > view.home.most ? "More than " + view.home.most + ". The rest can wait among the loose ends." : "") }
    Kicker { visible: view.suggested.length > 0; label: "THE COUNCIL SUGGESTS"; side: Days.shortWhen(view.draftedFor) }
    Repeater {
        model: view.suggested
        Rectangle {
            id: offer; required property var modelData
            readonly property bool picked: view.isSelected(modelData.id)
            onPickedChanged: if (picked) view.panel.reveal(offer)
            Layout.fillWidth: true; implicitHeight: offered.implicitHeight + 12; color: picked || offerHover.hovered ? Theme.p.selected : "transparent"
            HoverHandler { id: offerHover }
            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { view.panel.focusKeys(); view.select(offer.modelData.id) } }
            RowLayout {
                id: offered; x: 10; y: 6; width: parent.width - 20; spacing: 10
                Small { Layout.preferredWidth: 42; font.pixelSize: 13; color: Theme.p.read; text: offer.modelData.at }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 2
                    Glow { Layout.fillWidth: true; text: offer.modelData.title; elide: Text.ElideRight; size: 22 }
                    Small { Layout.fillWidth: true; wrapMode: Text.Wrap; text: Days.lengthOf(offer.modelData.dur) + (offer.modelData.why ? " · " + offer.modelData.why : ""); color: Theme.p.read }
                }
                Key { filled: offer.picked; label: "TAKE IT"; letter: offer.picked ? "↵" : ""; onPressed: view.take(offer.modelData) }
                Key { label: "NO"; letter: offer.picked ? "x" : ""; onPressed: view.refuse(offer.modelData) }
            }
        }
    }
    Kicker { visible: view.own.length > 0; label: view.late ? "TOMORROW" : "TODAY" }
    Rows { rows: view.own }
    Kicker { visible: view.remains.length > 0; label: "STILL TODAY" }
    Rows { rows: view.remains }
    Small { visible: view.done.length > 0; Layout.fillWidth: true; Layout.leftMargin: 10; elide: Text.ElideRight; text: "✓ done today: " + view.done.map(r => r.title).join(" · ") }
    Loader { active: view.here && view.panel.shown && view.panel.learning !== null; visible: active; Layout.fillWidth: true; sourceComponent: Component { Choice { panel: view.panel } } }
    Kicker { visible: view.loose.length > 0; label: "LOOSE ENDS"; side: String(view.loose.length) }
    ColumnLayout {
        Layout.fillWidth: true; spacing: 0
        Rows { rows: view.shownLoose }
        Fold { visible: view.loose.length > view.first; text: view.all ? "fewer ▴" : (view.loose.length - view.first) + " more ▸"; onPressed: view.all = !view.all }
        Fold { visible: view.ahead.length > 0; text: (view.aheadShown ? "▾ " : "▸ ") + view.ahead.length + " planned for later"; onPressed: view.aheadShown = !view.aheadShown }
        Rows { rows: view.aheadShown ? view.ahead : [] }
    }
    Glow { visible: !!view.home && view.home.today.length + view.home.loose.length + view.home.ahead.length === 0; text: "Nothing is waiting for you."; size: 25 }
    RowLayout {
        Layout.fillWidth: true; Layout.topMargin: 4; spacing: 8
        CardField {
            id: words
            Layout.fillWidth: true; eager: false; maximumLength: 500; hint: "Tell the Council: only an hour, I'm tired, the shopping is done"
            onEntered: if (text.trim() !== "" && !view.asking) { view.suggest(text.trim()); text = ""; view.panel.focusKeys() }
            onLeave: view.panel.focusKeys()
        }
        Key { implicitHeight: 32; label: "SUGGEST"; letter: "s"; onPressed: { let said = words.text.trim(); words.text = ""; view.suggest(said) } }
    }
    RowLayout {
        spacing: 22
        Quiet { letter: "space"; label: view.late ? "for tomorrow, or not" : "for today, or not"; onPressed: if (view.selected && !view.suggested.includes(view.selected)) view.tick(view.selected) }
        Quiet { letter: "⇧ ← →"; label: "its time"; onPressed: view.shift(1) }
        Quiet { letter: "w"; label: "tell the Council"; onPressed: words.start() }
    }
}
