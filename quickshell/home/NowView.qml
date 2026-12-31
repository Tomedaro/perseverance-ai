import QtQuick
import QtQuick.Layouts

// NOW: one thing and one button (docs/features/home.md). Everything else is in the rooms around it.
Room {
    id: view
    name: "now"; door: "NOW"; fills: true; learns: true
    property string picked: ""     // the task that was asked for instead of the first; "" = the first
    property string detailed: ""
    property bool small: false     // he is tired: one small thing at a time
    readonly property var home: panel.viewData
    readonly property bool trouble: panel.crashed || (!!home && home.state === "incomplete")
    readonly property var todays: home ? home.today.map((r, k) => Object.assign({n:k + 1}, r)).filter(r => r.status !== "done") : []
    // What can be offered, in this order: where he was, what is planned for now, the rest of today, the loose ends.
    readonly property var offers: {
        if (!home || trouble || panel.problems) return [];
        if (panel.atRest && picked === "") return [];
        let found = [], place = panel.onTask || panel.placeTask;
        if (small && !panel.onTask) return home.small.map(s => ({kind:"small", whole:s.whole, row:home.today.concat(home.loose).find(r => r.id === s.id)})).filter(o => o.row);
        let add = (kind, rows) => { for (let r of rows) if (!found.some(o => o.row.id === r.id)) found.push({kind:kind, row:r}) };
        if (panel.placeTop) add("place", [place]);
        add("now", home.now);
        add("today", todays);
        if (place) add("place", [place]);
        add("loose", home.loose);
        return found;
    }
    // Two things planned for the same time stay a question.
    readonly property bool asks: !panel.placeTop && offers.filter(o => o.kind === "now").length > 1
    readonly property bool plain: !asks && offers.length > 0 && offers[0].kind !== "loose"
    readonly property var offer: offers.find(o => o.row.id === picked) || (plain ? offers[0] : null)
    readonly property var askRow: offer && !small && !panel.onTask && offer.row.prepare && offer.row.prepare.allowed === null ? offer.row : null
    readonly property var after: asks && !offer ? [] : todays.filter(r => !offer || r.id !== offer.row.id)
    // A letter whose day has come. Not while he works, rests or is tired: it waits.
    readonly property var due: home && home.letters && !trouble && !panel.problems && !panel.onTask && !panel.atRest && !small ? home.letters.due : []
    property string unsealed: ""   // the letter he opened
    // The words he planted in the lab ask back: under the same conditions, and after the letters.
    readonly property bool tested: !!home && !!home.lab && home.lab.test && !due.length && !trouble && !panel.problems && !panel.onTask && !panel.atRest && !small
    signal test()
    readonly property bool reads: due.length > 0 && unsealed === due[0].id
    property string turning: ""    // the one being written; a second press would be about the next
    function turn(end) {
        if (!reads || turning === unsealed) return;
        turning = unsealed;
        panel.callHome(["letter-turn", unsealed, end], null, "Couldn't save that. Try again.", r => { panel.say(r.ok ? r.said : r.error, r.ok ? unturn : null); if (!r.ok) turning = ""; panel.refresh() });
    }
    function unturn() { panel.callHome(["letter-undo"], null, "Couldn't take that back.", r => { panel.say(r.ok ? r.said : r.error); turning = ""; panel.refresh() }) }
    function reset() { picked = ""; detailed = ""; small = false; unsealed = "" }
    function oneSmall() { small = true; picked = ""; detailed = "" }
    // Round and round, past what is shown without being asked.
    function another() {
        let i = offer ? offers.indexOf(offer) + 1 : 0;
        picked = i < offers.length ? offers[i].row.id : "";
    }
    function toggleDetails() { if (offer) detailed = detailed === offer.row.id ? "" : offer.row.id }
    function key(event) {
        let typed = event.text;
        if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
            if (offer) card.item.press(); else if (!asks && home && !trouble && !panel.problems) { if (panel.atRest) panel.rest(false); else if (home.small.length) oneSmall(); else panel.rest(true) }
        }
        else if (typed === "i" && due.length && !reads) unsealed = due[0].id;
        else if (reads && (typed === "y" || typed === "n")) turn(typed === "y" ? "yes" : "no");
        else if (typed === "f" && tested) test();
        else if (typed === "x" && !panel.atRest) another();
        else if (typed === "e" && !panel.onTask && home && home.small.length) oneSmall();
        else if (typed === "r" && !panel.onTask && home) panel.rest(!panel.atRest);
        else if (typed === "m") toggleDetails();
        else if (typed === "d" && panel.onTask && offer && offer.row.id === panel.onTask.id) panel.finishTask();
        else if (typed === "s" && panel.onTask) panel.stopHere();
        else if (typed === "n" && (panel.onTask || panel.placeTask)) panel.carryOn();
        else if (!offer || !panel.taskKey(typed, offer.row)) return;
        event.accepted = true;
    }
    Landscape {
        hours: view.panel.hours
        Layout.fillWidth: true; Layout.bottomMargin: -4; rows: 62; now: view.panel.homeNow
        fire: !view.panel.placeTask ? -1 : view.panel.placeTask.at ? Days.minutesOf(view.panel.placeTask.at) : view.panel.homeNow - 20
        flags: !view.home ? [] : view.home.today.map((r, k) => ({at:Days.minutesOf(r.time === "—" ? "" : r.time), dur:r.estimate, n:k + 1, mine:true, picked:false, past:r.status === "done" || Days.minutesOf(r.time) + (r.estimate || 15) < view.panel.homeNow})).filter(f => f.at >= 0)
    }
    Small { visible: !!view.home && view.home.odd !== "" && !view.panel.crashed; Layout.fillWidth: true; wrapMode: Text.Wrap; text: view.home ? view.home.odd : "" }
    RowLayout {
        visible: view.trouble; Layout.fillWidth: true; spacing: 22
        Glow { Layout.fillWidth: true; text: view.panel.crashed ? "Perseverance couldn't start its engine." : view.home && view.home.message ? view.home.message : ""; size: 30; color: Theme.p.hi; wrapMode: Text.Wrap }
        Key { big: true; label: "RETRY"; onPressed: view.panel.refresh() }
    }
    ColumnLayout {
        visible: view.panel.problems !== null; Layout.fillWidth: true
        Glow { text: "STARTED, WITH PROBLEMS"; size: 30; color: Theme.p.hi }
        Small { visible: text !== ""; font.pixelSize: 13; color: Theme.p.read; text: view.panel.problems && view.panel.problems.title || "" }
        Repeater { model: view.panel.problems ? view.panel.problems.failed : []; Small { required property var modelData; text: "Couldn't open " + modelData.label } }
        Small { visible: !!view.panel.problems && view.panel.problems.workspace_failed; text: "Couldn't switch the workspace; opened here instead." }
        RowLayout { spacing: 8; Key { visible: !!view.panel.problems && view.panel.problems.failed.length > 0; label: "RETRY"; onPressed: view.panel.action("retry", {id:view.panel.problemId}, view.panel.problems.failed.map(x => x.index)) } Key { label: "GO ON WITHOUT IT"; onPressed: view.panel.hidePanel() } }
    }
    Loader {
        id: card
        active: view.offer !== null; visible: active; Layout.fillWidth: true; opacity: view.panel.reading ? 0.7 : 1
        sourceComponent: Component { TaskCard {
            panel: view.panel; kind: view.offer ? view.offer.kind : ""; whole: !view.offer || view.offer.whole !== false; row: view.offer ? view.offer.row : ({id:"", title:""})
            detailed: view.detailed === row.id; more: view.offers.length > 1 || !view.plain
            onAnother: view.another()
            onDetails: view.toggleDetails()
        } }
    }
    ColumnLayout {  // nothing to begin with: that is fine, and so is one small thing, and so is rest
        visible: !view.offer && !view.trouble && !view.panel.problems && !!view.home; Layout.fillWidth: true; spacing: 12
        readonly property bool some: !!view.home && view.home.small.length > 0
        id: open
        Glow { Layout.fillWidth: true; size: 36; color: Theme.p.hi; text: view.asks ? "Two things are scheduled now" : view.panel.atRest ? "Resting." : "Nothing is planned. That's fine." }
        Told { visible: view.panel.atRest; text: "Nothing is asked of you until the morning." }
        RowLayout {
            visible: !view.asks; spacing: 10
            Key { visible: open.some && !view.panel.atRest; big: true; filled: true; letter: "↵"; label: "ONE SMALL THING"; onPressed: view.oneSmall() }
            Key { visible: !view.panel.atRest; big: true; filled: !open.some; letter: "r"; label: view.panel.isEvening ? "RESTING TONIGHT" : "RESTING TODAY"; onPressed: view.panel.rest(true) }
            Key { visible: view.panel.atRest; big: true; letter: "↵"; label: "I'M BACK"; onPressed: view.panel.rest(false) }
        }
        Repeater {
            model: view.asks ? view.offers.filter(o => o.kind === "now") : []
            RowLayout {
                id: either; required property var modelData; Layout.fillWidth: true; spacing: 14
                ColumnLayout { Layout.fillWidth: true; spacing: 3; Glow { Layout.fillWidth: true; elide: Text.ElideRight; text: either.modelData.row.title; size: 28; color: Theme.p.hi } Small { text: [either.modelData.row.when, either.modelData.row.project].filter(x => x).join(" · ") } Line { visible: !!either.modelData.row.line; text: either.modelData.row.line || "" } }
                Key { big: true; label: either.modelData.row.action === "start" ? "▶ START" : "OPEN"; onPressed: view.panel.action(either.modelData.row.action === "start" ? "start" : "open", either.modelData.row) }
            }
        }
        Quiet { visible: view.asks; letter: "x"; label: "one at a time"; onPressed: view.another() }
    }
    Loader {
        active: view.due.length > 0; visible: active; Layout.fillWidth: true
        sourceComponent: Component { LetterCard { row: view.due[0] || ({id:"", text:"", made:"", size:0, sure:""}); others: view.due.length - 1; open: view.reads; onBroken: view.unsealed = row.id; onTurned: end => view.turn(end) } }
    }
    RowLayout {
        visible: view.tested; Layout.fillWidth: true; spacing: 14
        Glow { text: "Eight French words ask what you still know."; size: 24; color: Theme.p.hi }
        Key { label: "TWO MINUTES"; letter: "f"; onPressed: view.test() }
        Item { Layout.fillWidth: true }
    }
    RowLayout {
        visible: view.panel.placeSay !== ""; Layout.fillWidth: true
        Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: view.panel.placeSay; size: 22; color: Theme.p.hi }
        Key { visible: view.panel.placeUndo !== ""; label: "UNDO"; onPressed: view.panel.undoPlace() }
    }
    Loader { active: view.askRow !== null && view.panel.preparing === "" && view.panel.learning === null; visible: active; Layout.fillWidth: true; sourceComponent: Component { PrepareAsk { panel: view.panel; row: view.askRow || ({id:"", title:"", prepare:{language:""}}) } } }
    Told { visible: view.panel.prepareSay !== ""; text: view.panel.prepareSay }
    Loader { active: view.here && view.panel.shown && view.panel.learning !== null; visible: active; Layout.fillWidth: true; sourceComponent: Component { Choice { panel: view.panel } } }
    Item { Layout.fillHeight: true }
    ColumnLayout {
        visible: view.after.length > 0 && !view.small && !view.panel.atRest; Layout.fillWidth: true; spacing: 0
        Small { Layout.bottomMargin: 5; text: view.offer && view.offer.kind === "loose" ? "TODAY" : "AFTER THAT" }
        Repeater {
            model: view.after.slice(0, 3)
            Rectangle {
                id: later; required property var modelData
                Layout.fillWidth: true; implicitHeight: 32; color: laterMouse.containsMouse ? Theme.p.selected : "transparent"
                Rectangle { width: parent.width; height: 1; color: Theme.p.border }
                RowLayout {
                    anchors { fill: parent; leftMargin: 10; rightMargin: 10 } spacing: 10
                    Small { Layout.preferredWidth: 46; text: later.modelData.time; font.pixelSize: 13; color: Theme.p.read }
                    Flag { n: later.modelData.n; mine: true }
                    Glow { Layout.fillWidth: true; text: later.modelData.title; elide: Text.ElideRight; size: 22 }
                    Small { visible: text !== ""; color: Theme.p.hi; text: view.panel.readyMark(later.modelData) }
                    Small { text: later.modelData.estimate ? Days.lengthOf(later.modelData.estimate) : "" }
                }
                MouseArea { id: laterMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { view.panel.focusKeys(); view.picked = later.modelData.id } }
            }
        }
        Small { visible: more > 0; Layout.leftMargin: 10; Layout.topMargin: 3; readonly property int more: Math.max(0, view.after.length - 3); text: more + " more today" }
    }
    RowLayout {
        Layout.fillWidth: true; spacing: 8
        Small { visible: view.panel.moments.length > 0; text: "LISTEN" }
        Repeater { model: view.panel.moments; Key { required property var modelData; label: modelData.label; filled: view.panel.listening === modelData.id; onPressed: view.panel.listen(modelData.id) } }
        Item { Layout.fillWidth: true }
        Quiet { visible: !!view.offer && !view.small && !view.panel.onTask && !!view.home && view.home.small.length > 0; letter: "e"; label: "tired? something small"; onPressed: view.oneSmall() }
        Quiet { Layout.leftMargin: 14; visible: !!view.offer && !view.panel.onTask; letter: "r"; label: "resting"; onPressed: view.panel.rest(true) }
    }
}
