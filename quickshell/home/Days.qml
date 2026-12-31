pragma Singleton
import Quickshell
import QtQuick

// Days are local "2026-12-27" strings, times of day are minutes since midnight. A day is not always 24 hours long.
Singleton {
    readonly property var lengths: [5, 15, 30, 60, 90]  // what a task may be said to take
    function dayAt(n) { let d = new Date(); return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n) }
    function before(s, n) { let d = fromIso(s); return iso(new Date(d.getFullYear(), d.getMonth(), d.getDate() - n)) }
    function between(a, b) { return Math.round((fromIso(b) - fromIso(a)) / 864e5) }
    function iso(d) { return Qt.formatDate(d, "yyyy-MM-dd") }
    function fromIso(s) { let p = s.slice(0, 10).split("-"); return new Date(Number(p[0]), p[1] - 1, Number(p[2])) }
    function daysTo(s) { return between(iso(dayAt(0)), s) }
    function dayName(s) { return fromIso(s).toLocaleDateString(Qt.locale("en_GB"), "dddd") }
    function longWhen(s) { return s ? fromIso(s).toLocaleDateString(Qt.locale("en_GB"), "dddd d MMMM") + (s.length > 10 ? ", " + s.slice(11) : "") : "No day yet" }
    function dayMonth(s) { return fromIso(s).toLocaleDateString(Qt.locale("en_GB"), "d MMMM") }
    function shortWhen(s) { return s ? fromIso(s).toLocaleDateString(Qt.locale("en_GB"), "ddd d MMM").toUpperCase() + (s.length > 10 ? " " + s.slice(11) : "") : "no day" }
    function minutesOf(s) { return s ? Number(s.slice(0, 2)) * 60 + Number(s.slice(3, 5)) : -1 }
    function clockOf(m) { return String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0") }
    function lengthClock(s) { return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0") }
    function lengthOf(m) { return m < 60 ? m + "m" : Math.floor(m / 60) + "h" + (m % 60 ? " " + String(m % 60).padStart(2, "0") + "m" : "") }
}
