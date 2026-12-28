import QtQuick
import QtQuick.Layouts

// Plan the day (change 0020). Nothing is written before KEEP THIS DAY.
ColumnLayout {
    id: view
    required property var panel  // shell.qml, which holds what the views share and calls the engines
    property var day: null            // the day as the engine read it; null = not read yet
    property double readAt: 0
    property var items: []        // the user's own things and the suggestions (mine: false), by time
    property string picked: ""    // ID of the selected item
    property int have: 0          // minutes the user has; 0 = not said
    property string say: ""
    property string busy: ""      // what is running: "reading", "drafting", "keeping"
    property bool failed: false   // the day could not be read
    property bool adding: false
    property var leftOut: []      // suggestions the user refused, not offered again
    property var removed: []      // his own things that go back to the loose ends
    property int turns: 0          // an answer to an older question is ignored
    readonly property int now: day ? panel.clockAfter(day.now, readAt) : panel.hours.first
    readonly property int total: items.reduce((n, i) => n + (i.dur || 0), 0)
    readonly property bool over: have > 0 && total > have
    readonly property var loose: !day ? [] : day.caught.concat(removed, day.loose).filter(r => !items.some(i => i.id === r.id))
    readonly property var goal: day && day.projects.length ? day.goals.find(g => g.ask) || null : null
    function open(tomorrow) {
        panel.showing = "plan";
        // A draft that was left is still there for half an hour.
        if (day && day.tomorrow === tomorrow && day.day === Days.iso(Days.dayAt(tomorrow ? 1 : 0)) && Date.now() - readAt < 1800000) return;
        day = null; items = []; leftOut = []; removed = []; adding = false; failed = false; say = ""; busy = "reading";
        let turn = ++turns;
        panel.callDay(tomorrow ? ["view", "--tomorrow"] : ["view"], null, "Couldn't read your tasks.", r => {
            if (turn !== turns) return;
            busy = "";
            if (!r.ok) { failed = true; say = r.error; return }
            day = r; readAt = Date.now(); arrange(r.items.map(i => entry(i, true)));
            picked = items.length ? items[0].id : "";
            if (r.kept) say = "This is the day you kept. Changes count when you keep it again.";
            else if (over) say = "This is more than you have, so I added nothing. What can wait?";
            else draft("");
        });
    }
    function entry(r, mine) { return {id:r.id, rev:r.rev || "", fixed:!!r.fixed, dated:!!r.dated, title:r.title, project:r.project || null, at:r.at || "", dur:r.dur || null, mine:mine, why:r.why || ""} }
    function arrange(list) { items = list.slice().sort((a, b) => (a.at || "99").localeCompare(b.at || "99")) }
    function payload(words) { return Object.assign({}, day, {now:now, items:items, removed:removed, have:have, words:words, left_out:leftOut.map(i => i.id), left_out_titles:leftOut.map(i => i.title)}) }
    function draft(words) {
        if (!day || busy !== "") return;
        busy = "drafting";
        let turn = ++turns;
        panel.callDay(["draft"], payload(words), "No suggestions came back. You can plan without them.", r => {
            if (turn !== turns) return;
            busy = "";
            if (!r.ok) { say = r.error; return }
            // What the user did meanwhile wins.
            let mine = items.filter(i => i.mine);
            arrange(mine.concat(r.suggestions.filter(s => !mine.some(i => i.id === s.id) && !leftOut.some(i => i.id === s.id))));
            say = r.say;
            if (pickedIndex() < 0) picked = items.length ? items[0].id : "";
        });
    }
    function pickedIndex() { return items.findIndex(i => i.id === picked) }
    function changePicked(patch) { let i = pickedIndex(); if (i >= 0 && !items[i].fixed) arrange(items.map((x, k) => k === i ? Object.assign({}, x, patch) : x)) }
    function firstStart() { return day && day.tomorrow ? panel.hours.first : Math.max(panel.hours.first, Math.ceil(now / panel.hours.step) * panel.hours.step) }
    function movePicked(minutes) { changePicked({at:Days.clockOf(Math.max(firstStart(), Math.min(panel.hours.last, minutes)))}) }
    function shiftPicked(by) { let i = pickedIndex(); if (i < 0) return; let step = panel.hours.step, at = Days.minutesOf(items[i].at || "00:00"); movePicked(!items[i].at ? freeTime(items[i].dur) : by > 0 ? Math.floor(at / step) * step + by : Math.ceil(at / step) * step + by) }  // from 10:32 to 10:45
    function freeTime(dur) {
        for (let t = Math.max(firstStart(), Days.minutesOf(panel.hours.parts.morning)); t < panel.hours.last; t += panel.hours.step)
            if (!items.some(i => i.at && t < Days.minutesOf(i.at) + (i.dur || panel.hours.unknown) && t + (dur || panel.hours.unknown) > Days.minutesOf(i.at))) return t;
        return Math.min(panel.hours.last, firstStart());
    }
    function drop(item) {
        if (item.fixed) return;
        let k = items.findIndex(i => i.id === item.id);
        if (!item.mine) { leftOut = leftOut.concat([item]); say = item.id.startsWith("new:") ? "Left out." : "Left out. It stays where it was." }
        else if (day.items.some(i => i.id === item.id)) { removed = removed.concat([item]); say = "Not on this day. When you keep the day, it goes to your loose ends." }
        else say = "Left out. It stays where it was.";
        arrange(items.filter(i => i.id !== item.id));
        picked = items.length ? items[Math.min(k, items.length - 1)].id : "";
    }
    function add(row) {
        let item = entry(row, true);
        removed = removed.filter(i => i.id !== row.id); leftOut = leftOut.filter(i => i.id !== row.id);
        if (!item.at || Days.minutesOf(item.at) < firstStart()) item.at = Days.clockOf(freeTime(item.dur));
        arrange(items.concat([item])); picked = item.id; adding = false;
        say = item.dur ? "Added at " + item.at + ". Move it with ← →." : "How long would it take, roughly?";
    }
    function clearSuggestions() { leftOut = leftOut.concat(items.filter(i => !i.mine)); arrange(items.filter(i => i.mine)); if (pickedIndex() < 0) picked = items.length ? items[0].id : ""; say = "Only your own things now." }
    function keep() {
        if (!day || busy === "keeping") return;
        if (!items.length && !removed.length) { say = "Nothing to keep yet."; return }
        busy = "keeping";
        let turn = ++turns, name = day.tomorrow ? "Tomorrow" : "This day";
        panel.callDay(["keep"], payload(""), "Couldn't keep this day. Try again.", r => {
            if (turn !== turns) return;
            busy = "";
            if (!r.ok) { say = r.error; return }
            day = null; panel.showing = "home"; panel.selection = 0;
            let ahead = r.prepare || [];
            panel.kept = [name + " is kept."].concat(ahead.length ? ["I'm preparing what you allowed."] : [], r.failed).join(" "); panel.keptLine = ""; panel.keptUndo = true; panel.keptNext = false;
            panel.refresh(); panel.readCaught(); panel.prepareRows(ahead);
        });
    }
    function key(event) {
        let i = pickedIndex(), typed = event.text;
        if (event.key === Qt.Key_Escape) panel.showing = "home";
        else if (event.key === Qt.Key_Down || event.key === Qt.Key_Up) { if (items.length) picked = items[Math.max(0, Math.min(items.length - 1, i + (event.key === Qt.Key_Down ? 1 : -1)))].id }
        else if (event.key === Qt.Key_Left || event.key === Qt.Key_Right) shiftPicked(event.key === Qt.Key_Right ? panel.hours.step : -panel.hours.step);
        else if (typed === "x") { if (i >= 0) drop(items[i]) }
        else if (typed === "+") adding = !adding;
        else if (typed === "w") wordsField.start();
        else if (typed === "k") keep();
        else return;
        event.accepted = true;
    }
    // What was answered for a goal, here or on home. null = it is not one.
    function goalLinked(name, projects) {
        if (day) day = Object.assign({}, day, {goals:day.goals.filter(g => projects || g.name !== name).map(g => g.name === name ? Object.assign({}, g, {ask:false, projects:projects}) : g)});
    }
    spacing: 10
    RowLayout {
        Layout.fillWidth: true; spacing: 10
        Glow { text: view.day ? "YOUR " + Days.fromIso(view.day.day).toLocaleDateString(Qt.locale("en_GB"), "dddd").toUpperCase() : "READING…"; size: 22; font.letterSpacing: 2; color: Theme.p.hi }
        Rectangle { Layout.fillWidth: true; height: 1; color: Theme.p.border }
        Key { label: "TODAY"; picked: !!view.day && !view.day.tomorrow; onPressed: view.open(false) }
        Key { label: "TOMORROW"; picked: !!view.day && view.day.tomorrow; onPressed: view.open(true) }
    }
    Landscape {
        hours: panel.hours
        Layout.fillWidth: true; editable: true
        now: view.now; ahead: !view.day || view.day.tomorrow
        readonly property var shownItems: view.items.map((i, k) => ({item:i, n:k + 1})).filter(e => e.item.at !== "")
        flags: shownItems.map(e => ({at:Days.minutesOf(e.item.at), dur:e.item.dur, n:e.n, mine:e.item.mine, picked:e.item.id === view.picked, past:!ahead && Days.minutesOf(e.item.at) + (e.item.dur || 15) < view.now}))
        onPick: index => { view.picked = shownItems[index].item.id; panel.focusKeys() }
        onMove: minutes => view.movePicked(minutes)
    }
    RowLayout {
        Layout.fillWidth: true; spacing: 6
        Small { text: "TIME YOU HAVE" }
        Repeater { model: [["1h", 60], ["2h", 120], ["4h", 240], ["ALL DAY", 0]]; Key { required property var modelData; label: modelData[0]; picked: view.have === modelData[1]; onPressed: view.have = modelData[1] } }
        Item { Layout.fillWidth: true }
        Small {
            readonly property int unknown: view.items.filter(i => !i.dur).length
            color: view.over ? Theme.p.glow : Theme.p.muted
            text: Days.lengthOf(view.total) + " planned" + (unknown ? " + " + unknown + " without a length" : "") + (view.over ? " · " + Days.lengthOf(view.total - view.have) + " too much" : view.have ? " · fits" : "")
        }
    }
    ColumnLayout {
        Layout.fillWidth: true; spacing: 0
        Repeater {
            model: view.items
            Rectangle {
                id: planRow; required property var modelData; required property int index
                onPickedChanged: if (picked) panel.reveal(planRow)
                readonly property bool picked: view.picked === modelData.id
                Layout.fillWidth: true; implicitHeight: planColumn.implicitHeight + 14; color: picked || planHover.hovered ? Theme.p.selected : "transparent"
                HoverHandler { id: planHover }
                MouseArea { anchors.fill: parent; onClicked: { view.picked = planRow.modelData.id; panel.focusKeys() } }
                Rectangle { visible: planRow.index > 0; width: parent.width; height: 1; color: Theme.p.border }
                ColumnLayout {
                    id: planColumn; anchors { left: parent.left; right: parent.right; top: parent.top; topMargin: 7; leftMargin: 10; rightMargin: 10 } spacing: 4
                    RowLayout {
                        Layout.fillWidth: true; spacing: 10
                        Small { Layout.preferredWidth: 46; text: planRow.modelData.at || "—"; font.pixelSize: 13; color: Theme.p.read }
                        Flag { n: planRow.index + 1; mine: planRow.modelData.mine }
                        Glow { Layout.fillWidth: true; text: planRow.modelData.title; elide: Text.ElideRight; size: 23; color: Theme.p.hi }
                        Small { text: (planRow.modelData.dur ? Days.lengthOf(planRow.modelData.dur) : "how long?") + " · " + (planRow.modelData.fixed ? "repeats" : planRow.modelData.mine ? "yours" : "suggested") }
                        Key { visible: !planRow.modelData.fixed && (planRow.picked || view.over); label: !planRow.modelData.mine ? "LEAVE OUT" : view.day && view.day.tomorrow ? "NOT TOMORROW" : "NOT TODAY"; onPressed: view.drop(planRow.modelData) }
                    }
                    Text { visible: text !== ""; Layout.leftMargin: 86; Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText; text: planRow.modelData.why; font.family: Theme.mono; font.pixelSize: 12; color: Theme.p.read }
                    RowLayout {
                        visible: planRow.picked && !planRow.modelData.fixed; Layout.leftMargin: 86; spacing: 5
                        Key { visible: !!view.day && !view.day.tomorrow && view.now >= panel.hours.first && view.now <= panel.hours.last; label: "NOW"; picked: planRow.modelData.at === Days.clockOf(view.now); onPressed: view.changePicked({at:Days.clockOf(view.now)}) }
                        Key { label: "◂ EARLIER"; onPressed: view.shiftPicked(-panel.hours.step) }
                        Key { label: "LATER ▸"; onPressed: view.shiftPicked(panel.hours.step) }
                        Key { label: "NO TIME"; picked: planRow.modelData.at === ""; onPressed: view.changePicked({at:""}) }
                        Small { text: " takes" }
                        Repeater { model: [5, 15, 30, 60, 90]; Key { required property int modelData; label: Days.lengthOf(modelData); picked: planRow.modelData.dur === modelData; onPressed: view.changePicked({dur:modelData}) } }
                    }
                }
            }
        }
        Glow { visible: !!view.day && view.items.length === 0; Layout.topMargin: 6; text: view.busy === "drafting" ? "Nothing here yet." : "An open day. That's allowed."; size: 25 }
    }
    ColumnLayout {
        visible: view.adding; Layout.fillWidth: true; spacing: 2
        Kicker { label: "ADD"; side: "loose ends and caught plans" }
        Repeater {
            model: view.loose.slice(0, 10)
            Rectangle {
                id: addRow; required property var modelData; Layout.fillWidth: true; implicitHeight: 32; color: addMouse.containsMouse ? Theme.p.selected : "transparent"
                RowLayout { anchors { fill: parent; leftMargin: 10; rightMargin: 10 } spacing: 10
                    Rectangle { implicitWidth: 40; implicitHeight: 20; color: "transparent"; border.color: Theme.p.control; Small { anchors.centerIn: parent; text: addRow.modelData.dur ? Days.lengthOf(addRow.modelData.dur) : "?" } }
                    Glow { Layout.fillWidth: true; text: addRow.modelData.title; elide: Text.ElideRight; size: 21 }
                    Small { text: addRow.modelData.id.startsWith("caught:") ? "caught" : addRow.modelData.since ? "from " + addRow.modelData.since : addRow.modelData.project || "" }
                }
                MouseArea { id: addMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { panel.focusKeys(); view.add(addRow.modelData) } }
            }
        }
        Small { visible: view.loose.length === 0; text: "No loose ends." }
        Small { visible: view.loose.length > 10; Layout.leftMargin: 10; text: (view.loose.length - 10) + " more in TaskNotes" }
    }
    Text {
        Layout.fillWidth: true; Layout.topMargin: 4; wrapMode: Text.Wrap; textFormat: Text.PlainText; font.family: Theme.mono; font.pixelSize: 13; color: Theme.p.read
        text: ({reading:"Reading your tasks…", drafting:"The Council is drafting. You can already change your own things.", keeping:"Keeping this day…"})[view.busy] || view.say
        opacity: view.busy !== "" ? 0.7 : 1
    }
    Key { visible: view.failed; label: "RETRY"; onPressed: view.open(panel.lateNow()) }
    ColumnLayout {
        visible: view.goal !== null; Layout.fillWidth: true; spacing: 6
        Small { Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.p.read; text: view.goal ? "Which project belongs to your goal “" + view.goal.name + "”?" : "" }
        Flow {
            Layout.fillWidth: true; spacing: 6
            Repeater { model: view.goal ? view.day.projects : []; Key { required property string modelData; label: modelData; onPressed: panel.linkGoal(view.goal.name, [modelData]) } }
            Key { label: "NO PROJECT YET"; onPressed: panel.linkGoal(view.goal.name, []) }
            Key { label: "NOT A GOAL"; onPressed: panel.linkGoal(view.goal.name, null) }
        }
    }
    CardField {
        id: wordsField
        Layout.fillWidth: true; implicitHeight: 34; eager: false; maximumLength: 500; hint: "What's different this day? Say it in your words"
        onEntered: if (text.trim() !== "" && view.busy === "" && view.day) { view.draft(text.trim()); text = "" }
        onLeave: panel.focusKeys()
    }
    Row { spacing: 6; opacity: view.busy === "" && view.day ? 1 : 0.4; Repeater { model: ["less", "only the evening", "I'm tired", "something else"]; Key { required property string modelData; label: modelData; onPressed: view.draft(modelData) } } }
    RowLayout {
        Layout.fillWidth: true; Layout.topMargin: 6; spacing: 8
        Key { big: true; filled: true; label: "KEEP THIS DAY"; onPressed: view.keep() }
        Item { Layout.fillWidth: true }
        Key { label: view.adding ? "CLOSE" : "+ ADD SOMETHING"; onPressed: view.adding = !view.adding }
        Key { visible: view.items.some(i => !i.mine); label: "CLEAR SUGGESTIONS"; onPressed: view.clearSuggestions() }
    }
}
