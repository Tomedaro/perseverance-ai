pragma Singleton
import Quickshell
import QtQuick

// Pictures of nine colours, drawn as small images and enlarged without smoothing. A cell is 0 to 8, or "." for nothing.
Singleton {
    readonly property var colors: ["#0c0a04", "#181005", "#291806", "#432609", "#6b3c0c", "#a05a10", "#d9821a", "#ffb000", "#ffdc8a"]
    readonly property var bayer: [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5]
    // Flat bands of colour; only the edges between them are dithered. `v`: 0 (dark) to 8.
    function shade(v, x, y) {
        const flat = Math.floor(v), edge = Math.max(0, Math.min(1, (v - flat - .55) / .45));
        return Math.max(0, Math.min(8, flat + (edge > (bayer[(y & 3) * 4 + (x & 3)] + .5) / 16 ? 1 : 0)));
    }
    // The hills of every picture, 291 wide: [where, how high, how steep].
    readonly property var far: [[14, 33, .95], [52, 25, .7], [93, 39, 1.05], [131, 27, .75], [168, 42, 1], [208, 29, .7], [243, 37, .95], [284, 30, .8]]
    readonly property var near: [[0, 19, .42], [40, 15, .35], [76, 21, .45], [118, 15, .35], [149, 20, .42], [190, 16, .35], [226, 22, .45], [262, 17, .4], [297, 20, .42]]
    readonly property var trees: [0, 1.5, 3, 1.5, 0, .5, 2, .5]
    function peak(hills, x, base) { let m = base; for (let h of hills) m = Math.max(m, h[1] - Math.abs(x - h[0]) * h[2]); return m }
    function star(x, y) { let h = Math.imul(x + 1, 374761393) ^ Math.imul(y + 1, 668265263); h = Math.imul(h ^ h >>> 13, 1274126177); return ((h ^ h >>> 16) >>> 0) % 420 === 0 }
    function picture(lines) {
        const xpm = ["/* XPM */\nstatic char *l[] = {\n\"" + lines[0].length + " " + lines.length + " 10 1\"", "\". c None\""].concat(colors.map((c, i) => "\"" + i + " c " + c + "\""), lines.map(l => "\"" + l.join("") + "\"")).join(",\n") + "};\n";
        return "data:image/x-xpixmap;base64," + Qt.btoa(Array.from(xpm, c => c.charCodeAt(0)));
    }
}
