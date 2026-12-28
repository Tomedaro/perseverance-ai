import QtQuick
import QtQuick.Layouts

// The conversation about goals (ADR 0020): what was said on the left, what would change on the right. Nothing is written
// before ACCEPT, and the conversation is kept only here, until the panel restarts or half an hour has passed.
Item {
    id: view
    required property var panel  // shell.qml, which holds what the views share and calls the engines
    property var said: []         // {me, text}
    property var changes: []      // as the engine gave them, with state: "new", "yes" or "no"
    property var chips: []        // ready answers to the first message
    property string busy: ""      // what is running: "thinking", "writing"
    property string note: ""      // a refusal, or what was left out
    property string talk: ""      // names this conversation, for UNDO
    property double touched: 0
    property int turns: 0         // an answer to an older question is ignored
    readonly property var goals: panel.viewData ? panel.viewData.goals.rows : []
    readonly property var waiting: changes.filter(c => c.state === "new")
    readonly property var visibleChanges: changes.filter(c => c.state !== "no")
    // `about`: the goal home asked about, or "".
    function open(about) {
        panel.showing = "talk";
        if (about !== "" || said.length < 2 || Date.now() - touched > 1800000) begin(about);
        if (about !== "") panel.stillRight(about);
        Qt.callLater(() => { field.start(); log.end() });
    }
    function begin(about) {
        turns++; talk = String(Date.now()); changes = []; busy = ""; note = ""; touched = Date.now();
        let first = goals.length ? goals[0].name : "", goal = goals.find(g => g.name === about);
        said = [{me:false, text:goal ? "“" + about + "” has been quiet" + (goal.days === null ? "" : " for " + goal.days + " days") + ". Is it still right?"
            : first === "" ? "What would you like to be able to do a few months from now?"
            : "Your note has " + (goals.length === 1 ? "one goal, “" + first + "”" : goals.length + " goals, and “" + first + "” comes first") + ". What is on your mind?"}];
        chips = goal ? ["Still right, but smaller", "Not now", "It has changed"] : first === "" ? [] : ["“" + first + "” is too much right now", "I don't know what to do next", "I have a new goal"];
    }
    function plain(list) { return list.map(c => ({id:c.id, kind:c.kind, head:c.head, old:c.old, new:c.new, more:c.more})) }
    function send(text) {
        text = text.trim();
        if (text === "" || busy !== "") return;
        let turn = ++turns, before = said;
        said = said.concat([{me:true, text:text}]); field.text = ""; busy = "thinking"; note = ""; touched = Date.now();
        panel.callDay(["talk"], {talk:talk, said:said, waiting:plain(waiting), accepted:plain(changes.filter(c => c.state === "yes")), refused:plain(changes.filter(c => c.state === "no"))},
                      "No answer came back. You can send it again.", r => {
            if (turn !== turns) return;
            busy = ""; touched = Date.now();
            if (!r.ok) { said = before; field.text = text; note = r.error; return }
            said = said.concat([{me:false, text:r.say}]); note = r.left_out;
            changes = changes.filter(c => !(c.state === "new" && r.drop.includes(c.id))).concat(r.changes.map(c => Object.assign({state:"new"}, c)));
        });
    }
    function mark(ids, state) { changes = changes.map(c => ids.includes(c.id) ? Object.assign({}, c, {state:state}) : c) }
    function accept(list) {
        if (busy !== "" || !list.length) return;
        busy = "writing"; note = ""; touched = Date.now();
        panel.callDay(["accept"], {talk:talk, changes:list}, "Couldn't write that. Look at your notes before you try again.", r => {
            busy = "";
            if (!r.ok) { note = r.error; return }
            mark(r.done, "yes"); note = r.failed.join(" ");
            panel.dropDraft(); panel.refresh();
        });
    }
    function takeBack(change) {
        if (busy !== "") return;
        busy = "writing"; note = "";
        panel.callDay(["take-back"], {talk:talk, id:change.id}, "Couldn't undo that.", r => {
            busy = "";
            if (r.ok) mark([change.id], "new"); else note = r.error;
            panel.dropDraft(); panel.refresh();
        });
    }
    function key(event) {
        if (event.key === Qt.Key_Escape) panel.showing = "home";
        else if (event.text === "w") field.start();
        else if (event.text === "o") panel.action("open-goals", null);
        else return;
        event.accepted = true;
    }
    implicitHeight: Math.min(680, panel.room)
    // A list that scrolls by itself, because the view does not grow.
    component Scroll: Flickable {
        id: scroll
        default property alias parts: column.data
        function end() { Qt.callLater(() => scroll.contentY = Math.max(0, scroll.contentHeight - scroll.height)) }
        Layout.fillWidth: true; Layout.fillHeight: true; contentHeight: column.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
        ColumnLayout { id: column; width: parent.width; spacing: 11 }
    }
    ColumnLayout {
        anchors.fill: parent; spacing: 11
        Kicker { label: "YOUR GOALS"; side: "the conversation is not kept" }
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
                            Small { Layout.alignment: turn.modelData.me ? Qt.AlignRight : Qt.AlignLeft; font.pixelSize: 10; text: turn.modelData.me ? "YOU" : "THE COUNCIL" }
                            Told { horizontalAlignment: turn.modelData.me ? Text.AlignRight : Text.AlignLeft; font.pixelSize: 14; color: turn.modelData.me ? Theme.p.text : Theme.p.read; text: turn.modelData.text }
                        }
                    }
                    Small { visible: view.busy === "thinking"; text: "The Council is thinking…" }
                }
                Told { visible: view.note !== ""; color: Theme.p.hi; text: view.note }
                Flow {
                    visible: view.said.length < 2; Layout.fillWidth: true; spacing: 6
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
                    Repeater { model: view.visibleChanges; ChangeCard { required property var modelData; change: modelData; busy: view.busy !== ""; onAccepted: view.accept([modelData]); onRefused: view.mark([modelData.id], "no"); onTakenBack: view.takeBack(modelData) } }
                }
            }
        }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.p.border }
        RowLayout {
            Layout.fillWidth: true; spacing: 8
            Small { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Sent to ChatGPT with each message: your goals note, task names, days and lengths, and this conversation." }
            Key { visible: view.said.length > 1; label: "START OVER"; onPressed: { view.begin(""); field.start() } }
            Key { visible: view.goals.length > 0; label: "OPEN THE NOTE"; onPressed: view.panel.action("open-goals", null) }
            Key { label: "BACK"; onPressed: view.panel.showing = "home" }
        }
    }
}
