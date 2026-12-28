import QtQuick
import QtQuick.Layouts

// The choice of what START opens, on home and in the Coach card (change 0024).
ColumnLayout {
    id: opens
    required property var panel  // shell.qml, which holds the state and calls the engines
    readonly property var asked: panel.learning || ({options:[], keep:[], scope:null, all:false, adding:false, edit:false})
    signal leave()  // the text field was left; the keyboard goes back to where the choice is shown
    spacing: 9
    Flow {
        visible: opens.asked.options.length > 0 || !opens.asked.adding; Layout.fillWidth: true; spacing: 6
        Repeater { model: opens.asked.options; Key { required property var modelData; picked: opens.asked.keep.includes(modelData.key); label: (picked ? "■ " : "□ ") + modelData.label; onPressed: panel.toggleOpen(modelData.key) } }
        Key { visible: !opens.asked.adding; label: "+ AN APP OR PAGE"; onPressed: panel.addOpen() }
    }
    CardField {
        id: addField
        visible: opens.asked.adding; Layout.fillWidth: true; eager: visible; maximumLength: 2000; hint: "An app's name, or a page's address"
        onVisibleChanged: if (visible) { text = ""; start() }
        onEntered: if (panel.enterOpen(text)) opens.leave()
        onLeave: { panel.patchLearning({adding:false}); opens.leave() }
    }
    Flow {
        visible: opens.asked.adding && addField.text.trim() !== ""; Layout.fillWidth: true; spacing: 6
        Repeater { model: opens.asked.adding ? panel.appMatches(addField.text) : []; Key { required property var modelData; label: modelData.name; onPressed: { panel.addApp(modelData); opens.leave() } } }
    }
    Flow {
        visible: !!opens.asked.scope; Layout.fillWidth: true; spacing: 6
        Small { height: 26; verticalAlignment: Text.AlignVCenter; text: "FOR" }
        Key { label: "EVERY " + panel.shorter(opens.asked.scope || "", 24).toUpperCase() + " TASK"; picked: opens.asked.all; onPressed: panel.patchLearning({all:true}) }
        Key { label: "ONLY THIS ONE"; picked: !opens.asked.all; onPressed: panel.patchLearning({all:false}) }
    }
    Flow {
        Layout.fillWidth: true; spacing: 6
        Small { height: 26; verticalAlignment: Text.AlignVCenter; text: "ON" }
        Key { label: "A FRESH WORKSPACE"; picked: opens.asked.workspace === 0; onPressed: panel.patchLearning({workspace:0}) }
        Repeater { model: 10; Key { required property int index; label: String(index + 1); picked: opens.asked.workspace === index + 1; onPressed: panel.patchLearning({workspace:index + 1}) } }
    }
    Flow {
        visible: !!opens.asked.prepare; Layout.fillWidth: true; spacing: 6
        Small { height: 26; verticalAlignment: Text.AlignVCenter; text: "PREPARE" }
        Key { label: "SOMETHING TO SAY"; picked: !!opens.asked.prepare && opens.asked.prepare.allowed === true; onPressed: opens.panel.allowPreparing(opens.asked.prepare.language, true, opens.asked.id) }
        Key { label: "NOTHING"; picked: !!opens.asked.prepare && opens.asked.prepare.allowed === false; onPressed: opens.panel.allowPreparing(opens.asked.prepare.language, false, "") }
        Small { height: 26; verticalAlignment: Text.AlignVCenter; text: opens.asked.prepare ? "FOR EVERY " + opens.asked.prepare.language.toUpperCase() + " TASK" : "" }
    }
    Small { visible: panel.learnSay !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; color: Theme.p.read; font.pixelSize: 13; text: panel.learnSay }
    Row {
        spacing: 8
        Key { filled: true; label: opens.asked.keep.length === 0 && !opens.asked.workspace ? "OPEN NOTHING" : opens.asked.edit ? "SAVE" : "YES, NEXT TIME"; onPressed: panel.saveOpens() }
        Key { label: opens.asked.edit ? "BACK" : "NOT NOW"; onPressed: panel.dismissLearning() }
    }
}
