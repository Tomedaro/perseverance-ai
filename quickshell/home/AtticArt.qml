pragma Singleton
import Quickshell
import QtQuick

// What the attic is drawn from (docs/features/attic.md): the room, its things, and what lies behind the curtain. One cell is
// three points. A rectangle is [x, y, width, height, brightness 0 to 8]; what stands in the room is lit by its lamps.
Singleton {
    readonly property int unit: 3
    readonly property int wide: 291
    readonly property int high: 190
    readonly property int floor: 150       // where the wall ends
    readonly property int stand: 166       // where the things stand
    readonly property rect sash: Qt.rect(12, 6, 78, 60)       // the window to step out of
    readonly property rect stage: Qt.rect(100, 6, 187, 122)   // the curtain
    readonly property rect desk: Qt.rect(6, 138, 84, 3)
    readonly property rect lamp: Qt.rect(64, 112, 20, 26)
    readonly property var spots: ({question:[104, 28], link:[143, 32], word:[181, 32], remark:[216, 40], private:[261, 26], write:[12, 34]})  // from the left, and how wide

    // The same words give the same place every time.
    function seed(s) {
        let h = 2166136261; for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
        h = Math.imul(h ^ h >>> 13, 1274126177); return ((h ^ h >>> 16) >>> 0) / 4294967296;
    }
    function noise(x, y) { let h = Math.imul(x + 11, 374761393) ^ Math.imul(y + 7, 668265263); h = Math.imul(h ^ h >>> 13, 1274126177); return ((h ^ h >>> 16) >>> 0) / 4294967296 }
    function draw(w, h, f, from) {
        const lines = [], bayer = Pixels.bayer;  // as Pixels.shade, written out: a room has 55,000 cells
        for (let y = 0; y < h; y++) {
            const l = new Array(w), row = (y & 3) * 4, at = y + (from || 0);
            for (let x = 0; x < w; x++) {
                const v = f(x, at); if (v === null) { l[x] = "."; continue }
                const flat = v <= 0 ? 0 : v >= 8 ? 8 : v | 0;
                l[x] = flat < 8 && v > 0 && (v - flat - .55) / .45 > (bayer[row + (x & 3)] + .5) / 16 ? flat + 1 : flat;
            }
            lines.push(l);
        }
        return Pixels.picture(lines);
    }
    function field(w, h, rects) {
        let f = new Array(w * h).fill(-1);
        for (let r of rects) for (let y = Math.max(0, Math.round(r[1])); y < Math.min(h, Math.round(r[1] + r[3])); y++)
            for (let x = Math.max(0, Math.round(r[0])); x < Math.min(w, Math.round(r[0] + r[2])); x++) f[y * w + x] = r[4];
        return f;
    }

    // --- The things. n: how many lie in it; on: it is picked ------------------------------------------------------------
    function question(x, y, n, on) {  // a jar of fireflies
        let r = [[x + 5, y - 32, 18, 4, on ? 6.6 : 5], [x + 6, y - 28, 16, 2, 2.4], [x + 2, y - 26, 24, 24, 1], [x + 1, y - 25, 1, 22, 4.4], [x + 26, y - 25, 1, 22, 4.4], [x + 2, y - 26, 24, 1, 4], [x + 2, y - 2, 24, 2, 5], [x + 5, y - 23, 1, 14, 3.2]];
        for (let i = 0; i < Math.min(n, 9); i++) { let a = x + 6 + (i % 3) * 6 + (i % 2), b = y - 8 - Math.floor(i / 3) * 6 - (i % 2) * 2; r.push([a, b, 2, 2, 8], [a - 1, b, 1, 2, 4], [a + 2, b, 1, 2, 4]) }
        return r;
    }
    function link(x, y, n, on) {  // letters, tied up
        let r = [], m = Math.min(n, 7), c = on ? 6.6 : 5.4;
        for (let i = 0; i < m; i++) r.push([x + (i % 2), y - 4 - i * 4, 31, 4, i % 2 ? c - 1 : c], [x + (i % 2), y - 1 - i * 4, 31, 1, 2.4]);
        if (m) r.push([x + 15, y - m * 4, 2, m * 4, 7.4], [x + 12, y - m * 4 - 2, 3, 2, 7.4], [x + 17, y - m * 4 - 2, 3, 2, 7.4]);
        else r.push([x, y - 3, 32, 3, 3]);
        return r;
    }
    function word(x, y, n, on) {  // a rack for keys
        let r = [[x + 2, y - 34, 28, 4, on ? 6.4 : 4.6], [x + 14, y - 30, 4, 28, 3], [x + 8, y - 3, 16, 3, 4]];
        for (let i = 0; i < Math.min(n, 4); i++) { let a = x + 4 + i * 7, l = 9 + (i % 2) * 4; r.push([a, y - 30, 4, 4, 7], [a + 1, y - 29, 2, 2, 1], [a + 1, y - 26, 2, l, 6.6], [a + 3, y - 28 + l, 2, 1, 6.6], [a + 3, y - 26 + l - 4, 1, 1, 6.6]) }
        return r;
    }
    function remark(x, y, n, on) {  // a trunk
        let r = [[x, y - 20, 40, 20, 3.4], [x, y - 20, 40, 1, 5], [x, y - 1, 40, 1, 1.6], [x + 6, y - 20, 3, 20, 5], [x + 31, y - 20, 3, 20, 5], [x + 18, y - 17, 5, 5, 6.4], [x + 20, y - 15, 1, 2, .5]];
        if (on) { r.push([x, y - 38, 40, 5, 5], [x + 1, y - 33, 38, 13, .5]); for (let i = 0; i < Math.min(n, 8); i++) r.push([x + 4 + i * 4, y - 27 - (i % 3), 3, 7 + (i % 3), 6.8]) }
        else r.push([x + 1, y - 26, 38, 6, 4.2], [x + 2, y - 27, 36, 1, 5.6], [x + 6, y - 26, 3, 6, 5.6], [x + 31, y - 26, 3, 6, 5.6]);
        return r;
    }
    function priv(x, y, n, on) {  // a box with a lock
        return [[x, y - 17, 26, 17, 3.4], [x, y - 17, 26, 2, 5.4], [x, y - 1, 26, 1, 1.6], [x, y - 9, 26, 1, 1.8], [x + 9, y - 12, 8, 8, n ? 7 : 4], [x + 12, y - 10, 2, 2, .4], [x + 12, y - 8, 1, 2, .4]]
            .concat(on ? [[x + 10, y - 21, 1, 5, 7], [x + 15, y - 21, 1, 5, 7], [x + 10, y - 22, 6, 1, 7]] : []);
    }
    function typewriter(x, y, on) {
        let r = [[x, y - 8, 34, 8, 4.4], [x + 4, y - 15, 26, 7, 3], [x + 8, y - (on ? 30 : 23), 18, on ? 16 : 9, 7.6], [x + 2, y - 14, 30, 2, 6], [x, y - 15, 2, 4, 5], [x + 32, y - 15, 2, 4, 5]];
        for (let i = 0; i < 8; i++) r.push([x + 3 + i * 3.6, y - 6, 2, 1, 8], [x + 4.6 + i * 3.4, y - 3, 2, 1, 8]);
        return r;
    }
    function shade(x, y, on) { return [[x + 4, y - 26, 12, 4, on ? 7 : 3], [x + 2, y - 22, 16, 4, on ? 7.4 : 3.4], [x, y - 18, 20, 3, on ? 8 : 4], [x + 9, y - 15, 2, 12, 5], [x + 4, y - 3, 12, 3, 5]] }

    // --- The room --------------------------------------------------------------------------------------------------------
    // Two pictures, so that a lamp moving along the floor leaves the wall alone.
    // counts: how many lie in each corner; picked: the corner in use; lamps: [x, y, reach, power]; lit: the lamp on the desk
    readonly property int seam: 120
    function room(low, counts, picked, lamps, lit) {
        const f = field(wide, high, [[desk.x, desk.y, desk.width, desk.height, 5], [desk.x + 4, desk.y + 3, 3, 26, 3], [desk.x + 77, desk.y + 3, 3, 26, 3]]
            .concat(typewriter(spots.write[0], desk.y, picked === "write"), shade(lamp.x, desk.y, lit),
                question(spots.question[0], stand, counts.question, picked === "question"), link(spots.link[0], stand, counts.link, picked === "link"), word(spots.word[0], stand, counts.word, picked === "word"),
                remark(spots.remark[0], stand, counts.remark, picked === "remark"), priv(spots.private[0], stand, counts.private, picked === "private"),
                [[stage.x - 4, stage.y - 4, stage.width + 8, 3, 5.4], [stage.x - 6, stage.y - 5, 4, 5, 6.4], [stage.x + stage.width + 2, stage.y - 5, 4, 5, 6.4]]));
        const bare = bareRoom, w = wide, ground = floor, sqrt = Math.sqrt, near = lamps.map(k => [k[0], k[1], k[2], k[3], k[2] * k[2]]);
        return draw(wide, low ? high - seam : seam, (x, y) => {
            const at = y * w + x, b = bare[at];
            if (b >= 10) return b - 10;  // the window has its own light
            let light = 0;
            for (let k of near) { let dx = x - k[0], dy = y - k[1], d = dx * dx + dy * dy; if (d < k[4]) light += k[3] * (1 - sqrt(d) / k[2]) }
            const v = f[at];
            if (v >= 0) return v >= 7.9 ? v : v * (.5 + (light > 1.1 ? 1.1 : light) * .62);
            return y < ground ? .5 + b + light * 2 : y < ground + 2 ? 2.8 + light * 1.6 : 1 + b + light * 1.7;
        }, low ? seam : 0);
    }
    // The room without its things: how much a cell of wall or floor differs from the next, and, from 10 on, the window.
    readonly property var bareRoom: {
        const l = sash.x, r = sash.x + sash.width, t = sash.y, b = sash.y + sash.height, c = (l + r) / 2, half = sash.width / 2, cells = [];
        const inside = (x, y, g) => { let top = t + half * .6; return x >= l - g && x < r + g && y < b + g && (y > top ? true : Math.hypot((x - c) / (half + g), (y - top) / (half * .6 + g)) < 1) };
        for (let y = 0; y < high; y++) for (let x = 0; x < wide; x++) {
            if (x < r + 4 && y < b + 4 && inside(x, y, 0)) {
                if (Math.abs(x - c) < 1 || Math.abs(y - (t + 38)) < 1) cells.push(13);
                else if (y > Pixels.peak(Pixels.near, x * 1.6, 0) * -.45 + b - 1) cells.push(10.2);
                else if (y > Pixels.peak(Pixels.far, x * 1.9, 0) * -.45 + b - 3) cells.push(11.5);
                else cells.push(y < t + 27 ? 10 : 10 + (y - t - 26) / 25);
            } else if (x < r + 4 && y < b + 4 && inside(x, y, 3)) cells.push(14.4);
            else if (y >= floor) cells.push(((x + y * 2) % 37 < 1 ? -.6 : 0) + (noise(x >> 2, y) - .5) * .3);
            else cells.push(((x + y * .28) % 29 < 1 ? -.5 : 0) + (noise(x >> 1, y >> 2) - .5) * .3);
        }
        return cells;
    }
    readonly property string curtain: draw(98, 122, (x, y) => {
        let fold = Math.sin(x * .52 + Math.sin(y * .03 + x * .09) * .5);
        return y > 117 ? 5.6 + fold : y > 113 ? 2 : 2.7 + fold * 1.5 - (y < 5 ? 1 : 0) + y / 300;
    })
    // Tonight's moon: how far it is through its month, 0 new, 0.5 full.
    readonly property real moon: ((Date.now() / 864e5 - 10962.76) / 29.530588) % 1
    function moonlight(x, y, r) {  // from its middle; null = beside it
        if (x * x + y * y > r * r) return null;
        let edge = Math.cos(moon * 2 * Math.PI) * Math.sqrt(r * r - y * y), lit = moon < 0.5 ? x > edge : x < -edge;
        return lit ? 7.3 + (noise(x >> 1, y >> 1) > .7 ? -1.2 : 0) : 1.2;
    }
    // The sky one steps out under: a year of nights over the hills. stars: [x, y in cells, lit, waits for him]
    function sky(stars) {
        const f = field(wide, high, stars.reduce((all, s) => all.concat(s[2] ? [[s[0] - 1, s[1], 4, 2, 3], [s[0], s[1] - 1, 2, 4, 3], [s[0], s[1], 2, 2, s[3] ? 8 : 7]] : [[s[0], s[1], 1, 1, 2.6]]), []));
        const near = [], far = [];
        for (let x = 0; x < wide; x++) { near.push(184 - Pixels.peak(Pixels.near, x, 6) - Pixels.trees[x % 8]); far.push(176 - Pixels.peak(Pixels.far, x, 8)) }
        return draw(wide, high, (x, y) => {
            if (y > near[x]) return .1;
            if (y > far[x]) return 1.1;
            let v = f[y * wide + x]; if (v >= 0) return v;
            if (y < 28 && x > 221 && x < 243) { v = moonlight(x - 232, y - 17, 9); if (v !== null) return v }
            return y < 40 ? 0 : (y - 40) * (y - 40) / 4650;
        });
    }

    // --- Behind the curtain -----------------------------------------------------------------------------------------------
    readonly property int beam: 10  // the lintel, where the name stands
    function behind(w, h, f) { return draw(w, h, (x, y) => y < beam ? (y === beam - 1 ? 4.4 : 1.6) : f(x, y)) }
    // The garden through a window of six panes. In each a firefly sits on its own stalk; nothing in the picture moves.
    readonly property var pane: ({across:3, down:2, w:62, h:56})
    function garden(count) {
        let r = [];
        for (let i = 0; i < 6; i++) {
            let x = i % 3 * pane.w, y = beam + Math.floor(i / 3) * pane.h, foot = y + pane.h;
            for (let k = 0; k < 13; k++) { let a = x + 3 + k * 4.6 + noise(k, i) * 2, tall = 4 + noise(i, k) * 9; r.push([a, foot - tall, 1, tall, 2.6 + noise(k + 3, i)]); if (k % 4 === 1) r.push([a - 1, foot - tall - 2, 3, 2, 4.2]) }
            if (i < count) r.push([x + 9, y + 12, 1, pane.h - 12, 3.2], [x + 6, y + 30, 3, 1, 3.2], [x + 10, y + 24, 3, 1, 3.2]);
        }
        const f = field(187, 122, r);
        return behind(187, 122, (x, y) => {
            let b = (y - beam) % pane.h, a = x % pane.w;
            if (a < 2 || x > 184 || b < 2 || y > 119) return a === 1 || b === 1 ? 5 : 3.8;
            let v = f[y * 187 + x]; if (v >= 0) return v;
            let night = y - beam < pane.h ? .2 + b / pane.h * .6 : .5 + b / pane.h * .5;
            return Math.max(night, 1.5 * Math.max(0, 1 - Math.abs(b - 44 - Math.sin(x * .11) * 3) / 12));
        });
    }
    readonly property string shelf: behind(187, 122, (x, y) => {  // pigeonholes for six letters
        let a = x % 62, b = (y - beam) % 56; return a < 2 || x > 184 || b < 2 || y > 119 ? 4 + (noise(x >> 2, y) - .5) * .6 : .9 + (b < 8 ? -.5 : 0) + (a < 6 ? -.4 : 0);
    })
    readonly property string cabinet: behind(187, 122, (x, y) => {  // eight hooks in two rows
        let b = (y - beam) % 56, a = x % 47; if (x < 3 || x > 183 || y > 118) return 4;
        if (b > 3 && b < 7) return 5 - (b === 6 ? 2 : 0); if (b >= 7 && b < 10 && Math.abs(a - 23) < 1) return 7;
        return 1.7 + ((x + y * .1) % 23 < 1 ? -.6 : 0) + (noise(x >> 1, y >> 3) - .5) * .4;
    })
    readonly property string trunk: behind(187, 122, (x, y) => {  // its lining, and the front with straps and a lock
        if (y > 104) { if (Math.abs(x - 30) < 5 || Math.abs(x - 157) < 5) return 5.4; if (Math.abs(x - 93) < 7 && y < 117) return Math.abs(x - 93) < 1 && y > 109 && y < 114 ? .4 : 6.6; return y === 105 ? 5.6 : 3.4 }
        return x < 4 || x > 182 ? 3.8 : ((x + y) % 14 === 0 || (x - y + 280) % 14 === 0 ? 2.1 : 1.1);
    })
    readonly property string velvet: behind(187, 122, (x, y) => x < 4 || x > 182 || y > 117 ? 4.2 : 1.2 + Math.max(0, 1 - Math.hypot((x - 93) / 96, (y - 66) / 60)) * 1.4)
    readonly property string lid: draw(60, 44, (x, y) => {  // the box, shut
        if (y < 14 && (x < 1 || x > 58 || y < 1)) return null; let c = Math.hypot(x - 30, y - 25);
        if (Math.abs(x - 30) < 2 && y > 24 && y < 32 || Math.hypot(x - 30, y - 23) < 3) return .4; if (c < 9) return 7 - c / 9;
        return y < 2 || y > 41 || x < 2 || x > 57 ? 5.4 : y === 14 ? 1.4 : Math.abs(x - 10) < 2 || Math.abs(x - 49) < 2 ? 5 : 3.4;
    })
    readonly property string paper: behind(187, 122, (x, y) => {  // the typewriter, close by; its sheet is AtticStage's
        if (y > 84) { let k = (y - 90) / 11, row = Math.floor(k), a = (x + row * 5) % 15; if (y < 90) return y < 86 ? 6 : 3; if (row < 3 && k - row < .6 && a > 2 && a < 12 && x > 14 && x < 172) return k - row < .12 ? 8 : 5.6; return 2.4 }
        return 1 + (y > 74 ? 2 : 0);
    })
    readonly property string cork: behind(187, 122, (x, y) => x < 3 || x > 183 || y > 118 ? 5 : 2.5 + (noise(x, y) - .5) * 1.3)
    // One key of three, by its word.
    readonly property var keys: [0, 1, 2].map(kind => {
        const f = field(15, 34, [[6, 12, 3, 20, 7], [8, 12, 1, 20, 5], [9, 27, 4, 2, 7], [9, kind === 1 ? 23 : 31, kind === 2 ? 5 : 3, 2, 7]]);
        return draw(15, 34, (x, y) => {
            let d = kind === 0 ? Math.hypot(x - 7, y - 6) : kind === 1 ? Math.max(Math.abs(x - 7), Math.abs(y - 6)) : Math.min(Math.hypot(x - 4, y - 7), Math.hypot(x - 10, y - 7), Math.hypot(x - 7, y - 3)) + 2;
            return f[y * 15 + x] >= 0 ? f[y * 15 + x] : d < 6 && d >= 3.2 ? (x + y < 12 ? 8 : 6.6) : null;
        });
    })
    readonly property string flap: draw(56, 16, (x, y) => { let edge = 15 - Math.abs(x - 27.5) * .54; return y > edge + 1 ? null : y > edge - 1 ? 4 : 5.9 })
    readonly property string seal: draw(9, 9, (x, y) => { let d = Math.hypot(x - 4, y - 4); return d > 4.4 ? null : d > 3 ? 3 : x + y < 7 ? 5 : 4 })
}
