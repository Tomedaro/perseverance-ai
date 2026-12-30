import QtQuick
import QtQuick.Layouts

// Something to say aloud, prepared in advance (docs/features/start.md): the question with help to guess; then what he said,
// if he let this computer hear it, with one thing to say better; then the example and the word that was missing.
ColumnLayout {
    id: speaking
    required property var panel  // shell.qml, which holds the state and calls the engines
    readonly property var set: panel.speaking || ({question:"", words:[], begin:"", example:"", shown:[], begun:false})
    readonly property bool said: panel.coach === "said"
    readonly property var ear: panel.ear || ({stage:""})
    readonly property bool recording: ["opening", "recording"].includes(ear.stage)
    readonly property bool choosing: !said && ["", "failed"].includes(ear.stage)
    readonly property string better: ear.better && ear.better.length <= 60 && !/[,;]/.test(ear.better) ? ear.better : ""  // short enough to come back as a missing word
    component Head: Small { font.pixelSize: 10; Layout.topMargin: 3 }
    spacing: 9
    Loud { text: speaking.set.question; maximumLineCount: 7 }
    Head { visible: !speaking.said; text: "WORDS, IF YOU WANT THEM. GUESS FIRST, THEN PRESS" }
    Flow {
        visible: !speaking.said; Layout.fillWidth: true; spacing: 6
        Repeater { model: speaking.set.words; Key { required property var modelData; required property int index; picked: speaking.set.shown.includes(index); label: picked ? modelData.say : modelData.hint; onPressed: speaking.panel.toggleWord(index) } }
    }
    Line { visible: !speaking.said && speaking.set.begun; text: speaking.set.begin }
    Told { visible: speaking.ear.stage === "failed"; text: speaking.ear.error || "" }
    RowLayout {
        visible: speaking.recording; Layout.fillWidth: true; Layout.topMargin: 4; spacing: 9
        Rectangle {
            implicitWidth: 11; implicitHeight: 11; radius: 6; color: Theme.p.glow
            SequentialAnimation on opacity { running: speaking.recording && !Theme.reducedMotion; loops: Animation.Infinite; NumberAnimation { to: 0.25; duration: 700 } NumberAnimation { to: 1; duration: 700 } }
        }
        Glow { Layout.fillWidth: true; size: 22; color: Theme.p.hi; text: speaking.ear.stage === "opening" ? "One moment…" : "Speak. " + Days.lengthClock(speaking.panel.earSeconds) }
        Key { visible: speaking.ear.stage === "recording"; filled: true; label: "THAT'S IT"; onPressed: speaking.panel.stopEar(true) }
        Key { label: "NOT THIS ONE"; onPressed: speaking.panel.stopEar(false) }
    }
    Told { visible: speaking.ear.stage === "hearing"; text: "Writing down what you said…" }
    ColumnLayout {  // asked once, the first time
        visible: speaking.ear.stage === "asking"; Layout.fillWidth: true; Layout.topMargin: 4; spacing: 9
        Told { text: "Your voice becomes text on this computer, and the sound is deleted. One recording a month stays here, so that you can hear the change. May the text go to ChatGPT for one correction?" }
        Flow {
            Layout.fillWidth: true; spacing: 8
            Key { filled: true; label: "YES, ONE CORRECTION"; onPressed: speaking.panel.answerEar(true) }
            Key { label: "NO, ONLY THE TEXT"; onPressed: speaking.panel.answerEar(false) }
            Key { label: "BACK"; onPressed: speaking.panel.ear = null }
        }
    }
    Flow {
        visible: speaking.choosing; Layout.fillWidth: true; Layout.topMargin: 4; spacing: 8
        Key { visible: speaking.panel.canHear; filled: true; label: "● SPEAK"; onPressed: speaking.panel.speakUp() }
        Key { filled: !speaking.panel.canHear; label: "I'VE SAID IT"; onPressed: speaking.panel.showCoach("said") }
        Key { visible: !speaking.set.begun; label: "HOW COULD IT BEGIN?"; onPressed: speaking.panel.showBeginning() }
        Key { label: "ANOTHER QUESTION"; onPressed: speaking.panel.anotherQuestion() }
        Key { label: "NOT THIS"; onPressed: speaking.panel.putAway() }
    }
    ColumnLayout {
        visible: speaking.said && !!speaking.ear.text; Layout.fillWidth: true; spacing: 7
        Head { text: "YOU SAID" }
        Flickable {  // all of it: only he can tell what was misheard
            id: heard; Layout.fillWidth: true; implicitHeight: Math.min(words.implicitHeight, 130); contentHeight: words.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
            Text { id: words; width: heard.width - 10; wrapMode: Text.Wrap; textFormat: Text.PlainText; font.family: Theme.mono; font.pixelSize: 13; color: Theme.p.read; text: speaking.ear.text || "" }
            Rectangle { visible: heard.contentHeight > heard.height; parent: heard; x: heard.width - 3; width: 3; color: Theme.p.control; height: heard.height * heard.visibleArea.heightRatio; y: heard.height * heard.visibleArea.yPosition }
        }
        Small { visible: speaking.ear.stage === "reading"; text: "The Council is reading it…" }
        Head { visible: !!speaking.ear.better; text: "ONE THING TO SAY BETTER" }
        Small { visible: !!speaking.ear.better; Layout.fillWidth: true; wrapMode: Text.Wrap; font.pixelSize: 13; text: "« " + speaking.ear.said + " »" }
        Loud { visible: !!speaking.ear.better; size: 24; text: "« " + speaking.ear.better + " »" }
        Told { visible: !!speaking.ear.why; text: speaking.ear.why || "" }
        Told { visible: !!speaking.ear.good; color: Theme.p.text; text: speaking.ear.good || "" }
        Told { visible: !!speaking.ear.note; text: speaking.ear.note || "" }
        Small { visible: !!speaking.ear.kept; Layout.fillWidth: true; wrapMode: Text.Wrap; text: "This is your recording of " + speaking.ear.kept + ". It stays on this computer, under LOOK BACK." }
    }
    Loader {
        active: speaking.said; visible: active; Layout.fillWidth: true
        sourceComponent: Component { ColumnLayout { spacing: 9
            Head { text: "ONE WAY TO SAY IT. YOURS CAN BE DIFFERENT" }
            Line { text: speaking.set.example }
            Head { text: "WHAT WORD WERE YOU MISSING? OR NOTHING" }
            CardField { id: missing; Layout.fillWidth: true; hint: "For example: to refuse politely"; onEntered: speaking.panel.answered(text); onLeave: speaking.panel.showCoach("full") }
            Flow {
                Layout.fillWidth: true; spacing: 8
                Key { filled: true; label: missing.text.trim() === "" ? "DONE" : "SAVE THE WORD"; onPressed: speaking.panel.answered(missing.text) }
                Key { visible: speaking.better !== "" && !missing.text.includes(speaking.better); label: "PRACTISE THE BETTER ONE"; onPressed: missing.text = (missing.text.trim() ? missing.text.trim() + ", " : "") + speaking.better }
                Key { label: speaking.panel.canHear ? "SAY IT AGAIN" : "ONCE MORE"; onPressed: speaking.panel.showCoach("full") }
            }
        } }
    }
    Small {
        Layout.fillWidth: true; wrapMode: Text.Wrap
        readonly property var correct: speaking.panel.viewData && speaking.panel.viewData.aloud ? speaking.panel.viewData.aloud.correct : null
        text: speaking.said ? "This word goes to ChatGPT with the next request, until an exercise has it. It is not put in Anki."
            : speaking.recording ? "Recording, for five minutes at most. Closing the card throws it away."
            : speaking.panel.canHear ? "Nothing listens before you press SPEAK. " + (correct ? "The text goes to ChatGPT, the sound never." : "Nothing of it leaves this computer.") : "Speak to the room. Nothing listens and nothing is recorded."
    }
    Quiet {
        visible: speaking.said && !!speaking.ear.text && speaking.ear.stage === "done"
        readonly property bool correct: !!speaking.panel.viewData && speaking.panel.viewData.aloud.correct === true
        label: correct ? "do not send the text any more" : "from now on, ask ChatGPT for one correction"; onPressed: speaking.panel.allowEar(!correct)
    }
}
