pragma Singleton
import Quickshell
import QtQuick

// Fonts and colours of every view, and the signal that a Key was pressed.
Singleton {
    signal keyPressed()  // the panel takes the keyboard back first: pressing may rebuild the row the key is in
    readonly property bool reducedMotion: Quickshell.env("PERSEVERANCE_REDUCED_MOTION") === "1"
    readonly property string mono: "JetBrainsMono Nerd Font"
    readonly property string crt: vt.status === FontLoader.Ready ? vt.name : mono
    // VT323 covers Latin only. Other scripts (Cyrillic, …) use the mono face, scaled to VT323's visual size,
    // so a Russian title doesn't jump out bigger than its neighbours.
    readonly property var latin: /^[\u0000-\u024F\u1E00-\u1EFF\u2000-\u206F\u20A0-\u20CF\u2100-\u21FF\u2460-\u27BF]*$/
    function face(s) { return latin.test(s || "") ? crt : mono }
    function px(s, n) { return latin.test(s || "") ? n : Math.round(n * 0.7) }
    // Amber Cathode; muted and control match the bar's contrast-checked values (~/NixOS modules/themes/amber-cathode.nix).
    readonly property var p: ({bg:"#0c0a04", surface:"#110e06", selected:"#221a08", border:"#2a2208", line:"#5a4410", control:"#9d7527", read:"#f0b46a", text:"#e07828", hi:"#ffb000", muted:"#b67432", faint:"#6a4e14", glow:"#ffc844"})
    FontLoader { id: vt; source: Quickshell.env("PERSEVERANCE_VT323") ? "file://" + Quickshell.env("PERSEVERANCE_VT323") : "" }
}
