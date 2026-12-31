import QtQuick

// The day and time of a thought that sounds like a plan (change 0019).
Column {
    id: card
    required property var section  // CaughtSection.qml, which holds the choice
    property var row
    // The open task that has this name already: he can only tell whether it is the same one if he sees it.
    readonly property var twin: { let v = section.panel.viewData, name = card.row.clash.toLowerCase(); return name === "" || !v ? null : v.today.concat(v.loose, v.ahead).find(r => r.title.toLowerCase() === name && r.status !== "done") || null }
    readonly property string twinWhen: !twin ? "" : twin.day ? "on " + Days.longWhen(twin.day) : twin.time ? "today" + (twin.time === "—" ? "" : " at " + twin.time) : "among your loose ends"
    readonly property bool dated: section.planDay.length === 10
    width: parent ? parent.width : 0; spacing: 9
    Glow { width: parent.width; wrapMode: Text.Wrap; text: card.row.plan.title; size: 26; color: Theme.p.hi }
    Small { color: Theme.p.read; font.pixelSize: 13; text: section.planDay === "?" ? "That was for " + Days.longWhen(card.row.plan.day) + ". Pick a new day." : card.dated ? Days.longWhen(section.planDay) : "Which day?" }
    Row {
        spacing: 4
        Key { height: 42; label: "◂"; onPressed: section.planWeek = Math.max(0, section.planWeek - 7) }
        Repeater {
            model: 7
            Rectangle {
                id: cell; required property int index
                readonly property var date: Days.dayAt(section.planWeek + index)
                readonly property bool picked: section.planDay === Days.iso(date)
                width: 48; height: 42; radius: 2; color: picked ? Theme.p.line : cellMouse.containsMouse ? Theme.p.selected : "transparent"; border.color: picked || cellMouse.containsMouse ? Theme.p.hi : Theme.p.border
                Small { anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 5 } font.pixelSize: 9; text: cell.date.toLocaleDateString(Qt.locale("en_GB"), "ddd").toUpperCase(); color: cell.picked ? Theme.p.hi : Theme.p.muted }
                Small { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 4 } font.pixelSize: 14; text: cell.date.getDate(); color: cell.picked ? Theme.p.hi : Theme.p.read }
                MouseArea { id: cellMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { section.planDay = Days.iso(cell.date); section.panel.focusKeys() } }
            }
        }
        Key { height: 42; label: "▸"; onPressed: section.planWeek += 7 }
        Key { height: 42; label: "NO DAY"; picked: section.planDay === ""; onPressed: section.planDay = "" }
    }
    Small { visible: card.dated; color: Theme.p.read; font.pixelSize: 13; text: section.planTime ? "At " + section.planTime : "What time?" }
    Row {
        visible: card.dated; spacing: 4
        Repeater { model: section.planTimes; Key { required property var modelData; label: modelData[0]; picked: section.planTime === modelData[1]; onPressed: section.planTime = modelData[1] } }
        Rectangle {
            readonly property bool own: !section.planTimes.some(t => t[1] === section.planTime)
            width: 66; height: 26; radius: 2; color: own ? Theme.p.line : Theme.p.surface; border.color: own || timeField.activeFocus ? Theme.p.hi : Theme.p.control
            TextInput {
                id: timeField
                function typed() { let t = /^([01]?\d|2[0-3])[:.]?([0-5]\d)$/.exec(text); return t && text.length > 3 ? t[1].padStart(2, "0") + ":" + t[2] : "" }
                function follow() { if (typed() !== section.planTime || section.planTime === "") text = section.planTimes.some(t => t[1] === section.planTime) ? "" : section.planTime }
                anchors.fill: parent; horizontalAlignment: TextInput.AlignHCenter; verticalAlignment: TextInput.AlignVCenter
                color: Theme.p.hi; font.family: Theme.mono; font.pixelSize: 11; maximumLength: 5; selectByMouse: true
                Component.onCompleted: follow()
                onTextEdited: if (typed() !== "") section.planTime = typed()
                Connections { target: card.section; function onPlanTimeChanged() { timeField.follow() } }
                Keys.onPressed: event => { if ([Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape].includes(event.key)) { section.panel.focusKeys(); event.accepted = true } }
                Small { visible: timeField.text === ""; anchors.centerIn: parent; text: "10:30…" }
            }
        }
    }
    Small { visible: card.row.clash !== ""; width: parent.width; wrapMode: Text.Wrap; color: Theme.p.read; text: "You already have a task called “" + card.row.clash + "”" + (card.twin ? ", " + card.twinWhen : "") + ". Add this one with its date in the name?" }
    Key { visible: card.twin !== null; label: "OPEN THAT ONE"; onPressed: section.panel.action("open", card.twin) }
    Small { text: "← → day   t time   a add" }
}
