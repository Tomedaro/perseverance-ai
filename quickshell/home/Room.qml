import QtQuick
import QtQuick.Layouts

// One room of the panel (docs/features/home.md). It says where it lies; the names in the frame, the arrow keys, the number keys and the
// way the view slides all follow from that. A new room is a file like this one and an entry in `rooms` of shell.qml.
Item {
    id: room
    required property var panel  // shell.qml, which holds what the rooms share and calls the engines
    required property string name
    property string door: ""    // what the frame of the room beside it says; "" = it is entered from inside another room
    property string badge: ""   // a word beside the door, such as how much is new in there
    property string hotkey: ""
    property point place        // NOW is 0, 0; y grows downwards
    property bool fills: false  // its last part stands at the bottom of the panel
    property bool learns: false // the choice of what START opens can be shown here
    property alias spacing: content.spacing
    default property alias parts: content.data
    readonly property bool here: panel.page === room
    function enter() { panel.showing = name }
    function key(event) {}  // a key it does not accept moves between the rooms
    visible: here; width: parent ? parent.width : 0; height: Math.max(implicitHeight, panel.space); implicitHeight: content.implicitHeight
    ColumnLayout { id: content; width: parent.width; height: room.fills ? parent.height : implicitHeight; spacing: 14 }
}
