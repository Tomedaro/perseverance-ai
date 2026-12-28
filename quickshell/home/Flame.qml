import QtQuick

Item {
    id: flame
    implicitWidth: 20; implicitHeight: 20
    readonly property var shades: ({"4":"#6b3c0c", "5":"#a05a10", "6":"#d9821a", "7":"#ffb000", "8":"#ffdc8a"})
    Repeater { model: 25; Rectangle { required property int index; readonly property string shade: "..7...78...787.6787654445"[index]; visible: shade !== "."; x: index % 5 * 4; y: Math.floor(index / 5) * 4; width: 4; height: 4; color: flame.shades[shade] || "transparent" } }
}
