import QtQuick

// The day as a landscape (change 0020): the sun stands above the current time on the hour line, and each task is a
// flag at its time. The picture is drawn once a minute as a small image and enlarged without smoothing.
Item {
    id: scape
    property int now: 420            // minutes since midnight; 1440 = the day is over
    property bool ahead: false       // a day that has not begun: dawn, and no clock
    property var flags: []           // {at, dur, n, mine, past, picked}; at in minutes
    property bool editable: false
    property int fire: -1            // where the user stopped, in minutes; -1 = nowhere
    property int rows: 62
    property string mono
    property string crt
    readonly property int from: 420
    readonly property int to: 1380
    signal pick(int index)
    signal move(int minutes)
    implicitHeight: picture.height + 34
    function place(m) { return Math.max(0, Math.min(1, (m - from) / (to - from))) * width }

    readonly property var colors: ["#0c0a04", "#181005", "#291806", "#432609", "#6b3c0c", "#a05a10", "#d9821a", "#ffb000", "#ffdc8a"]
    readonly property var bayer: [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5]
    readonly property var far: [[14, 33, .95], [52, 25, .7], [93, 39, 1.05], [131, 27, .75], [168, 42, 1], [208, 29, .7], [243, 37, .95], [284, 30, .8]]
    readonly property var near: [[0, 19, .42], [40, 15, .35], [76, 21, .45], [118, 15, .35], [149, 20, .42], [190, 16, .35], [226, 22, .45], [262, 17, .4], [297, 20, .42]]
    readonly property var trees: [0, 1.5, 3, 1.5, 0, .5, 2, .5]
    function peak(hills, x, base) { let m = base; for (let h of hills) m = Math.max(m, h[1] - Math.abs(x - h[0]) * h[2]); return m }
    function star(x, y) { let h = Math.imul(x + 1, 374761393) ^ Math.imul(y + 1, 668265263); h = Math.imul(h ^ h >>> 13, 1274126177); return ((h ^ h >>> 16) >>> 0) % 420 === 0 }
    function base64(text) {
        const digits = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
        let out = [];
        while (text.length % 3) text += "\n";
        for (let i = 0; i < text.length; i += 3) {
            const n = text.charCodeAt(i) << 16 | text.charCodeAt(i + 1) << 8 | text.charCodeAt(i + 2);
            out.push(digits[n >> 18], digits[n >> 12 & 63], digits[n >> 6 & 63], digits[n & 63]);
        }
        return out.join("");
    }
    function paint(minutes, H, fire) {
        const W = 291, small = H / 62, t = minutes / 60, sunX = Math.max(0, Math.min(1, (minutes - from) / (to - from))) * W;
        const up = Math.sin(Math.PI * Math.max(0, Math.min(12.5, t - 7)) / 12.5), day = Math.min(1, up * 2.2), night = t > 19.5 || t < 6.5;
        const sunY = H - 20 * small - up * (H - 20 * small - 14), moonY = 13 * small;
        let lines = [];
        for (let y = 0; y < H; y++) lines.push(new Array(W));
        for (let x = 0; x < W; x++) {
            const back = H - Math.round((peak(far, x, 15) + (x * 7 % 5) / 3) * small), front = H - Math.round((peak(near, x, 9) + trees[(x + (x >> 5)) % 8]) * small);
            const ground = H - Math.round(5 + 1.6 * Math.sin(x / 33) + Math.sin(x / 11)), close = Math.exp(-Math.abs(x - sunX) / 60) * (night ? .3 : 1);
            const lit = (peak(far, x + 2, 15) - peak(far, x - 2, 15)) * (x - sunX) > 0;
            for (let y = 0; y < H; y++) {
                const d = Math.hypot(x - sunX, (y - sunY) * 1.2);
                let v;
                if (y >= ground) v = 0;
                else if (y >= front) v = 1 + (y < front + 2 ? close * 1.2 : 0);
                else if (y >= back) v = (night ? 1.4 : 2) + (lit ? .6 + day * .5 + close * 1.6 : close * .7) + (y === back ? .5 + close : 0) - (y - back) / 26;
                else if (night) { const m = Math.hypot(x - sunX, y - moonY); v = m < 6 ? (Math.hypot(x - sunX - 3, y - moonY + 2) < 5 ? 1 : 8) : .3 + 1.5 * Math.exp(-(m - 6) / 12); if (m > 14 && star(x, y)) v = 5 }
                else if (d < 11) v = y > sunY + 1 && (y - Math.round(sunY)) % 3 === 0 ? 5 : 8 - Math.max(0, y - sunY + 4) / 12;
                else { v = .5 + day * .9 + 4.4 * Math.exp(-(d - 11) / 19) + 1.1 * day * (y / H); if (day < .5 && d > 60 && star(x, y)) v = 5 }
                // Flat bands of colour; only the edges between them are dithered.
                const flat = Math.floor(v), edge = Math.max(0, Math.min(1, (v - flat - .55) / .45));
                lines[y][x] = Math.max(0, Math.min(8, flat + (edge > (bayer[(y & 3) * 4 + (x & 3)] + .5) / 16 ? 1 : 0)));
            }
            // The path: walked so far, and still ahead.
            const path = Math.min(H - 1, ground + 2);
            if (x < sunX) lines[path][x] = 6; else if (x % 4 === 0) lines[path][x] = 4;
        }
        // A small fire on the path marks where the user stopped.
        if (fire >= 0) {
            const left = Math.max(0, Math.min(W - 5, Math.round((fire - from) / (to - from) * W) - 2)), foot = Math.min(H - 1, H - Math.round(5 + 1.6 * Math.sin((left + 2) / 33) + Math.sin((left + 2) / 11)) + 2);
            ["..7..", ".78..", ".787.", "67876", "54445"].forEach((row, j) => { for (let i = 0; i < 5; i++) if (row[i] !== ".") lines[foot + j - 4][left + i] = Number(row[i]) });
        }
        const xpm = ["/* XPM */\nstatic char *l[] = {\n\"" + W + " " + H + " 9 1\""].concat(colors.map((c, i) => "\"" + i + " c " + c + "\""), lines.map(l => "\"" + l.join("") + "\"")).join(",\n") + "};\n";
        return "data:image/x-xpixmap;base64," + base64(xpm);
    }
    component Tick: Text { color: "#b67432"; font.family: scape.mono; font.pixelSize: 10; textFormat: Text.PlainText }

    Image { id: picture; width: parent.width; height: scape.rows * 3; smooth: false; cache: false; source: scape.visible && scape.width > 0 ? scape.paint(scape.ahead ? scape.from : scape.now, scape.rows, scape.fire) : "" }
    Rectangle { y: picture.height; width: parent.width; height: 1; color: "#5a4410" }
    Repeater {
        model: [8, 10, 12, 14, 16, 18, 20, 22]
        Tick { required property int modelData; visible: scape.ahead || Math.abs(modelData * 60 - scape.now) > 55; x: scape.place(modelData * 60) - width / 2; y: picture.height + 14; text: String(modelData).padStart(2, "0") }
    }
    Tick { visible: !scape.ahead && scape.now < 1440; color: "#ffb000"; x: Math.max(0, Math.min(scape.width - width, scape.place(scape.now) - width / 2)); y: picture.height + 14; text: String(Math.floor(scape.now / 60)).padStart(2, "0") + ":" + String(scape.now % 60).padStart(2, "0") }
    Repeater {
        model: scape.flags
        Item {
            id: flag; required property var modelData
            x: scape.place(modelData.at); height: picture.height + 6; opacity: modelData.past ? 0.35 : 1
            Rectangle { y: picture.height; height: 5; width: Math.max(3, scape.place(flag.modelData.at + (flag.modelData.dur || 15)) - parent.x); color: flag.modelData.mine ? "#ffb000" : "transparent"; border.color: "#ffb000" }
            Column { x: -1; y: picture.height - 50; spacing: 3; Repeater { model: flag.modelData.mine ? 1 : 7; Rectangle { width: 2; height: flag.modelData.mine ? 50 : 4; color: "#ffb000" } } }
            Rectangle {
                x: -1; y: picture.height - 66; width: 20; height: 17; color: flag.modelData.mine ? "#ffb000" : "#0c0a04"; border.color: flag.modelData.picked ? "#ffdc8a" : "#ffb000"; border.width: 2
                Text { anchors.centerIn: parent; text: flag.modelData.n; font.family: scape.crt; font.pixelSize: 16; color: flag.modelData.mine ? "#0c0a04" : "#ffb000"; textFormat: Text.PlainText }
            }
        }
    }
    MouseArea {
        // One area for all flags: the flags are rebuilt while one is dragged.
        anchors.fill: parent; enabled: scape.editable; hoverEnabled: true
        property bool held: false
        property real grip: 0  // where on the flag it was taken
        function at(x) {
            let best = -1, gap = 18;
            scape.flags.forEach((f, i) => { let d = Math.abs(scape.place(f.at) + 9 - x); if (d < gap) { gap = d; best = i } });
            return best;
        }
        cursorShape: held ? Qt.ClosedHandCursor : at(mouseX) >= 0 ? Qt.OpenHandCursor : Qt.ArrowCursor
        onPressed: mouse => { let i = at(mouse.x); held = i >= 0; if (held) { grip = mouse.x - scape.place(scape.flags[i].at); scape.pick(i) } }
        onPositionChanged: mouse => { if (held) scape.move(Math.round(((mouse.x - grip) / width * (scape.to - scape.from) + scape.from) / 15) * 15) }
        onReleased: held = false
    }
}
