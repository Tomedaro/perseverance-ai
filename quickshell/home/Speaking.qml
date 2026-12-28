import QtQuick
import QtQuick.Layouts

// Something to say aloud, prepared in advance (change 0027): the question with help to guess, then the example and the
// word that was missing.
ColumnLayout {
    id: speaking
    required property var panel  // shell.qml, which holds the state and calls the engines
    readonly property var set: panel.speaking || ({question:"", words:[], begin:"", example:"", shown:[], begun:false})
    readonly property bool said: panel.coach === "said"
    spacing: 9
    Loud { text: speaking.set.question; maximumLineCount: 7 }
    Small { visible: !speaking.said; Layout.topMargin: 3; font.pixelSize: 10; text: "WORDS, IF YOU WANT THEM. GUESS FIRST, THEN PRESS" }
    Flow {
        visible: !speaking.said; Layout.fillWidth: true; spacing: 6
        Repeater { model: speaking.set.words; Key { required property var modelData; required property int index; picked: speaking.set.shown.includes(index); label: picked ? modelData.say : modelData.hint; onPressed: speaking.panel.toggleWord(index) } }
    }
    Line { visible: !speaking.said && speaking.set.begun; text: speaking.set.begin }
    Flow {
        visible: !speaking.said; Layout.fillWidth: true; Layout.topMargin: 4; spacing: 8
        Key { filled: true; label: "I'VE SAID IT"; onPressed: speaking.panel.showCoach("said") }
        Key { visible: !speaking.set.begun; label: "HOW COULD IT BEGIN?"; onPressed: speaking.panel.showBeginning() }
        Key { label: "ANOTHER QUESTION"; onPressed: speaking.panel.anotherQuestion() }
        Key { label: "NOT THIS"; onPressed: speaking.panel.putAway() }
    }
    Loader {
        active: speaking.said; visible: active; Layout.fillWidth: true
        sourceComponent: Component { ColumnLayout { spacing: 9
            Small { font.pixelSize: 10; text: "ONE WAY TO SAY IT. YOURS CAN BE DIFFERENT" }
            Line { text: speaking.set.example }
            Small { font.pixelSize: 10; Layout.topMargin: 3; text: "WHAT WORD WERE YOU MISSING? OR NOTHING" }
            CardField { id: missing; Layout.fillWidth: true; hint: "For example: to refuse politely"; onEntered: speaking.panel.answered(text); onLeave: speaking.panel.showCoach("full") }
            Flow {
                Layout.fillWidth: true; spacing: 8
                Key { filled: true; label: missing.text.trim() === "" ? "DONE" : "SAVE THE WORD"; onPressed: speaking.panel.answered(missing.text) }
                Key { label: "ONCE MORE"; onPressed: speaking.panel.showCoach("full") }
            }
        } }
    }
    Small { Layout.fillWidth: true; wrapMode: Text.Wrap; text: speaking.said ? "This word goes to ChatGPT with the next request, until an exercise has it. It is not put in Anki." : "Speak to the room. Nothing listens and nothing is recorded." }
}
