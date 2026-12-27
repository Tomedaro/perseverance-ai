import QtQuick
import QtQuick.Layouts

// The card in the corner of the started task's workspace (change 0024). `panel.coach` says which part is shown.
Rectangle {
    id: coachCard
    required property var panel  // shell.qml, which holds the state and calls the engines
    readonly property var task: panel.onTask || ({title:"", line:"", since:"", id:""})
    implicitWidth: ["speak", "said", "preparing", "after"].includes(panel.coach) ? 470 : 396; implicitHeight: parts.implicitHeight + 28; radius: 4; color: Theme.p.bg; border.color: Theme.p.line
    Rectangle { width: 3; height: parent.height; color: Theme.p.hi }
    HoverHandler { onHoveredChanged: panel.coachHovered = hovered }
    Component.onDestruction: panel.coachHovered = false
    // One part of the card. It exists only while it is shown, so its field starts fresh and takes the keyboard.
    component Part: Loader { property var when: []; active: when.includes(coachCard.panel.coach); visible: active; Layout.fillWidth: true }
    FocusScope {
        id: choice; focus: true; anchors.fill: parent
        Keys.onPressed: event => { if (panel.learnKey(event)) event.accepted = true }
        ColumnLayout {
            id: parts; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14; leftMargin: 17 } spacing: 9
            RowLayout {
                Layout.fillWidth: true; spacing: 9
                Flame {}
                Small { visible: !["done", "after"].includes(panel.coach); Layout.fillWidth: true; wrapMode: Text.Wrap; text: panel.coach === "learn" ? panel.placeSay.toUpperCase() : panel.coach === "reply" && panel.step !== "" ? "A SMALLER STEP" : ["speak", "said"].includes(panel.coach) ? "PREPARED FOR YOU · SPEAKING" : "SINCE " + coachCard.task.since }
                Loud { visible: ["done", "after"].includes(panel.coach); font.pixelSize: Theme.px(text, 21); text: panel.coach === "after" ? panel.coachTold : panel.placeSay }
                Key { visible: panel.coach === "done" && panel.placeUndo; label: "UNDO"; onPressed: panel.setPlace(["undo-place"], null, "Undone.", false) }
                Key { visible: !["learn", "done"].includes(panel.coach); label: "–"; onPressed: panel.showCoach("small") }
            }
            Loud { visible: ["full", "stop"].includes(panel.coach); text: coachCard.task.title }
            Line { visible: panel.coach === "full" && coachCard.task.line !== ""; text: coachCard.task.line }
            Told { visible: panel.coach === "full" && panel.coachNote !== ""; text: panel.coachNote }
            Small { visible: panel.coach === "full" && !!panel.onTask && panel.preparing === panel.onTask.id; text: "◇ PREPARING SOMETHING TO SAY…" }
            Flow {
                visible: panel.coach === "full"; Layout.fillWidth: true; spacing: 8
                Key { visible: panel.onHyprland && panel.taskMonitor === "" && !!panel.onTask && panel.onTask.back; filled: true; label: "BACK TO IT"; onPressed: panel.carryOn() }
                Key { label: "STOP HERE"; onPressed: panel.showCoach("stop") }
                Key { label: "FINISHED"; onPressed: panel.finishTask() }
                Key { visible: panel.dayer !== ""; label: "I'M STUCK"; onPressed: { panel.steps = []; panel.showCoach("stuck") } }
                Key { visible: panel.offerStop; label: "STOP PREPARING"; onPressed: panel.stopPreparing() }
                Key { visible: !!panel.onTask && panel.putAwayId === panel.onTask.id; label: "BRING IT BACK"; onPressed: panel.bringBack() }
            }
            Part { when: ["speak", "said"]; sourceComponent: Component { Speaking { panel: coachCard.panel } } }
            Told { visible: panel.coach === "preparing"; text: "Looking for another question…" }
            Flow {
                visible: panel.coach === "after"; Layout.fillWidth: true; spacing: 8
                Key { filled: true; label: "FINISHED"; onPressed: panel.finishTask() }
                Key { label: "STOP HERE"; onPressed: panel.showCoach("stop") }
                Key { label: "ONE MORE"; onPressed: panel.anotherQuestion() }
            }
            Rectangle {
                property real rest: 1
                visible: panel.coach === "full"; Layout.preferredWidth: parent.width * rest; implicitHeight: 2; color: Theme.p.line
                NumberAnimation on rest { running: coachCard.panel.resting && !Theme.reducedMotion; from: 1; to: 0; duration: coachCard.panel.restTime }
            }
            Part { when: ["stop"]; sourceComponent: Component { ColumnLayout { spacing: 9
                Told { text: "What comes first when you return? One line, or none." }
                CardField { id: stopField; Layout.fillWidth: true; hint: "For example: begin with Saturday evening"; text: coachCard.task.line; onEntered: panel.stopTask(text); onLeave: panel.showCoach("full") }
                Told { visible: panel.placeSay !== ""; text: panel.placeSay }
                Row { spacing: 8; Key { filled: true; label: "SAVE MY PLACE"; onPressed: panel.stopTask(stopField.text) } Key { label: "BACK"; onPressed: panel.showCoach("full") } }
            } } }
            Part { when: ["stuck"]; sourceComponent: Component { ColumnLayout { spacing: 9
                Loud { text: "What's in the way?" }
                Flow { Layout.fillWidth: true; spacing: 6
                    Repeater { model: ["I don't know how to begin", "It's too big", "Something is missing"]; Key { required property string modelData; label: modelData; onPressed: panel.askSmaller(modelData) } }
                    Key { label: "I'm tired"; onPressed: panel.showCoach("tired") }
                }
                CardField { Layout.fillWidth: true; hint: "Or say it in your words"; onEntered: panel.askSmaller(text); onLeave: panel.showCoach("full") }
                Small { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "ChatGPT gets the task's name and what you say here. Not your line, and not your apps." }
            } } }
            Part { when: ["tired"]; sourceComponent: Component { ColumnLayout { spacing: 9
                Loud { text: "Then stop here." }
                Told { text: "It will still be here tomorrow. Or do five minutes and stop after that." }
                Row { spacing: 8; Key { filled: true; label: "STOP HERE"; onPressed: panel.showCoach("stop") } Key { label: "FIVE MORE MINUTES"; onPressed: panel.fiveMore() } }
            } } }
            Told { visible: panel.coach === "thinking"; text: "The Council is looking for a smaller step…" }
            Part { when: ["reply"]; sourceComponent: Component { ColumnLayout { spacing: 9
                Loud { text: panel.step || panel.stepSay }
                Flow { Layout.fillWidth: true; spacing: 8
                    Key { visible: panel.step !== ""; filled: true; label: "I'LL DO THAT"; onPressed: panel.takeStep() }
                    Key { label: panel.step !== "" ? "ANOTHER ONE" : "TRY AGAIN"; onPressed: panel.askSmaller(panel.stuckSaid) }
                    Key { label: "STOP HERE"; onPressed: panel.showCoach("stop") }
                }
            } } }
            Part { when: ["learn"]; sourceComponent: Component { ColumnLayout { spacing: 9
                Component.onCompleted: choice.forceActiveFocus()
                Loud { text: panel.learnTitle }
                Opens { panel: coachCard.panel; Layout.fillWidth: true; onLeave: choice.forceActiveFocus() }
                Small { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "You had them open here. I read their names just now, nothing else." }
            } } }
        }
    }
}
