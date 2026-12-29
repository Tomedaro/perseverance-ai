import QtQuick
import QtQuick.Layouts

// Every open task that is not in today: what is unfinished or has no day, and folded below it what waits for its day.
ColumnLayout {
    id: view
    required property var panel  // shell.qml, which holds what the rooms share and calls the engines
    required property var list   // CaughtRoom.qml, which holds the selection
    property int fit: 0          // minutes he has; 0 = not said
    property bool all: false     // more than the first ones are shown
    property bool aheadShown: false
    readonly property int first: 15
    readonly property var loose: panel.viewData ? panel.viewData.loose : []
    readonly property var ahead: panel.viewData ? panel.viewData.ahead : []
    readonly property var fitting: loose.filter(r => fit === 0 || (r.estimate !== null && r.estimate <= fit))
    readonly property var shownLoose: all ? fitting : fitting.slice(0, first)
    readonly property var rows: shownLoose.concat(aheadShown ? ahead : [])  // all that can be selected
    function reset() { all = false; aheadShown = false; fit = 0 }
    component Fold: Small {
        id: fold
        signal pressed()
        Layout.leftMargin: 10; Layout.topMargin: 4; color: foldMouse.containsMouse ? Theme.p.hi : Theme.p.muted
        MouseArea { id: foldMouse; anchors.fill: parent; anchors.margins: -5; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { view.panel.focusKeys(); fold.pressed() } }
    }
    spacing: 2
    Kicker { Layout.bottomMargin: 4; label: "LOOSE ENDS"; side: view.loose.length ? String(view.loose.length) : "" }
    RowLayout {  // only once something is known to take so long
        visible: view.fit > 0 || view.loose.some(r => r.estimate); Layout.fillWidth: true; Layout.bottomMargin: 6; spacing: 5
        Small { text: "I HAVE"; Layout.rightMargin: 3 }
        Repeater { model: [5, 15, 45, 0]; Key { required property int modelData; label: modelData ? modelData + "m" : "ANY"; picked: view.fit === modelData; onPressed: view.fit = modelData } }
    }
    Repeater { model: view.shownLoose; TaskRow { required property var modelData; panel: view.panel; list: view.list; row: modelData } }
    Small { visible: !!view.panel.viewData && view.fitting.length === 0; Layout.leftMargin: 10; text: view.fit && view.loose.length ? "Nothing here is known to fit in " + view.fit + " minutes." : "No loose ends." }
    Fold { visible: view.fitting.length > view.first; text: view.all ? "fewer ▴" : (view.fitting.length - view.first) + " more ▸"; onPressed: view.all = !view.all }
    Fold { visible: view.ahead.length > 0; text: (view.aheadShown ? "▾ " : "▸ ") + view.ahead.length + " planned for later"; onPressed: view.aheadShown = !view.aheadShown }
    Repeater { model: view.aheadShown ? view.ahead : []; TaskRow { required property var modelData; panel: view.panel; list: view.list; row: modelData } }
}
