import QtQuick
import QtQuick.Layouts

// The goals of the goals note: how recently each moved, its milestones and its next step (changes 0014 and 0022).
ColumnLayout {
    id: view
    required property var panel  // shell.qml, which holds what the rooms share and calls the engines
    readonly property bool unreadable: !!panel.viewData && panel.viewData.goals.note && panel.viewData.goals.rows.length === 0 && !panel.viewData.warnings.includes("goals_note_too_large")
    readonly property var goals: panel.viewData ? panel.viewData.goals.rows : []
    property string opened: ""      // the goal whose projects are being chosen
    function toggleProject(goal, project) {
        panel.linkGoal(goal.name, goal.projects.includes(project) ? goal.projects.filter(p => p !== project) : goal.projects.concat([project]));
    }
    property string listed: ""      // the goal whose open tasks are shown
    property var undo: null         // the milestone marked last, while that can be taken back
    property string reaching: ""    // the goal whose next milestone was pressed
    signal lacking(string goal, string what)  // "milestones" or "step"
    signal talk(string goal)  // about this goal, or "" for all
    signal reached(string goal, string milestone)
    signal takenBack()
    signal step(string id)  // the next step was pressed
    spacing: 15
    Kicker { label: "GOALS"; side: "glow = recent progress · track = your milestones" }
    Key { visible: view.goals.length > 0; label: "TALK ABOUT YOUR GOALS"; onPressed: view.talk("") }
    RowLayout { visible: panel.viewData && !panel.viewData.goals.note; Glow { text: "No goals yet"; size: 25 } Key { label: "TALK ABOUT IT"; onPressed: view.talk("") } }
    ColumnLayout {
        visible: view.unreadable; Layout.fillWidth: true; spacing: 8
        Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Your goals note has no goals the panel can read."; size: 25 }
        Small { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Give each goal its own ## heading, with - [ ] milestones under it. Put everything else below a second # heading." }
        Row { spacing: 8; Key { label: "OPEN GOALS"; onPressed: panel.action("open-goals", null) } Key { label: "TALK ABOUT IT"; onPressed: view.talk("") } }
    }
    Repeater {
        model: view.goals
        ColumnLayout {
            id: goalRow; required property var modelData; Layout.fillWidth: true; spacing: 0
            Item {
                id: goal; readonly property var modelData: goalRow.modelData; Layout.fillWidth: true
                implicitHeight: Math.max(58, nameColumn.implicitHeight, trackColumn.implicitHeight, nextColumn.implicitHeight) + 12
                opacity: panel.reading || (panel.viewData && panel.viewData.state === "incomplete") ? 0.5 : 1
                readonly property int nextIndex: modelData.milestones.findIndex(m => !m.done)
                Column { id: nameColumn; width: 175; anchors.verticalCenter: parent.verticalCenter
                    Glow { width: parent.width; elide: Text.ElideRight; text: goal.modelData.name; size: 28; color: ["lit","warm"].includes(goal.modelData.recency) ? Theme.p.hi : goal.modelData.recency === "cooling" ? Theme.p.text : goal.modelData.recency === "dim" ? Theme.p.muted : Theme.p.faint; glow: goal.modelData.recency === "lit" ? 1 : goal.modelData.recency === "warm" ? 0.7 : goal.modelData.recency === "cooling" ? 0.3 : 0.1; glowing: !["cold","none"].includes(goal.modelData.recency) }
                    Small { text: goal.modelData.label; color: Theme.p.muted }
                    Small {
                        visible: goal.modelData.open > 0; text: (view.listed === goal.modelData.name ? "▾ " : "▸ ") + goal.modelData.open + (goal.modelData.open === 1 ? " open task" : " open tasks")
                        color: tasksMouse.containsMouse || view.listed === goal.modelData.name ? Theme.p.hi : Theme.p.muted
                        MouseArea { id: tasksMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { panel.focusKeys(); view.listed = view.listed === goal.modelData.name ? "" : goal.modelData.name } }
                    }
                    Small {
                        width: parent.width; elide: Text.ElideRight
                        text: (view.opened === goal.modelData.name ? "▾ " : "▸ ") + (goal.modelData.projects.join(", ") || "choose a project")
                        color: projectMouse.containsMouse || view.opened === goal.modelData.name ? Theme.p.hi : Theme.p.muted
                        MouseArea { id: projectMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { panel.focusKeys(); view.opened = view.opened === goal.modelData.name ? "" : goal.modelData.name } }
                    }
                }
                Column { id: trackColumn; x: 190; width: 315; anchors.verticalCenter: parent.verticalCenter; spacing: 3
                    Item { width: parent.width; height: 38; visible: goal.modelData.milestones.length > 0
                        Rectangle { x: 5; y: 8; width: parent.width - 10; height: 1; color: Theme.p.line }
                        Repeater { model: goal.modelData.milestones
                            Item { id: stone; required property var modelData; required property int index; x: index * (parent.width - 12) / Math.max(1, goal.modelData.milestones.length - 1); width: 12; height: 18
                                Rectangle { width: 12; height: 12; y: 2; color: stone.modelData.done ? Theme.p.hi : Theme.p.bg; border.color: stone.index === goal.nextIndex ? Theme.p.hi : Theme.p.line; border.width: stone.index === goal.nextIndex ? 2 : 1; property real pulse: 1; opacity: stone.index === goal.nextIndex ? pulse : 1
                                    SequentialAnimation on pulse { running: stone.index === goal.nextIndex && !Theme.reducedMotion; loops: Animation.Infinite; NumberAnimation { to: 0.4; duration: 450 } NumberAnimation { to: 1; duration: 450 } }
                                }
                                HoverHandler { id: stoneHover }
                                Rectangle { visible: stoneHover.hovered; z: 5; y: -25; width: tip.implicitWidth + 12; height: 22; color: Theme.p.selected; border.color: Theme.p.line; Small { id: tip; anchors.centerIn: parent; text: stone.modelData.text; color: Theme.p.hi } }
                            }
                        }
                        Small {
                            y: 22; width: parent.width; elide: Text.ElideRight; text: goal.nextIndex >= 0 ? goal.modelData.milestones[goal.nextIndex].text : ""; color: milestoneMouse.containsMouse ? Theme.p.glow : Theme.p.hi
                            MouseArea { id: milestoneMouse; anchors.fill: parent; anchors.margins: -3; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { panel.focusKeys(); view.reaching = view.reaching === goal.modelData.name ? "" : goal.modelData.name } }
                        }
                    }
                    Row {
                        visible: view.reaching === goal.modelData.name && goal.nextIndex >= 0; spacing: 6
                        Key { filled: true; label: "REACHED"; onPressed: { view.reaching = ""; view.reached(goal.modelData.name, goal.modelData.milestones[goal.nextIndex].text) } }
                        Key { label: "NOT YET"; onPressed: view.reaching = "" }
                    }
                    Key { visible: goal.modelData.milestones.length === 0; label: "+ ADD MILESTONES"; onPressed: view.lacking(goal.modelData.name, "milestones") }
                    Small { visible: !goal.modelData.matched && goal.modelData.projects.length > 0; width: parent.width; elide: Text.ElideRight; text: "no tasks in this project yet" }
                }
                Column { id: nextColumn; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; width: Math.max(100, parent.width - 535); spacing: 4
                    Small { text: "NEXT STEP" }
                    Glow { visible: goal.modelData.next !== null; width: parent.width; text: goal.modelData.next ? goal.modelData.next.title + (goal.modelData.next.when ? " · " + goal.modelData.next.when : "") : ""; elide: Text.ElideRight; size: 22; color: stepMouse.containsMouse ? Theme.p.hi : Theme.p.text
                        MouseArea { id: stepMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { panel.focusKeys(); view.step(goal.modelData.next.id) } } }
                    Row { visible: goal.modelData.next === null; spacing: 8; Small { text: "no next step"; anchors.verticalCenter: parent.verticalCenter } Key { label: "FIND ONE"; onPressed: view.lacking(goal.modelData.name, "step") } }
                }
            }
            // Whether it is still right cannot be told from its name.
            Line { visible: question.ask !== null && question.ask.why === "quiet" && goalRow.modelData.words !== ""; Layout.fillHeight: false; Layout.bottomMargin: 6; text: goalRow.modelData.words || "" }
            RowLayout {  // at most one goal at a time: a milestone was reached, or nothing was finished for three weeks
                id: question
                readonly property var ask: goalRow.modelData.ask || null
                readonly property bool canUndo: !!ask && ask.why === "reached" && !!view.undo && view.undo.goal === goalRow.modelData.name && view.undo.line === ask.milestone
                visible: ask !== null; Layout.fillWidth: true; Layout.bottomMargin: 10; spacing: 8
                Small { Layout.maximumWidth: 520; elide: Text.ElideRight; color: Theme.p.read; text: !question.ask ? "" : question.ask.why === "reached" ? "You reached “" + question.ask.milestone + "”. What does the next one need?" : "Nothing finished here for three weeks. Still right?" }
                Key { label: "TALK ABOUT IT"; onPressed: view.talk(goalRow.modelData.name) }
                Key { label: question.ask && question.ask.why === "reached" ? "LATER" : "YES"; onPressed: panel.goalAnswered(goalRow.modelData.name) }
                Key { visible: question.canUndo; label: "UNDO"; onPressed: view.takenBack() }
                Item { Layout.fillWidth: true }
            }
            ColumnLayout {
                visible: view.listed === goalRow.modelData.name && goalRow.modelData.open > 0; Layout.fillWidth: true; Layout.bottomMargin: 12; spacing: 0
                Repeater {
                    model: goalRow.modelData.tasks
                    Rectangle {
                        id: task; required property var modelData
                        Layout.fillWidth: true; implicitHeight: 32; color: taskHover.hovered ? Theme.p.selected : "transparent"
                        HoverHandler { id: taskHover }
                        Glow { anchors { left: parent.left; right: taskKeys.left; leftMargin: 10; rightMargin: 10; verticalCenter: parent.verticalCenter } elide: Text.ElideRight; text: task.modelData.title; size: 20 }
                        Row {
                            id: taskKeys; anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter } spacing: 5
                            Small { visible: !taskHover.hovered; text: task.modelData.when || "no day" }
                            Key { visible: taskHover.hovered; label: "START"; onPressed: panel.action("start", task.modelData) }
                            Key { visible: taskHover.hovered && panel.canChange(task.modelData); label: "DONE"; onPressed: panel.change(task.modelData, "done") }
                            Key { visible: taskHover.hovered; label: "NOTE"; onPressed: panel.action("open", task.modelData) }
                        }
                    }
                }
            }
            Flow {
                visible: view.opened === goalRow.modelData.name; Layout.fillWidth: true; Layout.bottomMargin: 12; spacing: 6
                Small { height: 26; verticalAlignment: Text.AlignVCenter; color: Theme.p.read; text: "Finished tasks count from" }
                Repeater { model: panel.viewData ? panel.viewData.goals.projects : []; Key { required property string modelData; label: modelData; picked: goalRow.modelData.projects.includes(modelData); onPressed: view.toggleProject(goalRow.modelData, modelData) } }
                Key { label: "NOT A GOAL"; onPressed: panel.linkGoal(goalRow.modelData.name, null) }
            }
        }
    }
    Flow {
        visible: !!panel.viewData && panel.viewData.goals.not_goals.length > 0; Layout.fillWidth: true; spacing: 6
        Small { height: 26; verticalAlignment: Text.AlignVCenter; text: "Not goals. Press one to bring it back:" }
        Repeater { model: panel.viewData ? panel.viewData.goals.not_goals : []; Key { required property string modelData; label: modelData; onPressed: { view.opened = modelData; panel.linkGoal(modelData, []) } } }
    }
}
