pragma Singleton
import Quickshell

// What the letters are drawn from (docs/features/letters.md). One cell is three points; a rectangle is [x, y, width, height, brightness].
// How sure he was is how large the seal is: a place from 0 to 3 in the words of the engine.
Singleton {
    readonly property int wide: 291
    readonly property var places: [38, 111, 184, 257]  // of the four words, from the left
    readonly property int most: 8                      // so many letters lie on a shelf

    function picture(w, h, rects) { const f = AtticArt.field(w, h, rects); return AtticArt.draw(w, h, (x, y) => f[y * w + x] < 0 ? null : f[y * w + x]) }
    function disc(x, y, r, v) {
        const found = [];
        for (let j = -r; j <= r; j++) { const a = Math.floor(Math.sqrt(r * r + r * .6 - j * j)); found.push([x - a, y + j, 2 * a + 1, 1, v]) }
        return found;
    }
    function wax(x, y, r, on) {
        const large = r > 5 ? 1 : 0, mark = on ? 8 : 5;
        return disc(x, y, r, on ? 6 : 3).concat(disc(x, y, r - 1, on ? 7 : 4), disc(x - large, y - large, Math.max(1, r - 3), on ? 6 : 3),
            large ? [[x - 1, y - r + 4, 2, 2 * r - 8, mark], [x - r + 4, y - 1, 2 * r - 8, 2, mark]] : [[x, y, 1, 1, mark]]);
    }
    // `r`: of its seal; 0 = it is open, and the letter looks out.
    function cover(x, y, w, h, r) {
        const found = [], half = w / 2, deep = h * .55;
        if (!r) {
            for (let i = 0; i < deep; i++) { const a = Math.round(i * half / deep); found.push([x + a, y - i, w - 2 * a, 1, i < 1 ? 5 : 2]) }
            found.push([x + 4, y - Math.round(h * .42), w - 8, Math.round(h * .8), 8]);
            for (let i = 0; i < 4; i++) found.push([x + 8, y - Math.round(h * .42) + 4 + i * 4, w - 16 - (i === 3 ? 12 : 0), 1, 4]);
        }
        found.push([x, y, w, h, 5], [x + 1, y + 1, w - 2, h - 2, 3]);
        if (r) for (let i = 0; i < half; i++) { const a = y + 1 + Math.floor(i * deep / half); found.push([x + i, a, 1, 1, 6], [x + w - 1 - i, a, 1, 1, 6]) }
        for (let i = 0; i < half - 1; i++) if (!r || i < w * .3) { const a = y + h - 2 - Math.floor(i * h * .42 / half); found.push([x + 1 + i, a, 1, 1, 4], [x + w - 2 - i, a, 1, 1, 4]) }
        return r ? found.concat(wax(Math.round(x + half), Math.round(y + deep), r, true)) : found;
    }
    function seal(size, on) { return picture(25, 25, wax(12, 12, [5, 7, 9, 11][size], on)) }
    readonly property var seals: [0, 1, 2, 3].map(size => [seal(size, false), seal(size, true)])
    function sealed(w, h, size) { return picture(w + 2, h + 2, cover(1, 1, w, h, Math.max(3, Math.round(h / 66 * [7, 9, 11, 13][size])))) }
    readonly property string open: picture(36, 34, cover(1, 14, 34, 19, 0))
    // Where the letters lie: spread to the left, closer together when there are many.
    function along(count) { const apart = Math.min(66, wide / count); return Array.from({length:count}, (_, i) => Math.round(count * apart < wide - 1 ? 28 + i * apart : apart * (i + .5))) }
    function shelf(sizes) { return picture(wide, 31, along(sizes.length).reduce((all, x, i) => all.concat(cover(x - 16, 6, 32, 22, [3, 4, 5, 6][sizes[i]])), [[0, 28, wide, 2, 4], [0, 30, wide, 1, 2]])) }
    // The opened ones above their seals: what came true stands, what did not lies.
    function piles(piles, picked) {
        const found = [[0, 34, wide, 2, 4], [0, 36, wide, 1, 2]];
        piles.forEach((pile, i) => {
            const yes = pile.ends.filter(end => end).length, no = pile.ends.length - yes, on = i === picked, x = places[i];
            let a = Math.round(x - (yes * 8 + (no ? 18 : 0)) / 2);
            for (let k = 0; k < yes; k++, a += 8) { found.push([a, 18, 7, 16, on ? 8 : 6]); for (let j = 0; j < 4; j++) found.push([a + 1, 20 + j * 3, j === 3 ? 3 : 5, 1, 4]) }
            for (let k = 0; k < no; k++) found.push([a + 1 + k % 2, 31 - k * 4, 15, 3, on ? 6 : 5], [a + 3 + k % 2, 32 - k * 4, 9, 1, 3]);
            found.push(...wax(x, 47, [4, 5, 6, 8][i], on));
        });
        return picture(wide, 58, found);
    }
}
