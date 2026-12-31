import Quickshell.Io
import QtQuick
import QtQuick.Layouts

// Thoughts caught on the phone or here, each with one short answer (change 0018). The engine owns the files; this shows
// them and passes on what was pressed.
ColumnLayout {
    id: view
    required property var panel  // shell.qml, which holds what the rooms share and calls the engines
    required property var list   // CaughtRoom.qml, which holds the selection
    readonly property int fresh: thoughts ? thoughts.rows.filter(r => ["ready", "plan"].includes(r.state)).length : 0
    readonly property bool idle: !caughtProcess.running && !unread
    property var thoughts: null         // the Catch view (change 0018); null = not read yet
    property bool unread: false  // another read was asked for while one was running
    property string opened: ""    // the thought shown in full
    property string deleting: ""      // DELETE was pressed once
    property bool earlierShown: false
    property string backing: ""       // the answer he says back: it goes away until he has (lab.py)
    property string backed: ""        // his own words for it, only here
    readonly property bool backs: !!panel.viewData && !!panel.viewData.lab && panel.viewData.lab.on.includes("bike")
    property string guessing: ""      // what he is typing before he sees an answer; the rows may be rebuilt meanwhile
    // The open plan card (change 0019). planDay: "" = no day, "?" = its day has passed and a new one is needed.
    property string planFor: ""       // a remark whose ADD TO PLAN was pressed
    property string planDay: ""
    property string planTime: ""
    property int planWeek: 0          // the first day shown, counted from today
    readonly property var planTimes: [["MORNING", panel.hours.parts.morning], ["AFTERNOON", panel.hours.parts.afternoon], ["EVENING", panel.hours.parts.evening], ["NO TIME", ""]]
    // An answer that was just opened counts as read at once, but keeps its place while it is open.
    readonly property var rows: !thoughts ? [] : thoughts.rows.concat(thoughts.earlier.filter(r => r.id === opened))
        .sort((a, b) => b.at - a.at).concat(earlierShown ? thoughts.earlier.filter(r => r.id !== opened) : [])
    function sayBack(row, how) {
        panel.callHome(["lab-back", "--", row.id, how], null, "Couldn't save that. Try again.", r => { if (!r.ok) { panel.say(r.error); return } backing = ""; panel.say("Noted."); panel.refresh() });
    }
    function reset() { backing = ""; opened = ""; deleting = ""; earlierShown = false }
    function read() {
        if (caughtProcess.running) { unread = true; return }
        caughtProcess.running = true;
    }
    function toggle(row) {
        deleting = ""; planFor = ""; guessing = ""; backing = "";
        opened = opened === row.id ? "" : row.id;
        if (row.plan) draftPlan(row);
        if ((row.state === "ready" && !row.asks) || (row.state === "plan" && opened === row.id)) act(["read", row.id]);
        // Closing a read thought folds it into "earlier"; keep the selection on something that exists.
        Qt.callLater(() => list.select(row.id));
    }
    function remove(row) {
        if (deleting !== row.id) { deleting = row.id; return }
        deleting = ""; opened = ""; act(["delete", row.id]);
    }
    function choosing(row) { return row.state === "plan" || (planFor === row.id && ["ready", "read"].includes(row.state)) }
    function pickDay(day) { planDay = day; if (day.length === 10) planWeek = Math.floor(Days.daysTo(day) / 7) * 7 }
    function draftPlan(row) { planTime = row.plan.time; planWeek = 0; pickDay(row.plan.day !== "" && Days.daysTo(row.plan.day) < 0 ? "?" : row.plan.day) }
    function addPlan(row) {
        if (planDay === "?" || (planDay !== "" && Days.daysTo(planDay) < 0)) { panel.say("Pick a day first."); return }
        act(["plan", row.id, planDay === "" ? "someday" : planDay + (planTime ? "T" + planTime.replace(":", "") : "")].concat(row.clash ? ["--new"] : []));
    }
    // Any thought can become a task, as in the attic: on the day its words named, else among the loose ends.
    function canBeTask(row) { return !row.plan && ["ready", "read", "waiting", "failed", "link"].includes(row.state) }
    function makeTask(row) {
        panel.call([panel.catcher, "decide"], {what:"plan", id:row.id}, "That couldn't become a task.", r => {
            panel.say(r.ok ? r.said : r.error, r.ok ? notTask : null);
            if (r.ok) opened = "";
            read(); panel.refresh();
        });
    }
    function notTask() { panel.call([panel.catcher, "undecide"], null, "Couldn't take that back.", r => { panel.say(r.ok ? r.said : r.error); read(); panel.refresh() }) }
    // Keys on an open card: ← → day, t time, a add.
    function key(event) {
        let s = list.selected;
        if (!s || s.kind !== "caught" || opened !== s.row.id || !choosing(s.row)) return false;
        if (event.key === Qt.Key_Left || event.key === Qt.Key_Right) {
            let n = (planDay.length === 10 ? Days.daysTo(planDay) : -1) + (event.key === Qt.Key_Right ? 1 : -1);
            pickDay(n < 0 ? "" : Days.iso(Days.dayAt(n)));
        } else if (event.text === "t") planTime = planTimes[(planTimes.findIndex(t => t[1] === planTime) + 1) % 4][1];
        else if (event.text === "a") addPlan(s.row);
        else return false;
        return true;
    }
    // `line`: the field the text came from; it keeps the text until it is safely stored.
    function act(args, text, line) {
        panel.call([panel.catcher].concat(args), text || "", "Couldn't save that. Try again.", r => {
            if (!r.ok) panel.say(r.error);
            else if (line) line.stored(text);
            else if (args[0] === "plan") panel.refresh();
            read();
        });
    }
    function guess(row, text) { if (text.trim() !== "") act(["guess", row.id], text) }
    function add(text, line) { if (text.trim() !== "") act(line.hidden ? ["add", "--private"] : ["add"], text, line) }
    Timer { interval: 3000; repeat: true; running: panel.shown && !!view.thoughts && view.thoughts.rows.some(r => ["waiting", "adding"].includes(r.state)); onTriggered: view.read() }
    Process {
        id: caughtProcess
        property string line: ""
        property string shownLine: ""  // an unchanged view is not assigned again, so rows are not rebuilt under the pointer
        command: [panel.catcher, "view"]
        stdout: SplitParser { onRead: data => { caughtProcess.line = data } }
        onStarted: line = ""
        onExited: (code, status) => {
            let found = null; try { found = JSON.parse(line) } catch (e) {}
            if (code !== 0 || !found || found.version !== 1) panel.say(found && found.error ? found.error : "Couldn't read your caught thoughts.");
            else if (line !== shownLine) { shownLine = line; view.thoughts = found }
            if (view.unread) { view.unread = false; Qt.callLater(() => view.read()) }
        }
    }
    spacing: 4
    Kicker {
        readonly property int ready: view.thoughts ? view.thoughts.rows.filter(r => r.state === "ready").length : 0
        readonly property int waiting: view.thoughts ? view.thoughts.rows.filter(r => r.state === "waiting").length : 0
        readonly property int plans: view.thoughts ? view.thoughts.rows.filter(r => r.state === "plan").length : 0
        label: "CAUGHT"
        side: [plans ? plans + (plans === 1 ? " plan to check" : " plans to check") : "", ready ? ready + (ready === 1 ? " answer ready" : " answers ready") : "", waiting ? waiting + " on the way" : ""].filter(x => x).join(" · ")
    }
    Small { visible: !!view.thoughts && !!view.thoughts.problem; text: view.thoughts && view.thoughts.problem ? view.thoughts.problem : ""; color: Theme.p.read; Layout.leftMargin: 10 }
    Small { visible: !!view.thoughts && view.rows.length === 0; Layout.leftMargin: 10; Layout.topMargin: 6; text: "Nothing is waiting here." }
    Repeater {
        model: view.rows
        Rectangle {
            id: thought; required property var modelData; required property int index
            readonly property bool picked: !!list.isSelected(modelData.id)
            onPickedChanged: if (picked) panel.reveal(thought)
            readonly property bool open: view.opened === modelData.id
            readonly property bool fresh: modelData.state === "ready" || modelData.state === "plan"
            readonly property bool choosing: view.choosing(modelData)
            // One address and nothing else: it can be opened, by him.
            readonly property string address: /^https?:\/\/\S+$/i.test(modelData.text.trim()) ? modelData.text.trim() : ""
            readonly property bool compared: !!modelData.guess && modelData.lead !== ""
            readonly property bool backing: view.backing === modelData.id
            readonly property bool hidden: backing && view.backed === ""
            readonly property bool planned: modelData.state === "adding" || modelData.state === "added"
            Layout.fillWidth: true; implicitHeight: thoughtColumn.implicitHeight
            color: open || thoughtHover.hovered || list.isSelected(modelData.id) ? Theme.p.selected : "transparent"
            HoverHandler { id: thoughtHover }
            Column {
                id: thoughtColumn; width: parent.width
                Item {
                    width: parent.width; height: thought.open ? Math.max(34, title.implicitHeight + 10) : 34
                    Rectangle { id: dot; x: 10; y: 13; width: 9; height: 9; color: thought.fresh ? Theme.p.hi : "transparent"; border.color: thought.fresh ? Theme.p.hi : Theme.p.control }
                    Glow {
                        id: title; anchors { left: dot.right; leftMargin: 12; right: status.left; rightMargin: 14; top: parent.top; topMargin: 5 }
                        text: thought.open ? thought.modelData.text : thought.modelData.text.replace(/\s+/g, " ")
                        wrapMode: thought.open ? Text.Wrap : Text.NoWrap; elide: thought.open ? Text.ElideNone : Text.ElideRight
                        size: 22; color: thought.fresh ? Theme.p.hi : Theme.p.text; glowing: thought.fresh
                    }
                    Small {
                        id: status; anchors { right: parent.right; rightMargin: 10; top: parent.top; topMargin: 10 }
                        text: ({plan: "a plan? · " + (thought.modelData.plan ? Days.shortWhen(thought.modelData.plan.day) : ""), adding: "being added to your plan", added: "in your plan · " + (thought.modelData.task ? Days.shortWhen(thought.modelData.task.scheduled) : ""), ready: thought.modelData.from + " · " + thought.modelData.when, waiting: "on the way", failed: "no answer came", read: thought.modelData.when, private: thought.modelData.when + " · private, no model gets it", link: thought.modelData.when + " · link, not sent"})[thought.modelData.state]
                    }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { panel.focusKeys(); view.toggle(thought.modelData) } }
                }
                Column {
                    visible: thought.open; x: 31; width: parent.width - 45; spacing: 8; bottomPadding: 14
                    Loader { active: thought.open && thought.choosing; visible: active; width: parent.width; sourceComponent: Component { PlanCard { section: view; row: thought.modelData } } }
                    Glow { visible: !!thought.modelData.task; text: thought.modelData.task ? Days.longWhen(thought.modelData.task.scheduled) : ""; size: 26; color: Theme.p.hi }
                    Loader {  // his guess comes first; the engine keeps the answer back until then
                        active: thought.open && !!thought.modelData.asks; visible: active; width: parent.width
                        sourceComponent: Component { Column {
                            spacing: 8
                            Glow { text: "Your answer is here. What do you think first?"; size: 22; color: Theme.p.hi }
                            CardField { id: guessed; width: parent.width; eager: false; hint: "In a few words"; Component.onCompleted: { text = view.guessing; resume() } onEdited: view.guessing = text; onEntered: view.guess(thought.modelData, text); onLeave: panel.focusKeys() }
                            Row { spacing: 8; Key { label: "SEAL MY GUESS"; filled: view.guessing.trim() !== ""; onPressed: view.guess(thought.modelData, guessed.text) } Key { label: "JUST SHOW ME"; onPressed: view.act(["read", thought.modelData.id]) } }
                        } }
                    }
                    Loader {  // the answer is away, and he says it in his own words
                        active: thought.open && thought.hidden; visible: active; width: parent.width
                        sourceComponent: Component { Column {
                            spacing: 8
                            Glow { text: "The answer is away. Say it in your own words."; size: 22; color: Theme.p.hi }
                            CardField { id: own; width: parent.width; hint: "As you would tell a friend"; onEntered: view.backed = text.trim(); onLeave: panel.focusKeys() }
                            Row { spacing: 8; Key { label: "THAT IS IT"; filled: own.text.trim() !== ""; onPressed: view.backed = own.text.trim() } Key { label: "BACK TO THE ANSWER"; onPressed: view.backing = "" } }
                        } }
                    }
                    Loader {
                        active: thought.open && thought.backing && !thought.hidden; visible: active; width: parent.width
                        sourceComponent: Component { Column {
                            spacing: 8
                            Small { text: "IN YOUR WORDS" }
                            Glow { width: parent.width; wrapMode: Text.Wrap; text: view.backed; size: 22 }
                            Row { spacing: 8; Repeater { model: [["I HAD IT", "had"], ["ONLY PARTLY", "partly"], ["NOT YET", "not"]]; Key { required property var modelData; label: modelData[0]; onPressed: view.sayBack(thought.modelData, modelData[1]) } } }
                        } }
                    }
                    Loader {  // what he thought, beside the answer
                        active: thought.open && !thought.hidden && thought.compared && !thought.choosing && !thought.planned; visible: active; width: parent.width
                        sourceComponent: Component { Column {
                            spacing: 12
                            Row {
                                width: parent.width; spacing: 24
                                Column { width: parent.width * 0.36; spacing: 6; Small { text: "YOU THOUGHT" } Glow { width: parent.width; wrapMode: Text.Wrap; text: thought.modelData.guess.text; size: 22 } }
                                Column {
                                    width: parent.width * 0.64 - 24; spacing: 6
                                    Small { text: "THE ANSWER" }
                                    Glow { width: parent.width; wrapMode: Text.Wrap; text: thought.modelData.lead; size: 22; color: Theme.p.hi }
                                    Text { width: parent.width; wrapMode: Text.Wrap; textFormat: Text.PlainText; font.family: Theme.mono; font.pixelSize: 13; lineHeight: 1.35; color: Theme.p.read; text: thought.modelData.why }
                                }
                            }
                            Row { spacing: 8; Repeater { model: [["I KNEW IT", "knew"], ["PARTLY", "partly"], ["NEW TO ME", "new"]]; Key { required property var modelData; label: modelData[0]; picked: thought.modelData.guess.turned === modelData[1]; onPressed: view.act(["turned", thought.modelData.id, modelData[1]]) } } }
                        } }
                    }
                    Glow { visible: thought.modelData.lead !== "" && !thought.hidden && !thought.compared && !thought.choosing && !thought.planned; width: parent.width; wrapMode: Text.Wrap; text: thought.modelData.lead; size: 26; color: Theme.p.hi }
                    Text {
                        width: Math.min(parent.width, 640); wrapMode: Text.Wrap; textFormat: Text.PlainText; font.family: Theme.mono; font.pixelSize: 13; lineHeight: 1.35; color: Theme.p.read; visible: text !== "" && !thought.hidden && !thought.compared && !thought.choosing
                        text: ({waiting: "Not answered yet.", failed: "The Council couldn't answer this one. Your thought is safe.", private: "Private. No model has seen this. It is on your laptop and your phone.", link: "Kept as you wrote it. No model has seen it.", adding: "Being added to your plan.", added: thought.modelData.task ? "Task: " + thought.modelData.task.title : ""})[thought.modelData.state] || thought.modelData.why
                    }
                    Small { visible: thought.address !== "" && thought.modelData.lead !== ""; text: "A guess from the address: ChatGPT did not open the page." }
                    Row {
                        spacing: 8; topPadding: 4
                        Key { visible: thought.address !== ""; label: "OPEN THE PAGE"; onPressed: panel.bring({address:thought.address}) }
                        Key { visible: thought.modelData.state === "link"; label: "ASK CHATGPT ABOUT IT"; onPressed: view.act(["ask", thought.modelData.id]) }
                        Key { visible: ["ready", "read", "added"].includes(thought.modelData.state) && !thought.modelData.asks && !thought.choosing; label: "GOT IT"; onPressed: view.toggle(thought.modelData) }
                        Key { visible: view.backs && !thought.backing && ["ready", "read"].includes(thought.modelData.state) && thought.modelData.lead !== "" && !thought.modelData.asks && !thought.choosing && thought.address === ""; label: "SAY IT BACK"; onPressed: { view.backed = ""; view.backing = thought.modelData.id } }
                        Key { visible: !!thought.modelData.plan && ["ready", "read"].includes(thought.modelData.state) && !thought.choosing; label: "ADD TO PLAN"; onPressed: { view.draftPlan(thought.modelData); view.planFor = thought.modelData.id } }
                        Key { visible: view.canBeTask(thought.modelData); label: "MAKE IT A TASK"; onPressed: view.makeTask(thought.modelData) }
                        Key { visible: !!thought.modelData.task && thought.modelData.task.uri !== ""; label: "OPEN TASK"; onPressed: panel.bring({address:thought.modelData.task.uri}) }
                        Key { visible: thought.choosing; filled: true; label: thought.modelData.clash ? "ADD WITH ITS DATE" : "ADD TO PLAN"; onPressed: view.addPlan(thought.modelData) }
                        Key { visible: thought.choosing; label: "JUST A THOUGHT"; onPressed: { view.planFor = ""; view.act(["thought", thought.modelData.id]) } }
                        Key { visible: thought.modelData.state === "failed"; label: "TRY AGAIN"; onPressed: view.act(["retry", thought.modelData.id]) }
                        Key { label: view.deleting === thought.modelData.id ? "DELETE ON BOTH?" : "DELETE"; onPressed: view.remove(thought.modelData) }
                    }
                }
            }
        }
    }
    Small {
        readonly property int folded: !view.thoughts ? 0 : view.thoughts.earlier_total - (view.earlierShown ? 0 : view.thoughts.earlier.filter(r => r.id === view.opened).length)
        visible: folded > 0; Layout.leftMargin: 10; Layout.topMargin: 2
        text: view.earlierShown ? "hide earlier ▴" : folded + " earlier ▸"
        MouseArea { anchors.fill: parent; anchors.margins: -5; cursorShape: Qt.PointingHandCursor; onClicked: { view.earlierShown = !view.earlierShown; panel.focusKeys() } }
    }
}
