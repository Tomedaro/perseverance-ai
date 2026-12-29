import QtQuick
import QtQuick.Layouts

// Plan a day by choosing a few things; their times are found (docs/features/day.md). Nothing is written before
// KEEP THIS DAY.
Room {
    id: view
    name: "plan"; door: "DAY"; hotkey: "p"; place: Qt.point(1, 0); fills: true; spacing: 9
    property var day: null        // the day as the engine read it; null = not read yet
    property double readAt: 0
    property var items: []        // the user's own things and the suggestions (mine: false), by time
    property var order: []        // the rows as they stand, by ID: a press on one must not move the others
    property string picked: ""    // ID of the selected row
    property string say: ""
    property string busy: ""      // what is running: "reading", "drafting", "keeping"
    property bool failed: false   // the day could not be read
    property bool all: false      // more than the first rows are shown
    property var leftOut: []      // suggestions the user refused, not offered again
    property var removed: []      // his own things that go back to the loose ends
    property var over: []         // what he told the Council is done: a press on DONE makes it so
    property var settled: []      // done or let go from here: a draft on its way must not bring it back
    property var before: null     // the draft as it was before that, for UNDO
    property int turns: 0         // an answer to an older question is ignored
    readonly property int shownRows: 8
    readonly property int now: day ? panel.clockAfter(day.now, readAt) : panel.hours.first
    readonly property int total: items.reduce((n, i) => n + (i.dur || 0), 0)
    readonly property int chosen: items.filter(i => !i.fixed).length
    readonly property bool full: !!day && chosen >= day.most
    // Everything that is not in the day but could be.
    readonly property var waiting: !day ? [] : removed.concat(leftOut, day.caught, day.loose).filter((r, k, list) => !items.some(i => i.id === r.id) && list.findIndex(o => o.id === r.id) === k)
    readonly property var rows: {
        let found = order.map(id => items.find(i => i.id === id) || waiting.find(r => r.id === id)).filter(r => r);
        return all ? found : found.filter((r, k) => k < shownRows || has(r));
    }
    function has(row) { return items.some(i => i.id === row.id) }
    function enter() { panel.plan() }
    function open(tomorrow) {
        panel.showing = name;
        // A draft that was left is still there for half an hour.
        if (day && day.tomorrow === tomorrow && day.day === Days.iso(Days.dayAt(tomorrow ? 1 : 0)) && Date.now() - readAt < 1800000) return;
        day = null; items = []; order = []; leftOut = []; removed = []; all = false; over = []; settled = []; before = null; failed = false; say = ""; busy = "reading";
        let turn = ++turns;
        panel.callDay(tomorrow ? ["view", "--tomorrow"] : ["view"], null, "Couldn't read your tasks.", r => {
            if (turn !== turns) return;
            busy = "";
            if (!r.ok) { failed = true; say = r.error; return }
            day = r; readAt = Date.now(); arrange(r.items.map(i => entry(i, true))); line();
            picked = order.length ? order[0] : "";
            if (r.kept) say = "This is the day you kept. Changes count when you keep it again.";
            else if (!full) draft("");
        });
    }
    function entry(r, mine) { return {id:r.id, rev:r.rev || "", fixed:!!r.fixed, dated:!!r.dated, title:r.title, project:r.project || null, at:r.at || "", dur:r.dur || null, mine:mine, why:r.why || ""} }
    function arrange(list) { items = list.slice().sort((a, b) => (a.at || "99").localeCompare(b.at || "99")) }
    function line() { order = items.concat(waiting).map(r => r.id) }
    function payload(words) { return Object.assign({}, day, {now:now, items:items, removed:removed, words:words, left_out:leftOut.map(i => i.id), left_out_titles:leftOut.map(i => i.title)}) }
    function draft(words) {
        if (!day || busy !== "") return;
        busy = "drafting";
        let turn = ++turns;
        panel.callDay(["draft"], payload(words), "No suggestions came back. You can plan without them.", r => {
            if (turn !== turns) return;
            busy = "";
            if (!r.ok) { say = r.error; return }
            // What the user did meanwhile wins.
            let mine = items.filter(i => i.mine), room = day.most - mine.filter(i => !i.fixed).length;
            arrange(mine.concat(r.suggestions.filter(s => !mine.some(i => i.id === s.id) && !leftOut.some(i => i.id === s.id) && !settled.includes(s.id)).slice(0, Math.max(0, room)))); line();
            say = r.say; over = r.finished; if (over.length) all = true;
            if (!order.includes(picked)) picked = order.length ? order[0] : "";
        });
    }
    function change(id, patch) { arrange(items.map(i => i.id === id && !i.fixed ? Object.assign({}, i, patch) : i)) }
    function firstStart() { return day && day.tomorrow ? panel.hours.first : Math.max(panel.hours.first, Math.ceil(now / panel.hours.step) * panel.hours.step) }
    function move(id, minutes) { change(id, {at:Days.clockOf(Math.max(firstStart(), Math.min(panel.hours.last, minutes)))}) }
    function shift(id, by) {  // from 10:32 to 10:30 or 10:45
        let item = items.find(i => i.id === id), step = panel.hours.step; if (!item) return;
        let at = Days.minutesOf(item.at);
        move(id, at < 0 ? freeTime(item.dur) : by > 0 ? Math.floor(at / step) * step + step : Math.ceil(at / step) * step - step);
    }
    function freeTime(dur) {
        for (let t = Math.max(firstStart(), Days.minutesOf(panel.hours.parts.morning)); t < panel.hours.last; t += panel.hours.step)
            if (!items.some(i => i.at && t < Days.minutesOf(i.at) + (i.dur || panel.hours.unknown) && t + (dur || panel.hours.unknown) > Days.minutesOf(i.at))) return t;
        return Math.min(panel.hours.last, firstStart());
    }
    function toggle(row) {
        let item = items.find(i => i.id === row.id);
        picked = row.id;
        if (item) {
            if (item.fixed) { say = "It repeats. TaskNotes moves it."; return }
            if (!item.mine) leftOut = leftOut.concat([item]); else if (day.items.some(i => i.id === item.id)) removed = removed.concat([item]);
            say = item.mine && day.items.some(i => i.id === item.id) ? "Not on this day. When you keep the day, it goes to your loose ends." : "Left out. It stays where it was.";
            arrange(items.filter(i => i.id !== item.id));
        } else if (full) say = "Enough for one day. Take something out first.";
        else {
            item = entry(row, true);
            if (!item.at || Days.minutesOf(item.at) < firstStart()) item.at = Days.clockOf(freeTime(item.dur));
            removed = removed.filter(i => i.id !== row.id); leftOut = leftOut.filter(i => i.id !== row.id);
            arrange(items.concat([item]));
            say = item.dur ? "" : "How long would it take, roughly? Press “how long?”.";
        }
    }
    function longer(item) { change(item.id, {dur:Days.lengths.find(l => l > (item.dur || 0)) || Days.lengths[0]}) }
    // Done and let go are written at once, as in every room; the rest of the draft stays.
    function settle(row, what) {
        if (!day || busy === "keeping") return;
        panel.change(row, what, r => {
            if (!r.ok || !day) return;
            before = {day:day, items:items, order:order, removed:removed, leftOut:leftOut, over:over, settled:settled, picked:picked};
            let stays = i => i.id !== row.id, k = rows.findIndex(i => i.id === row.id);
            picked = (rows[k + 1] || rows[k - 1] || {id:""}).id;
            settled = settled.concat([row.id]);
            day = Object.assign({}, day, {items:day.items.filter(stays), loose:day.loose.filter(stays)});
            items = items.filter(stays); removed = removed.filter(stays); leftOut = leftOut.filter(stays); order = order.filter(id => id !== row.id);
        });
    }
    function takenBack() {
        if (day && before) { for (let part in before) view[part] = before[part]; before = null }
        else { let tomorrow = !!day && day.tomorrow; day = null; if (here) open(tomorrow) }
    }
    function canSettle(row) { return !!row && row.id.startsWith("task:") && !row.fixed }
    function keep() {
        if (!day || busy === "keeping") return;
        if (!items.length && !removed.length) { say = "Nothing to keep yet."; return }
        busy = "keeping";
        let turn = ++turns, name = day.tomorrow ? "Tomorrow" : "This day";
        panel.callDay(["keep"], payload(""), "Couldn't keep this day. Try again.", r => {
            if (turn !== turns) return;
            busy = "";
            if (!r.ok) { say = r.error; return }
            day = null; panel.showing = "now";
            let ahead = r.prepare || [];
            panel.kept = [name + " is kept."].concat(ahead.length ? ["I'm preparing what you allowed."] : [], r.failed).join(" "); panel.keptLine = ""; panel.keptUndo = true; panel.keptNext = "";
            panel.refresh(); panel.readCaught(); panel.prepareRows(ahead);
        });
    }
    function key(event) {
        let i = rows.findIndex(r => r.id === picked), item = items.find(x => x.id === picked), aside = event.modifiers & Qt.ShiftModifier;
        if (event.key === Qt.Key_Down || event.key === Qt.Key_Up) { if (rows.length) picked = rows[Math.max(0, Math.min(rows.length - 1, i + (event.key === Qt.Key_Down ? 1 : -1)))].id }
        else if (aside && (event.key === Qt.Key_Left || event.key === Qt.Key_Right)) shift(picked, event.key === Qt.Key_Right ? 1 : -1);
        else if ([Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space].includes(event.key)) { if (i >= 0) toggle(rows[i]) }
        else if (event.text === "d" && i >= 0 && canSettle(rows[i])) settle(rows[i], "done");
        else if (event.text === "l" && i >= 0 && canSettle(rows[i])) settle(rows[i], "let-go");
        else if (event.text === "o" && i >= 0 && picked.startsWith("task:")) panel.action("open", rows[i]);
        else if (event.text === "n") { if (item) startNow(item) }
        else if (event.text === "w") words.start();
        else if (event.text === "k") keep();
        else return;
        event.accepted = true;
    }
    readonly property bool canStartNow: !!day && !day.tomorrow && now >= panel.hours.first && now <= panel.hours.last
    function startNow(item) { if (canStartNow) change(item.id, {at:Days.clockOf(now)}) }

    DayHead {
        panel: view.panel; at: !view.day ? "" : view.day.tomorrow ? "tomorrow" : "today"
        title: !view.day ? "Reading…" : "What would make " + (view.day.tomorrow ? "tomorrow" : "today") + " good?"
        side: view.day ? view.chosen + " of " + view.day.most : ""
    }
    Told {
        text: ({reading:"Reading your tasks…", drafting:"The Council is drafting. You can already choose.", keeping:"Keeping this day…"})[view.busy] || view.say || "Choose what matters. Times are found for you; drag a flag to change one."
        opacity: view.busy !== "" ? 0.7 : 1
    }
    Key { visible: view.failed; label: "RETRY"; onPressed: view.open(view.panel.lateNow()) }
    ColumnLayout {
        Layout.fillWidth: true; spacing: 0
        Repeater {
            model: view.rows
            Rectangle {
                id: planRow; required property var modelData; required property int index
                readonly property var item: view.items.find(i => i.id === modelData.id) || null
                readonly property bool picked: view.picked === modelData.id
                onPickedChanged: if (picked) view.panel.reveal(planRow)
                Layout.fillWidth: true; implicitHeight: 34; color: picked || hover.hovered ? Theme.p.selected : "transparent"
                HoverHandler { id: hover }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { view.panel.focusKeys(); view.toggle(planRow.modelData) } }
                Rectangle { visible: planRow.index > 0; width: parent.width; height: 1; color: Theme.p.border }
                RowLayout {
                    anchors { fill: parent; leftMargin: 10; rightMargin: 10 } spacing: 10
                    Item { implicitWidth: 20; implicitHeight: 17
                        Flag { visible: planRow.item !== null; n: view.items.indexOf(planRow.item) + 1; mine: !!planRow.item && planRow.item.mine }
                        Rectangle { visible: planRow.item === null; anchors.fill: parent; color: "transparent"; border.color: Theme.p.control }
                    }
                    Glow { Layout.maximumWidth: planRow.width * 0.62; text: planRow.modelData.title; elide: Text.ElideRight; size: 22; color: planRow.item ? Theme.p.hi : Theme.p.text }
                    Small { Layout.fillWidth: true; elide: Text.ElideRight; text: planRow.item && planRow.item.fixed ? "repeats" : planRow.modelData.why || (planRow.modelData.since ? "from " + planRow.modelData.since : planRow.modelData.id.startsWith("caught:") ? "caught" : planRow.modelData.project || ""); color: planRow.item && planRow.item.why ? Theme.p.read : Theme.p.muted }
                    Key {
                        readonly property bool told: view.over.includes(planRow.modelData.id)
                        visible: (planRow.picked || hover.hovered || told) && view.canSettle(planRow.modelData); filled: told; label: "DONE"; letter: planRow.picked ? "d" : ""
                        onPressed: view.settle(planRow.modelData, "done")
                    }
                    Key { visible: planRow.picked && !!planRow.item && !planRow.item.fixed && view.canStartNow; label: "RIGHT NOW"; picked: !!planRow.item && planRow.item.at === Days.clockOf(view.now); onPressed: view.startNow(planRow.item) }
                    Small { visible: planRow.item !== null; Layout.preferredWidth: 38; font.pixelSize: 13; color: Theme.p.read; text: planRow.item ? planRow.item.at || "—" : "" }
                    Small {
                        readonly property bool canChange: !!planRow.item && !planRow.item.fixed
                        readonly property var length: planRow.item ? planRow.item.dur : planRow.modelData.dur
                        Layout.preferredWidth: 66; horizontalAlignment: Text.AlignRight; text: length ? Days.lengthOf(length) : planRow.item ? "how long?" : ""
                        color: canChange && lengthMouse.containsMouse ? Theme.p.hi : Theme.p.muted
                        MouseArea { id: lengthMouse; anchors.fill: parent; anchors.margins: -6; enabled: parent.canChange; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { view.panel.focusKeys(); view.longer(planRow.item) } }
                    }
                }
            }
        }
        Glow { visible: !!view.day && view.rows.length === 0; Layout.topMargin: 6; text: view.busy === "drafting" ? "Nothing here yet." : "An open day. That's allowed."; size: 25 }
        Small {
            readonly property int hidden: view.order.length - view.rows.length
            visible: hidden > 0 || view.all; Layout.leftMargin: 10; Layout.topMargin: 5; text: view.all ? "fewer ▴" : hidden + " more ▸"
            MouseArea { anchors.fill: parent; anchors.margins: -5; cursorShape: Qt.PointingHandCursor; onClicked: { view.all = !view.all; view.panel.focusKeys() } }
        }
    }
    CardField {
        id: words
        Layout.fillWidth: true; implicitHeight: 34; eager: false; maximumLength: 500; hint: "Tell the Council what is different, such as: only an hour, or the shopping is done"
        onEntered: if (text.trim() !== "" && view.busy === "" && view.day) { view.draft(text.trim()); text = ""; view.panel.focusKeys() }
        onLeave: view.panel.focusKeys()
    }
    Item { Layout.fillHeight: true }
    Landscape {
        hours: view.panel.hours
        Layout.fillWidth: true; editable: true; rows: 30
        now: view.now; ahead: !view.day || view.day.tomorrow
        readonly property var timed: view.items.map((i, k) => ({item:i, n:k + 1})).filter(e => e.item.at !== "")
        flags: timed.map(e => ({at:Days.minutesOf(e.item.at), dur:e.item.dur, n:e.n, mine:e.item.mine, picked:e.item.id === view.picked, past:!ahead && Days.minutesOf(e.item.at) + (e.item.dur || 15) < view.now}))
        onPick: index => { view.picked = timed[index].item.id; view.panel.focusKeys() }
        onMove: minutes => view.move(view.picked, minutes)
    }
    RowLayout {
        Layout.fillWidth: true; spacing: 22
        Key { big: true; filled: true; label: "KEEP THIS DAY"; letter: "k"; onPressed: view.keep() }
        Quiet { letter: "⇧ → "; label: "later"; onPressed: view.shift(view.picked, 1) }
        Quiet { letter: "⇧ ← "; label: "earlier"; onPressed: view.shift(view.picked, -1) }
        Item { Layout.fillWidth: true }
        Small { visible: view.total > 0; text: Days.lengthOf(view.total) + " planned" }
    }
}
