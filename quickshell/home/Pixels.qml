pragma Singleton
import Quickshell
import QtQuick

// Pictures of nine colours, drawn as small images and enlarged without smoothing.
Singleton {
    readonly property var colors: ["#0c0a04", "#181005", "#291806", "#432609", "#6b3c0c", "#a05a10", "#d9821a", "#ffb000", "#ffdc8a"]
    readonly property var bayer: [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5]
    // Flat bands of colour; only the edges between them are dithered. `v`: 0 (dark) to 8.
    function shade(v, x, y) {
        const flat = Math.floor(v), edge = Math.max(0, Math.min(1, (v - flat - .55) / .45));
        return Math.max(0, Math.min(8, flat + (edge > (bayer[(y & 3) * 4 + (x & 3)] + .5) / 16 ? 1 : 0)));
    }
    function picture(lines) {
        const xpm = ["/* XPM */\nstatic char *l[] = {\n\"" + lines[0].length + " " + lines.length + " 9 1\""].concat(colors.map((c, i) => "\"" + i + " c " + c + "\""), lines.map(l => "\"" + l.join("") + "\"")).join(",\n") + "};\n";
        return "data:image/x-xpixmap;base64," + Qt.btoa(Array.from(xpm, c => c.charCodeAt(0)));
    }
}
