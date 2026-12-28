import QtQuick
import QtQuick.Layouts

// NOW: one thing and one button (docs/features/home.md). Everything else is in the rooms around it.
Room {
    id: view
    name: "now"; door: "NOW"; fills: true; learns: true
    property string picked: ""     // the task that was asked for instead of the first; "" = the first
    property string detailed: ""
    readonly property var home: panel.viewData
    readonly property bool trouble: panel.crashed || (!!home && home.state === "incomplete")
    readonly property var todays: home ? home.today.rows.map((r, k) => Object.assign({n:k + 1}, r)).filter(r => r.status !== "done" && !r.finished) : []
    // What can be offered, in this order: where he was, what is planned for now, the rest of today, the loose ends.
    readonly property var offers: {
        if (!home || trouble || panel.problems) return [];
        let found = [], place = panel.onTask || panel.placeTask;
        let add = (kind, rows) => { for (let r of rows) if (!found.some(o => o.row.id === r.id)) found.push({kind:kind, row:r}) };
        if (panel.placeTop) add("place", [place]);
        add("now", home.now.filter(r => !r.finished));
        add("today", todays);
        if (place) add("place", [place]);
        add("loose", home.loose.rows);
        return found;
    }
    // Two things planned for the same time stay a question.
    readonly property bool asks: !panel.placeTop && offers.filter(o => o.kind === "now").length > 1
    readonly property bool ending: panel.isEvening && panel.lateNow() && !panel.onTask && !!home && !["now", "choose"].includes(home.state)
    readonly property bool plain: !asks && !ending && offers.length > 0 && offers[0].kind !== "loose"
    readonly property var offer: offers.find(o => o.row.id === picked) || (plain ? offers[0] : null)
    readonly property var askRow: offer && !panel.onTask && offer.row.prepare && offer.row.prepare.allowed === null ? offer.row : null
    readonly property var after: asks && !offer ? [] : todays.filter(r => !offer || r.id !== offer.row.id)
    function reset() { picked = ""; detailed = "" }
    // Round and round, past what is shown without being asked.
    function another() {
        let i = offer ? offers.indexOf(offer) + 1 : 0;
        picked = i < offers.length ? offers[i].row.id : "";
    }
    function toggleDetails() { if (offer) detailed = detailed === offer.row.id ? "" : offer.row.id }
    function planNext() { panel.planDay(panel.homeNow >= panel.hours.night) }  // after midnight the next day has begun
    function key(event) {
        let typed = event.text;
        if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
            if (offer) card.item.press(); else if (ending) panel.closeDay(); else if (!asks && home && !trouble && !panel.problems) { if (home.closed) planNext(); else panel.plan() }
        }
        else if (typed === "x") another();
        else if (typed === "d") toggleDetails();
        else if (typed === "o" && offer) panel.action("open", offer.row);
        else if (typed === "l" && offer && offer.kind === "loose") panel.action("let-go", offer.row);
        else if (typed === "s" && panel.onTask) panel.stopHere();
        else if (typed === "f" && panel.onTask) panel.finishTask();
        else if (typed === "n" && (panel.onTask || panel.placeTask)) panel.carryOn();
        else return;
        event.accepted = true;
    }
    Landscape {
        hours: view.panel.hours
        Layout.fillWidth: true; Layout.bottomMargin: -4; rows: 62; now: view.panel.homeNow
        fire: !view.panel.placeTask ? -1 : view.panel.placeTask.at ? Days.minutesOf(view.panel.placeTask.at) : view.panel.homeNow - 20
        flags: !view.home ? [] : view.home.today.rows.map((r, k) => ({at:Days.minutesOf(r.time === "—" ? "" : r.time), dur:r.estimate, n:k + 1, mine:true, picked:false, past:r.status === "done" || Days.minutesOf(r.time) + (r.estimate || 15) < view.panel.homeNow})).filter(f => f.at >= 0)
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
        Repeater { model: view.panel.problems ? view.panel.problems.failed : []; Small { required property var modelData; text: "Couldn't open " + modelData.label } }
        Small { visible: !!view.panel.problems && view.panel.problems.workspace_failed; text: "Couldn't switch the workspace; opened here instead." }
        RowLayout { spacing: 8; Key { visible: !!view.panel.problems && view.panel.problems.failed.length > 0; label: "RETRY"; onPressed: view.panel.action("retry", {id:view.panel.problemId}, view.panel.problems.failed.map(x => x.index)) } Key { label: "CLOSE"; onPressed: view.panel.hidePanel() } }
    }
    Loader {
        id: card
        active: view.offer !== null; visible: active; Layout.fillWidth: true; opacity: view.panel.reading ? 0.7 : 1
        sourceComponent: Component { TaskCard {
            panel: view.panel; kind: view.offer ? view.offer.kind : ""; row: view.offer ? view.offer.row : ({id:"", title:""})
            detailed: view.detailed === row.id; more: view.offers.length > 1 || !view.plain
            onAnother: view.another()
            onDetails: view.toggleDetails()
        } }
    }
    ColumnLayout {  // nothing to begin with: a question, or the edge of the day
        visible: !view.offer && !view.trouble && !view.panel.problems && !!view.home; Layout.fillWidth: true; spacing: 10
        RowLayout {
            Layout.fillWidth: true; spacing: 22
            Glow { Layout.fillWidth: true; size: 36; color: Theme.p.hi; text: view.asks ? "Two things are scheduled now" : view.ending ? "How did the day go?" : view.home && view.home.closed ? "That's it for today" : "Nothing scheduled today" }
            Key { visible: !view.asks; big: true; filled: true; letter: "↵"; label: view.ending ? "CLOSE THE DAY" : view.home && view.home.closed ? "PLAN TOMORROW" : "PLAN THE DAY"; onPressed: { if (view.ending) view.panel.closeDay(); else if (view.home.closed) view.planNext(); else view.panel.plan() } }
        }
        Repeater {
            model: view.asks ? view.offers.filter(o => o.kind === "now") : []
            RowLayout {
                id: either; required property var modelData; Layout.fillWidth: true; spacing: 14
                ColumnLayout { Layout.fillWidth: true; spacing: 3; Glow { Layout.fillWidth: true; elide: Text.ElideRight; text: either.modelData.row.title; size: 28; color: Theme.p.hi } Small { text: [either.modelData.row.when, either.modelData.row.project].filter(x => x).join(" · ") } }
                Key { big: true; label: either.modelData.row.action === "start" ? "▶ START" : "OPEN"; onPressed: view.panel.action(either.modelData.row.action === "start" ? "start" : "open", either.modelData.row) }
            }
        }
        Quiet { visible: view.offers.length > 0 && !(view.home && view.home.closed); letter: "x"; label: view.asks ? "one at a time" : "just give me one thing"; onPressed: view.another() }
    }
    RowLayout {
        visible: view.panel.placeSay !== ""; Layout.fillWidth: true
        Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: view.panel.placeSay; size: 22; color: Theme.p.hi }
        Key { visible: view.panel.placeUndo; label: "UNDO"; onPressed: view.panel.setPlace(["undo-place"], null, "Undone.", false) }
    }
    Loader { active: view.askRow !== null && view.panel.preparing === "" && view.panel.kept === "" && view.panel.learning === null; visible: active; Layout.fillWidth: true; sourceComponent: Component { PrepareAsk { panel: view.panel; row: view.askRow || ({id:"", title:"", prepare:{language:""}}) } } }
    Told { visible: view.panel.prepareSay !== ""; text: view.panel.prepareSay }
    Loader { active: view.here && view.panel.shown && view.panel.learning !== null; visible: active; Layout.fillWidth: true; sourceComponent: Component { Choice { panel: view.panel } } }
    RowLayout {
        visible: view.panel.kept !== ""; Layout.fillWidth: true
        ColumnLayout {
            Layout.fillWidth: true; spacing: 4
            Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: view.panel.kept; size: 22; color: Theme.p.hi }
            Line { visible: view.panel.keptLine !== ""; text: view.panel.keptLine }
        }
        Key { visible: view.panel.keptNext !== ""; label: view.panel.keptNext; onPressed: view.panel.planNext() }
        Key { visible: view.panel.keptUndo; label: "UNDO"; onPressed: view.panel.undoDay() }
    }
    Item { Layout.fillHeight: true }
    ColumnLayout {
        visible: view.after.length > 0; Layout.fillWidth: true; spacing: 0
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
        Small { visible: more > 0; Layout.leftMargin: 10; Layout.topMargin: 3; readonly property int more: Math.max(0, view.after.length - 3) + (view.home ? view.home.today.more : 0); text: more + " more today" }
    }
    RowLayout {
        visible: view.panel.moments.length > 0; Layout.fillWidth: true; spacing: 8
        Small { text: "LISTEN" }
        Repeater { model: view.panel.moments; Key { required property var modelData; label: modelData.label; filled: view.panel.listening === modelData.id; onPressed: view.panel.listen(modelData.id) } }
        Item { Layout.fillWidth: true }
        Key { visible: view.panel.isEvening && !view.ending && view.panel.kept === ""; label: "CLOSE THE DAY"; letter: "e"; onPressed: view.panel.closeDay() }
    }
}
