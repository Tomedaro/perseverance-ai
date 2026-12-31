import Quickshell.Io
import QtQuick
import QtQuick.Layouts

// LOOK BACK (docs/features/past.md): one steps away from now, and more days come into sight. Light is the only measure: a goal glows on
// the day something was finished for it, and fades after.
Room {
    id: view
    signal talk()
    signal thought(string id)  // one that was caught, to be shown in full
    name: "past"; door: "LOOK BACK"; hotkey: "b"; place: Qt.point(0, 1); fills: true
    property var past: null       // as the engine gives it; null = not read yet
    property string say: ""
    property int step: 0          // which of the engine's spans is in sight
    property string picked: ""
    property bool whole: false    // everything the day held, not only the first few
    onPickedChanged: whole = false
    property int turns: 0
    readonly property var spans: past ? past.spans : []
    readonly property var held: past ? past.days : ({})
    readonly property string today: past ? past.today : Days.iso(Days.dayAt(0))
    // Days in sight. While it changes, pictures are drawn at a few sizes only.
    property real sight: spans.length ? spans[step].days : 1
    Behavior on sight { enabled: !Theme.reducedMotion; NumberAnimation { id: stepping; duration: 700; easing.type: Easing.InOutCubic } }
    readonly property real drawn: stepping.running ? Math.exp(Math.round(Math.log(sight) * 9) / 9) : sight
    readonly property var full: Object.keys(held).filter(day => Days.between(day, today) < spans[step].days).sort()  // days that held something
    readonly property var shown: held[picked] || ({done:[], caught:[], planned:false})
    function enter() {
        panel.showing = name; step = 0; say = past ? "" : "Looking back…";
        let turn = ++turns;
        panel.callHome(["look-back"], null, "Couldn't read what was before.", r => {
            if (turn !== turns) return;
            say = r.ok ? "" : r.error;
            if (r.ok) { past = r; settle() }
        });
    }
    function settle() { if (picked === "" || Days.between(picked, today) >= spans[step].days) picked = full.length ? full[full.length - 1] : today }
    function away(by) { let next = Math.max(0, Math.min(spans.length - 1, step + by)); if (next === step) return false; step = next; settle(); return true }
    function walk(by) { let next = by < 0 ? full.filter(d => d < picked).pop() : full.find(d => d > picked) || (picked < today ? today : ""); if (next) picked = next }
    function key(event) {
        if (event.key === Qt.Key_Down) away(1);
        else if (event.key === Qt.Key_Up) { if (!away(-1)) return }  // from the nearest step, up leads to NOW
        else if (event.key === Qt.Key_Left || event.key === Qt.Key_Right) walk(event.key === Qt.Key_Left ? -1 : 1);
        else return;
        event.accepted = true;
    }
    // --- pictures: today ends at the right edge
    function paint(W, H) {
        const far = 1 / (1 + .35 * Math.log(drawn)), small = H / 62 * (.45 + .55 * far), one = W / drawn, lights = [], stars = [];
        for (let day in held) {
            const back = Days.between(day, today); if (back >= drawn) continue;
            const x = W - (back + .5) * one;
            if (held[day].done.length) lights.push([x, Math.max(2.5, Math.min(15, one * .45))]);
            held[day].caught.forEach((_, k) => stars.push(Math.round(x + (k % 3 - 1) * Math.min(6, one / 5)) + "," + (4 + (back * 7 + k * 5) % Math.max(4, Math.round(H * .3)))));
        }
        const ridge = x => H - Math.round(Pixels.peak(Pixels.far, (W - x) / far % 291, 15) * small);
        for (const l of lights) l.push(ridge(l[0]) - l[1] * .3);  // each a small dawn behind the hills
        const lines = []; for (let y = 0; y < H; y++) lines.push(new Array(W));
        for (let x = 0; x < W; x++) {
            const u = (W - x) / far % 291, near = lights.filter(l => Math.abs(x - l[0]) < l[1] * 6);
            const behind = ridge(x), front = H - Math.round((Pixels.peak(Pixels.near, u, 9) + Pixels.trees[(x + (x >> 5)) % 8]) * small), ground = H - 5;
            for (let y = 0; y < H; y++) {
                let glow = 0; for (const l of near) glow = Math.max(glow, Math.exp(-Math.max(0, Math.hypot(x - l[0], (y - l[2]) * 1.2) - l[1] * .8) / (l[1] * 1.3)));
                let v = y >= ground ? 0 : y >= front ? 1 + glow * .7 : y >= behind ? 2 + glow * 1.6 + (y === behind ? .6 : 0) - (y - behind) / 26 : .5 + glow * 7.4;
                if (y < behind && glow < .1 && Pixels.star(x, y)) v = 3;
                lines[y][x] = Pixels.shade(v, x, y);
            }
            const day = held[Days.before(today, Math.min(Math.floor((W - 1 - x) / one), 9999))];
            if (day && day.planned) lines[H - 3][x] = 6; else if (x % 4 === 0) lines[H - 3][x] = 3;  // the path, where a day was planned
        }
        for (const s of stars) { const [x, y] = s.split(",").map(Number); if (x >= 0 && x < W && y < H) lines[y][x] = 8; if (x + 1 < W && x >= 0) lines[y][x + 1] = 7 }
        return Pixels.picture(lines);
    }
    readonly property var warmth: [1, 2, 3, 5, 8]
    function trail(glow, W) {
        const one = W / drawn, line = [];
        for (let x = 0; x < W; x++) {
            const back = Math.floor((W - 1 - x) / one);
            line.push(one >= 4 && Math.floor((W - 2 - x) / one) !== back && x < W - 1 ? 0 : warmth[glow[glow.length - 1 - back] || 0]);
        }
        return Pixels.picture([line, line, line]);
    }
    // Names below the days: each day, each Monday or each month, whichever fits what is in sight.
    readonly property var marks: {
        let found = [], days = past ? Math.round(drawn) : 0, format = (d, f) => Days.fromIso(d).toLocaleDateString(Qt.locale("en_GB"), f).toUpperCase();
        for (let back = days - 1; back >= 0; back--) {
            let day = Days.before(today, back), date = Days.fromIso(day);
            if (days <= 10) found.push({back:back, text:back ? format(day, "ddd d") : "TODAY"});
            else if (days <= 60 ? date.getDay() === 1 : date.getDate() === 1) found.push({back:back, text:format(day, days <= 60 ? "d MMM" : "MMM")});
        }
        return found;
    }

    RowLayout {
        Layout.fillWidth: true; spacing: 8
        Glow { Layout.fillWidth: true; size: 32; color: Theme.p.hi; text: view.say !== "" ? view.say : "Where you come from" }
        Repeater { model: view.spans; Key { required property var modelData; required property int index; label: modelData.name; picked: view.step === index; onPressed: { view.step = index; view.settle() } } }
    }
    ColumnLayout {
        visible: view.past !== null; Layout.fillWidth: true; spacing: 5
        Small { visible: !!view.past && view.past.direction.length > 0; text: "AND WHERE YOU ARE GOING" }
        Repeater { model: view.past ? view.past.direction : []; Line { required property string modelData; Layout.fillHeight: false; text: modelData } }
        RowLayout {
            visible: !!view.past && view.past.direction.length === 0; spacing: 14
            Small { text: "Where you are going is not in your goals note yet." }
            Key { label: "TALK ABOUT IT"; onPressed: view.talk() }
        }
    }
    Item {
        id: field
        visible: view.past !== null; Layout.fillWidth: true; implicitHeight: lanes.y + lanes.implicitHeight
        readonly property real one: width / view.sight
        Image { id: land; width: parent.width; height: 50 * 3; smooth: false; cache: false; retainWhileLoading: true; source: view.here && view.past && width > 0 ? view.paint(291, 50) : "" }
        Rectangle { y: land.height; width: parent.width; height: 1; color: Theme.p.line }
        Repeater {
            model: view.marks
            Small { required property var modelData; visible: modelData.back < view.sight; y: land.height + 6; x: Math.max(0, Math.min(field.width - width, field.width - (modelData.back + .5) * field.one - width / 2)); font.pixelSize: 10; text: modelData.text }
        }
        Column {
            id: lanes; y: land.height + 26; width: parent.width; spacing: 7
            Repeater {
                model: view.past ? view.past.lanes : []
                Column {
                    id: lane; required property var modelData
                    readonly property int level: modelData.glow[modelData.glow.length - 1]
                    width: parent.width; spacing: 1
                    Item {
                        width: parent.width; height: 22
                        Glow { size: 20; text: lane.modelData.name; color: !lane.modelData.goal ? Theme.p.muted : lane.level > 2 ? Theme.p.hi : lane.level ? Theme.p.text : Theme.p.muted; glowing: lane.level > 1 }
                        Small { anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: lane.modelData.ahead ? "ahead: " + lane.modelData.ahead : "" }
                    }
                    Image { width: parent.width; height: 9; smooth: false; cache: false; retainWhileLoading: true; source: view.here && width > 0 ? view.trail(lane.modelData.glow, 291) : "" }
                }
            }
        }
        Rectangle { visible: view.picked !== ""; x: field.width - (Days.between(view.picked, view.today) + .5) * field.one; width: 1; height: land.height; color: Theme.p.glow; opacity: 0.8 }
        MouseArea {
            anchors.fill: parent; cursorShape: Qt.PointingHandCursor
            onClicked: mouse => { view.panel.focusKeys(); view.picked = Days.before(view.today, Math.max(0, Math.min(view.spans[view.step].days - 1, Math.floor((width - mouse.x) / field.one)))) }
            property real turned: 0
            onWheel: wheel => { turned += wheel.angleDelta.y; if (Math.abs(turned) >= 120) { view.away(turned > 0 ? -1 : 1); turned = 0 } }
        }
    }
    ColumnLayout {
        visible: view.past !== null && view.picked !== ""; Layout.fillWidth: true; spacing: 4
        RowLayout {
            Layout.fillWidth: true
            Glow { Layout.fillWidth: true; size: 24; color: Theme.p.hi; text: view.picked === view.today ? "Today" : Days.longWhen(view.picked) }
            Small { text: view.shown.planned ? "planned" : "" }
        }
        Repeater {
            model: view.shown.done.slice(0, view.whole ? undefined : 5)
            RowLayout { id: done; required property var modelData; Layout.fillWidth: true; spacing: 10; Glow { text: "✓ " + done.modelData.title; size: 21; elide: Text.ElideRight; Layout.maximumWidth: view.width - 220; color: doneMouse.containsMouse ? Theme.p.hi : Theme.p.text
                MouseArea { id: doneMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { view.panel.focusKeys(); view.panel.bring({note:done.modelData.path}) } } } Small { text: done.modelData.goals.join(", ") } }
        }
        Repeater {
            model: view.shown.caught.slice(0, view.whole ? undefined : 3)
            Small {
                id: star; required property var modelData
                Layout.fillWidth: true; elide: Text.ElideRight; font.pixelSize: 13; color: starMouse.containsMouse ? Theme.p.hi : Theme.p.read; text: "✦ " + modelData.text
                MouseArea { id: starMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { view.panel.focusKeys(); view.thought(star.modelData.id) } }
            }
        }
        Small { readonly property int more: Math.max(0, view.shown.done.length - 5) + Math.max(0, view.shown.caught.length - 3); visible: more > 0; color: restMouse.containsMouse ? Theme.p.hi : Theme.p.muted; text: view.whole ? "fewer ▴" : more + " more ▸"
            MouseArea { id: restMouse; anchors.fill: parent; anchors.margins: -5; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { view.panel.focusKeys(); view.whole = !view.whole } } }
        Small { visible: view.shown.done.length + view.shown.caught.length === 0; font.pixelSize: 13; text: "Nothing was marked finished on this day." }
    }
    Item { Layout.fillHeight: true }
    RowLayout {  // his voice, a recording for each month (ADR 0026)
        id: voice
        readonly property var kept: view.panel.viewData && view.panel.viewData.aloud ? view.panel.viewData.aloud.kept : []
        property string heard: ""     // what is being played, or was last
        property bool sure: false     // DELETE was pressed once
        visible: kept.length > 0; Layout.fillWidth: true; spacing: 8
        Small { text: "HEAR YOURSELF" }
        Repeater {
            model: voice.kept.slice(-6)
            Key { required property var modelData; label: modelData.language.toUpperCase() + " · " + modelData.label; picked: voice.heard === modelData.id; filled: picked && player.running
                onPressed: { let again = picked && player.running; player.running = false; voice.heard = modelData.id; voice.sure = false; if (!again) Qt.callLater(() => { player.command = [view.panel.dayer, "play", voice.heard]; player.running = true }) } }
        }
        Quiet { visible: voice.kept.some(r => r.id === voice.heard); label: voice.sure ? "really delete it?" : "delete"
            onPressed: { if (!voice.sure) { voice.sure = true; return } player.running = false; view.panel.callDay(["drop", voice.heard], null, "Couldn't delete it.", r => { voice.heard = ""; voice.sure = false; if (!r.ok) view.panel.say(r.error); view.panel.refresh() }) } }
        Item { Layout.fillWidth: true }
        Process { id: player }
        Connections { target: view; function onHereChanged() { if (!view.here) player.running = false } }
        Connections { target: view.panel; function onShownChanged() { if (!view.panel.shown) player.running = false } }
    }
    RowLayout {  // at most once in seven days (ADR 0021)
        id: helped
        readonly property int times: view.panel.viewData ? view.panel.viewData.paused : 0
        function said(answer) { view.panel.callHome(["pause-helped", answer], null, "", () => view.panel.refresh()) }
        visible: times > 0; Layout.fillWidth: true; spacing: 8
        Told { Layout.fillWidth: true; text: "The pause came up " + (helped.times === 1 ? "once" : helped.times + " times") + " in the last seven days. Did it help you?" }
        Key { label: "YES"; onPressed: helped.said("yes") }
        Key { label: "NOT REALLY"; onPressed: helped.said("no") }
        Key { label: "SKIP"; onPressed: helped.said("skipped") }
    }
    RowLayout {
        visible: view.past !== null; spacing: 22
        Quiet { letter: "↓"; label: "further away"; visible: view.step < view.spans.length - 1; onPressed: view.away(1) }
        Quiet { letter: "↑"; label: view.step ? "closer" : "back to now"; onPressed: { if (!view.away(-1)) view.panel.showing = "now" } }
        Quiet { letter: "← →"; label: "days that held something"; onPressed: view.walk(-1) }
    }
}
