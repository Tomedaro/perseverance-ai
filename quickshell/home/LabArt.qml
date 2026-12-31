pragma Singleton
import Quickshell

// The bench of the lab (docs/features/lab.md): four things under glass. One cell is about three points. What was tried is lit and
// its glass is gone; what he has not come to yet is only a glass.
Singleton {
    readonly property int wide: 291
    readonly property int tall: 96
    readonly property var places: [38, 110, 181, 253]
    // A ring or a part of it as cells; `from` and `to` in half turns, from the right over the top.
    function arc(x, y, r, from, to, size, v) { const n = Math.ceil(r * Math.PI * (to - from)), found = []; for (let t = 0; t <= n; t++) { const q = Math.PI * (from + (to - from) * t / n); found.push([x + Math.cos(q) * r, y - Math.sin(q) * r, size, size, v]) } return found }
    readonly property var things: ({
        rule: (x, on, v, w) => [[-17, 76], [-4, 68], [9, 60]].reduce((all, s, j) => all.concat([[x + s[0], s[1], 12, 85 - s[1], w - 1], [x + s[0], s[1], 12, 2, v], [x + s[0] + 5, s[1] + 4, 2, 2 + j * 2, v]]), []),
        sure: (x, on, v, w) => {  // a dial; the hand stands where he was sure, or rests
            const turn = Math.PI * (on ? .1 : .62), hand = Array.from({length:17}, (_, d) => [x + Math.cos(turn) * d, 78 - Math.sin(turn) * d, 2, 2, v]);
            return arc(x, 78, 19, .2, 1, 2, w).concat(arc(x, 78, 19, 0, .2, 2, v), hand, [[x - 22, 80, 46, 5, w - 1]]);
        },
        week: (x, on, v, w, planted) => {  // a pot; what grows in it
            const high = on ? 26 : planted ? 15 : 6, stem = Array.from({length:high}, (_, d) => [x + Math.sin(d / 5) * 2, 65 - d, 2, 1, v]);
            return [[x - 12, 68, 24, 17, w - 1], [x - 14, 65, 28, 4, w]].concat(stem, high > 12 ? [[x + 2, 65 - high * .55, 6, 2, v], [x - 6, 65 - high * .75, 6, 2, v]] : [], on ? [[x - 3, 62 - high, 7, 4, 8]] : []);
        },
        bike: (x, on, v, w) => {
            const spokes = []; for (let q = 0; q < 8; q++) for (let d = 3; d < 20; d += on ? 1 : 2) { const t = q / 4 * Math.PI + .2; spokes.push([x + Math.cos(t) * d, 63 + Math.sin(t) * d, 1, 1, w - 1]) }
            return spokes.concat(arc(x, 63, 21, 0, 2, 2, w), [[x - 2, 61, 5, 5, v]]);
        }})
    function glass(x, v) {
        const found = [[x - 29, 37, 1, 48, v], [x + 29, 37, 1, 48, v], [x - 2, 13, 5, 4, v + 1]].concat(arc(x, 37, 29, 0, 1, 1.4, v).map(r => [r[0], 37 - (37 - r[1]) * .7, r[2], r[3], r[4]]));
        for (let y = 42; y < 66; y++) if (y % 7 < 5) found.push([x - 24, y, 1, 1, v + 1]);
        return found;
    }
    function bench(rows) {
        const rects = [], light = rows.map(row => ({done:2.6, ready:2.2, planted:1.6, later:.4})[row.state]);
        rows.forEach((row, i) => {
            const on = row.state === "done", near = row.state !== "later";
            if (near) rects.push(...things[row.id](places[i], on, on ? 8 : 6, on ? 6 : 5, row.state === "planted"));
            if (!on) rects.push(...glass(places[i], near ? 5 : 2.4));
        });
        const f = AtticArt.field(wide, tall, rects);
        return AtticArt.draw(wide, tall, (x, y) => {
            if (f[y * wide + x] >= 0) return f[y * wide + x];
            let l = 0; for (let i = 0; i < light.length; i++) l = Math.max(l, light[i] * Math.exp(-Math.hypot((x - places[i]) * .9, y - 52) / 26));
            return y > 84 ? (y === 85 ? 5 : 3 - (y - 85) / 6 + l * .5) : .35 + l;
        });
    }
}
