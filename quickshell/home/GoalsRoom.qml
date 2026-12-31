import QtQuick
import QtQuick.Layouts

// GOALS: the goals, and the way into the conversation about them.
Room {
    id: view
    required property var conversation  // TalkView.qml, which marks milestones and can take that back
    signal step(string id)
    name: "goals"; door: "GOALS"; hotkey: "g"; place: Qt.point(0, -1)
    badge: section.goals.some(g => g.ask) ? "?" : ""
    function reset() { section.opened = "" }
    function key(event) { if (event.text === "g") { conversation.open(""); event.accepted = true } }
    GoalsSection {
        id: section
        panel: view.panel; Layout.fillWidth: true; undo: view.conversation.lastReached
        onTalk: goal => view.conversation.open(goal)
        onLacking: (goal, what) => view.conversation.find(goal, what)
        onReached: (goal, milestone) => view.conversation.reached(goal, milestone)
        onStep: id => view.step(id)
        onTakenBack: view.conversation.takeBack(view.conversation.lastReached)
    }
}
