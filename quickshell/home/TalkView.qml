import QtQuick
import QtQuick.Layouts

// The conversation about goals (ADR 0020): what was said on the left, what would change on the right. Nothing is written
// before ACCEPT, and the conversation is kept only here, until START OVER or a restart of the panel.
Room {
    id: view
    name: "talk"; place: Qt.point(0, -1); fills: true; spacing: 11
    property var said: []         // {me, text, by}; by: who answered, "" for the panel
    property var changes: []      // as the engine gave them, with state: "new", "yes" or "no"
    property var chips: []        // ready answers to what the panel itself asked
    property string asked: ""     // that question; the answers go once something was said
    property string busy: ""      // what is running: "thinking", "writing"
    property string note: ""      // a refusal, or what was left out
    property string talk: ""      // names this conversation, for UNDO
    property int turns: 0         // an answer to an older question is ignored
    property string turned: ""    // the switch, as pressed since the panel started
    readonly property var names: ({chatgpt:"ChatGPT", claude:"Claude"})
    readonly property string who: turned || (panel.viewData ? panel.viewData.talk_with : "chatgpt")
    readonly property var goals: panel.viewData ? panel.viewData.goals.rows : []
    readonly property var waiting: changes.filter(c => c.state === "new")
    readonly property var visibleChanges: changes.filter(c => c.state !== "no")
    // `about`: the goal home asked about, or "". What was already said stays; home's question is added to it.
    function open(about) {
        panel.showing = name;
        let goal = goals.find(g => g.name === about);
        if (goal && goal.ask) { ask(goal); panel.goalAnswered(about) }
        else if (said.length < 2) greet();
        Qt.callLater(() => { field.resume(); log.end() });
    }
    function refuse(change) { mark([change.id], "no"); field.resume() }  // here, because the card is gone after the first of the two
    function startOver() { turns++; talk = ""; changes = []; busy = ""; note = ""; greet(); field.resume() }
    function greet() {
        let first = goals.length ? "“" + goals[0].name + "”" : "";
        said = [{me:false, text:first === "" ? "What would you like your life to look like a few years from now? Begin anywhere."
            : "Your note has " + (goals.length === 1 ? "one goal, " + first : goals.length + " goals, and " + first + " comes first") + ". What is on your mind?"}];
        asked = said[0].text;
        chips = first === "" ? ["I don't know yet"] : [first + " is too much right now", "I don't know what to do next", "Help me see where I'm going"];
    }
    function ask(goal) {
        let next = goal.milestones.find(m => !m.done), name = "“" + goal.name + "”";
        let text = goal.ask.why === "quiet" ? name + " has been quiet" + (goal.days === null ? "" : " for " + goal.days + " days") + ". Is it still right?"
            : "You reached “" + goal.ask.milestone + "”. " + (next ? "What does the next one need: “" + next.text + "”?" : "That was the last milestone of " + name + ". Are you there, or is there more?");
        said = (said.length < 2 ? [] : said).concat([{me:false, text:text}]); asked = text;
        chips = goal.ask.why === "quiet" ? ["Still right, but smaller", "Not now", "It has changed"] : next ? ["One small step this week", "Not now", "The next one should change"] : ["I'm there", "There is more"];
    }
    // Pressed under a goal that lacks "milestones" or a "step".
    function find(goal, what) {
        panel.showing = name;
        let text = "“" + goal + "” " + (what === "step" ? "has no next step. What could you do for it in half an hour?" : "has no milestones. How would you notice that you are getting there?");
        if (!said.length || said[said.length - 1].text !== text) said = (said.length < 2 ? [] : said).concat([{me:false, text:text}]);
        asked = text; chips = what === "step" ? ["Propose one small step", "Not now"] : ["Propose a few milestones", "I don't know"];
        Qt.callLater(() => { field.resume(); log.end() });
    }
    // From home. The conversation has the UNDO.
    function reached(goal, milestone) {
        let change = {id:"home-" + Date.now(), kind:"milestone reached", head:goal + " · your goals note", goal:goal, line:milestone, old:"", new:"✓ " + milestone, more:"", why:"You marked it on home.", rev:panel.viewData.goals.rev, state:"new"};
        changes = changes.concat([change]); accept([change]);
    }
    readonly property var lastReached: changes.filter(c => c.kind === "milestone reached" && c.state === "yes").pop() || null
    function turn() {
        if (busy !== "") return;
        turned = who === "claude" ? "chatgpt" : "claude"; note = ""; field.resume();
        panel.callHome(["talk-with", turned], null, "It answers now, but the choice could not be kept.", r => note = r.ok ? r.problem : r.error);
    }
    function plain(list) { return list.map(c => ({id:c.id, kind:c.kind, head:c.head, old:c.old, new:c.new, more:c.more, parts:c.parts || []})) }
    function send(text) {
        text = text.trim();
        if (text === "" || busy !== "") return;
        field.resume();
        let turn = ++turns, before = said, by = who;
        said = said.concat([{me:true, text:text}]); field.text = ""; busy = "thinking"; note = ""; if (talk === "") talk = String(Date.now());
        panel.callDay(["talk"], {talk:talk, who:by, said:said, waiting:plain(waiting), accepted:plain(changes.filter(c => c.state === "yes")), refused:plain(changes.filter(c => c.state === "no"))},
                      "No answer came back. You can send it again.", r => {
            if (turn !== turns) return;
            busy = "";
            if (!r.ok) { said = before; field.text = text; note = r.error; return }
            said = said.concat([{me:false, text:r.say, by:names[by]}]); note = r.left_out;
            // A card that was worked on is replaced where it stands.
            let fresh = r.changes.map(c => Object.assign({state:"new"}, c)), instead = id => fresh.find(c => c.instead === id);
            changes = changes.map(c => c.state === "new" && instead(c.id) || c).filter(c => c.state !== "new" || !r.drop.includes(c.id)).concat(fresh.filter(c => c.instead === ""));
        });
    }
    function mark(ids, state) { changes = changes.map(c => ids.includes(c.id) ? Object.assign({}, c, {state:state}) : c) }
    function accept(list) {
        if (busy !== "" || !list.length) return;
        if (here) field.resume();
        busy = "writing"; note = ""; if (talk === "") talk = String(Date.now());
        panel.callDay(["accept"], {talk:talk, changes:list}, "Couldn't write that. Look at your notes before you try again.", r => {
            busy = "";
            if (!r.ok) { note = r.error; refused(list); return }
            mark(r.done, "yes"); note = r.failed.join(" "); panel.prepareRows(r.prepare);
            if (r.failed.length) refused(list.filter(c => !r.done.includes(c.id)));
            // What was reached in the conversation is being talked about already.
            for (let c of list) if (c.kind === "milestone reached" && here) panel.goalAnswered(c.goal);
            panel.refresh();
        });
    }
    // A press on home that could not be written is told there, and leaves no card.
    function refused(list) {
        if (here) return;
        panel.say(note); changes = changes.filter(c => !list.some(l => l.id === c.id));
    }
    function takeBack(change) {
        if (busy !== "") return;
        if (here) field.resume();
        busy = "writing"; note = "";
        panel.callDay(["take-back"], {talk:talk, id:change.id}, "Couldn't undo that.", r => {
            busy = "";
            if (!r.ok) { note = r.error; if (!here) panel.say(r.error) }
            else if (change.id.startsWith("home-")) changes = changes.filter(c => c.id !== change.id);
            else mark([change.id], "new");
            panel.refresh();
        });
    }
    function key(event) {
        if (event.key === Qt.Key_Escape) panel.showing = "goals";
        else if (event.text === "w") field.start();
        else if (event.text === "m") turn();
        else if (event.text === "o") panel.action("open-goals", null);
        else return;
        event.accepted = true;
    }
    implicitHeight: Math.min(680, panel.most)
    // A list that scrolls by itself, because the view does not grow.
    component Scroll: Flickable {
        id: scroll
        default property alias parts: column.data
        function end() { Qt.callLater(() => scroll.contentY = Math.max(0, scroll.contentHeight - scroll.height)) }
        Layout.fillWidth: true; Layout.fillHeight: true; contentHeight: column.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
        ColumnLayout { id: column; width: parent.width; spacing: 11 }
    }
    Kicker { label: "YOUR GOALS"; side: "open until you start over, never saved" }
    RowLayout {
        Layout.fillWidth: true; Layout.fillHeight: true; spacing: 22
        ColumnLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; spacing: 10
            Scroll {
                id: log
                onContentHeightChanged: end()
                Repeater {
                    model: view.said
                    ColumnLayout {
                        id: turn; required property var modelData
                        Layout.fillWidth: true; Layout.leftMargin: modelData.me ? 50 : 0; Layout.rightMargin: modelData.me ? 0 : 50; spacing: 3
                        Small { Layout.alignment: turn.modelData.me ? Qt.AlignRight : Qt.AlignLeft; font.pixelSize: 10; text: turn.modelData.me ? "YOU" : "THE COUNCIL" + (turn.modelData.by ? " · " + turn.modelData.by.toUpperCase() : "") }
                        Told { horizontalAlignment: turn.modelData.me ? Text.AlignRight : Text.AlignLeft; font.pixelSize: 14; color: turn.modelData.me ? Theme.p.text : Theme.p.read; text: turn.modelData.text }
                    }
                }
                Small { visible: view.busy === "thinking"; text: "The Council is thinking…" }
            }
            Told { visible: view.note !== ""; color: Theme.p.hi; text: view.note }
            Flow {
                visible: view.said.length > 0 && !view.said[view.said.length - 1].me && view.said[view.said.length - 1].text === view.asked; Layout.fillWidth: true; spacing: 6
                Repeater { model: view.chips; Key { required property string modelData; label: modelData; onPressed: view.send(modelData) } }
            }
            CardField {
                id: field
                Layout.fillWidth: true; implicitHeight: 34; eager: false; maximumLength: 1500; hint: "Say anything, or what should change"
                onEntered: view.send(text)
                onLeave: view.panel.focusKeys()
            }
        }
        ColumnLayout {
            Layout.minimumWidth: 372; Layout.maximumWidth: 372; Layout.fillHeight: true; spacing: 10
            RowLayout {
                Layout.fillWidth: true; Layout.preferredHeight: 26
                Small { Layout.fillWidth: true; text: "WHAT WOULD CHANGE" }
                Key { visible: view.waiting.length > 1; label: "ACCEPT ALL " + view.waiting.length; onPressed: view.accept(view.waiting) }
            }
            Told { visible: view.visibleChanges.length === 0; font.pixelSize: 12; color: Theme.p.muted; text: "When something should change, it appears here with before and after. Nothing is written until you accept it." }
            Item { visible: view.visibleChanges.length === 0; Layout.fillHeight: true }
            Scroll {
                visible: view.visibleChanges.length > 0
                onContentHeightChanged: end()
                Repeater { model: view.visibleChanges; ChangeCard { required property var modelData; change: modelData; busy: view.busy !== ""; onAccepted: view.accept([modelData]); onRefused: view.refuse(modelData); onTakenBack: view.takeBack(modelData) } }
            }
        }
    }
    Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.p.border }
    RowLayout {
        Layout.fillWidth: true; spacing: 8
        Tumbler { opacity: view.busy === "" ? 1 : 0.4; names: [view.names.chatgpt, view.names.claude]; second: view.who === "claude"; onFlipped: view.turn() }
        Small { Layout.fillWidth: true; Layout.leftMargin: 10; Layout.rightMargin: 6; wrapMode: Text.Wrap; text: view.names[view.who] + " gets with each message: your goals note, task names, days and lengths, and this whole conversation." }
        Key { visible: view.said.length > 1 || view.changes.length > 0; label: "START OVER"; onPressed: view.startOver() }
        Key { visible: view.goals.length > 0; label: "OPEN THE NOTE"; onPressed: view.panel.action("open-goals", null) }
        Key { label: "BACK"; onPressed: view.panel.showing = "goals" }
    }
}
