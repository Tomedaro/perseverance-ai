pragma Singleton
import Quickshell
import QtQuick

// What the detective in the attic can ask. Every question is answered from what Catch stores: the hour, the device, and the
// shape of the text. A new question is one more line here: who asks, the question, and the answer for a thought.
Singleton {
    readonly property var all: [
        ["LOGIC", "Was it a web address?", r => r.kind === "link"],
        ["LOGIC", "Did it end with a question mark?", r => r.kind === "question"],
        ["LOGIC", "Was it just a word or two?", r => r.kind === "word"],
        ["COMPOSURE", "Did you mark it as private?", r => r.kind === "private"],
        ["PERCEPTION", "Was it dark already, after seven?", r => r.hour >= 19 || r.hour < 5],
        ["PERCEPTION", "Was it before noon?", r => r.hour >= 5 && r.hour < 12],
        ["HAND/EYE", "Did you have the phone in your hand?", r => r.from === "phone"],
        ["INLAND EMPIRE", "Was it on a Saturday or a Sunday?", r => [0, 6].includes(date(r).getDay())],
        ["INLAND EMPIRE", "Was it this week?", r => age(r) < 7],
        ["ENCYCLOPEDIA", "Was it in the last month?", r => age(r) < 31],
        ["ENCYCLOPEDIA", "Was it more than three months ago?", r => age(r) > 91],
        ["RHETORIC", "Was it longer than one line?", r => r.kind !== "private" && r.text.length > 60],
        ["VISUAL CALCULUS", "Is it finished: planned, or settled?", r => r.settled]
    ]
    readonly property int few: 4  // as many can be looked at; no more questions then
    function date(r) { return new Date(r.at * 1000) }
    function age(r) { return Days.between(Days.iso(date(r)), Days.iso(new Date())) }
    // For comparing only: without accents and capitals.
    function fold(s) { return s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase() }
    function has(r, words) {
        let w = fold(words).split(/\s+/).filter(x => x); if (!w.length) return true;
        let t = fold([r.text, r.title, r.lead, r.why].join("\n")); return r.kind !== "private" && w.every(x => t.includes(x)) || (r.kind === "private" && r.text !== "" && w.every(x => t.includes(x)));
    }
    // The question that comes closest to halving what is left. null: none tells them apart.
    function next(rows, asked) {
        let best = null, most = 0;
        for (let clue of all) {
            if (asked.some(a => a.clue === clue)) continue;
            let n = rows.filter(clue[2]).length, less = Math.min(n, rows.length - n);
            if (less > most) { most = less; best = clue }
        }
        return best;
    }
}
