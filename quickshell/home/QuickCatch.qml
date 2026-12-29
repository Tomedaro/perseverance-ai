import Quickshell
import Quickshell.Wayland
import QtQuick
import QtQuick.Layouts

// One line over whatever he is doing, on its own shortcut (docs/features/catch.md). Enter catches, ⇧ Enter makes a task;
// then it is gone and the keyboard is where it was.
Item {
    id: quick
    required property var panel  // shell.qml, which calls the engines
    property alias window: sheet
    property bool open: false
    property bool hidden: false  // private: no model gets it
    property bool busy: false
    property string said: ""     // it is stored: told for a moment
    property string trouble: ""
    property var screen: null
    function show() {
        if (open) { open = false; return }
        screen = panel.screenForFocus(""); hidden = false; busy = false; said = ""; trouble = ""; going.stop(); open = true;
    }
    function save(text, task) {
        if (busy || said !== "") return;
        if (text.trim() === "") { open = false; return }
        if (task && hidden) { trouble = "A private thought can't be a task: their names go to ChatGPT."; return }
        busy = true; trouble = "";
        let stored = r => { busy = false; if (r.ok) { said = task ? r.said : hidden ? "Caught. Only you know." : "Caught."; going.restart() } else trouble = r.error };
        if (task) panel.tell(["add"], {text:text}, stored);
        else panel.call([panel.catcher, "add"].concat(hidden ? ["--private"] : []), text, "Couldn't save that. Try again.", r => { stored(r); panel.readCaught() });
    }
    Timer { id: going; interval: quick.panel.checked ? 600000 : 1300; onTriggered: quick.open = false }
    PanelWindow {
        id: sheet
        visible: quick.open; screen: quick.screen; color: "transparent"
        anchors { top: true; bottom: true; left: true; right: true }
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.exclusionMode: ExclusionMode.Ignore
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
        MouseArea { anchors.fill: parent; onClicked: quick.open = false }
        Loader {
            active: quick.open; focus: true
            anchors.horizontalCenter: parent.horizontalCenter; y: parent.height * 0.3
            sourceComponent: Component { Rectangle {
                id: card
                implicitWidth: Math.min(720, sheet.width - 40); implicitHeight: parts.implicitHeight + 28; radius: 4; color: Theme.p.bg; border.color: Theme.p.line
                MouseArea { anchors.fill: parent }
                Rectangle { width: 3; height: parent.height; color: Theme.p.hi }
                ColumnLayout {
                    id: parts; x: 18; y: 14; width: parent.width - 34; spacing: 9
                    Glow { visible: quick.said !== ""; Layout.fillWidth: true; Layout.preferredHeight: 32; verticalAlignment: Text.AlignVCenter; text: quick.said; elide: Text.ElideRight; size: 24; color: Theme.p.hi }
                    CardField {
                        id: line
                        visible: quick.said === ""; Layout.fillWidth: true; maximumLength: 8000; hint: "What crossed your mind?"
                        onEntered: aside => quick.save(text, aside)
                        onLeave: quick.open = false
                        onTabbed: quick.hidden = !quick.hidden
                    }
                    Told { visible: quick.trouble !== ""; text: quick.trouble }
                    RowLayout {
                        visible: quick.said === ""; spacing: 22
                        Quiet { letter: "↵"; label: "catch"; onPressed: quick.save(line.text, false) }
                        Quiet { letter: "⇧ ↵"; label: "make it a task"; onPressed: quick.save(line.text, true) }
                        Quiet { letter: "tab"; label: quick.hidden ? "private: no model gets it" : "keep it private"; onPressed: { quick.hidden = !quick.hidden; line.resume() } }
                    }
                }
            } }
        }
    }
}
