import QtQuick
import QtQuick.Layouts

// A row of numbers to choose one from (docs/features/lab.md); the digits do the same.
RowLayout {
    id: numbers
    property int from: 0
    property int to: 8
    property int value: -1  // -1 = none yet
    property string low: ""
    property string high: ""
    signal chosen(int n)
    function key(event) {
        const n = /^\d$/.test(event.text) ? Number(event.text) : -1;  // Enter has a text too
        if (n < from || n > to) return false;
        chosen(n); return true;
    }
    spacing: 6
    Small { visible: text !== ""; text: numbers.low }
    Repeater { model: numbers.to - numbers.from + 1; Key { required property int index; label: String(numbers.from + index); picked: numbers.value === numbers.from + index; onPressed: numbers.chosen(numbers.from + index) } }
    Small { visible: text !== ""; text: numbers.high }
}
