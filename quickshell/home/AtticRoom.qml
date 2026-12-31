import QtQuick
import QtQuick.Layouts

// ATTIC: everything that was ever caught, above CAUGHT (docs/features/attic.md). Pick a thing and the curtain opens on it;
// answer the detective or type a word, and the case loses what does not fit; step out, and each thought is a star.
Room {
    id: loft
    name: "attic"; door: "ATTIC"; hotkey: "a"; place: Qt.point(-1, -1)
    readonly property var names: ({question:"Open questions", link:"Unread letters", word:"Loose keys", remark:"The trunk", private:"The locked box", write:"The typewriter", case:"The case"})
    readonly property var corners: ["write", "question", "link", "word", "remark", "private"]
    property var view: ({rows:[], round:[], papers:[], shelves:[], undo:false})  // as the engine read it
    property bool unread: true
    property string corner: ""      // what the curtain is open on; "" = it is drawn
    property bool unlocked: false   // the box: what is private is not even read before
    property bool outside: false
    property var opened: null       // the thought shown in full
    property var asked: []          // what the detective knows: {clue, yes} with yes null for "not sure"
    property string heard: ""
    property alias words: search.text
    property string month: ""
    property bool writePrivate: false
    property string written: ""
    property string told: ""        // what the last press did
    property bool shelving: false
    // The round: what it goes to, how far it is, and what became of each. step -1 = the lamp stands on the desk.
    property var queue: []
    property int step: -1
    property var done: []
    readonly property bool walking: step >= 0
    // The round waits while he looks at a paper in Obsidian; its card is in the corner then (shell.qml).
    property bool away: false
    property var seen: []           // papers opened there in this round: what he typed has to be saved before one is moved
    readonly property var alive: view.rows.filter(r => asked.every(a => a.yes === null || a.clue[2](r) === a.yes) && Clues.has(r, words) && (month === "" || Qt.formatDate(Clues.date(r), "yyyy-MM") === month))
    readonly property bool few: alive.length <= Clues.few
    readonly property var clue: few ? null : Clues.next(alive, asked)
    readonly property var counts: { let n = {}; for (let c of corners) n[c] = inCorner(c).length; return n }
    readonly property bool evening: panel.homeNow >= panel.hours.evening || panel.homeNow < panel.hours.night

    function called(r) { return r.kind === "private" && r.text === "" ? "a private thought" : r.words || r.title || r.address.replace(/^https?:\/\/(www\.)?/i, "") }  // his own words first
    function inCorner(c) { return view.rows.filter(r => r.kind === c && !r.settled) }
    function enter() { panel.showing = name; read() }
    // From another room: this thought, in full. He pressed its words there, so the box is no secret now.
    function show(id) { if (walking) endRound(); outside = false; corner = ""; panel.showing = name; read(() => { let row = view.rows.find(r => r.id === id); if (row) { open(row); if (row.kind === "private") turnKey() } else told = "That thought is gone." }) }
    function read(then) {
        panel.call([panel.catcher, "attic"], Object.assign({box:unlocked}, walking ? {papers:queue.filter(q => q.path).map(q => q.path)} : {}), "Couldn't look into the attic. Try again.", r => {
            unread = false;
            if (!r.ok) { told = r.error; return }
            view = r; if (opened) opened = r.rows.find(x => x.id === opened.id) || null;
            if (walking) queue = queue.map(q => q.path ? r.papers.find(p => p.path === q.path) || Object.assign({}, q, {gone:true}) : r.rows.find(x => x.id === q.id) || q);
            if (then) then();
        });
    }
    function pick(c) { told = ""; opened = null; written = ""; if (corner === "private" && c !== "private") lock(); corner = corner === c ? "" : c; if (corner !== "write") panel.focusKeys() }
    function along(n) { if (walking || outside) return; let i = corners.indexOf(corner); pick(corners[i < 0 ? (n > 0 ? 1 : corners.length - 1) : (i + n + corners.length) % corners.length]) }
    function open(row) { told = ""; opened = row }
    function lock() { if (unlocked) { unlocked = false; read() } }
    function turnKey() { unlocked = true; read() }
    function leaveField() { panel.focusKeys() }
    function answer(yes) {
        if (!clue) return;
        let before = alive.length; asked = asked.concat([{clue:clue, yes:yes}]);
        let out = before - alive.length; heard = yes === null ? "That is fine." : (yes ? "Yes: " : "No: ") + (out === 1 ? "one falls." : out + " fall.");
        lock(); corner = "case"; opened = null;
    }
    function takeBack() { asked = asked.slice(0, -1); heard = "" }
    function begin() { asked = []; heard = ""; month = ""; search.text = "" }
    function write(text) {
        if (text.trim() === "") return;
        panel.call([panel.catcher, "add"].concat(writePrivate ? ["--private"] : []), text, "Couldn't save that. Try again.", r => {
            if (!r.ok) { told = r.error; return }
            let secret = writePrivate; writePrivate = false; panel.readCaught();
            read(() => { let last = view.rows[0]; written = secret || !last ? "It lies in the locked box." : "“" + panel.shorter(last.text, 60) + "” is caught. It lies in: " + names[last.kind].toLowerCase() + "." });
        });
    }

    // What can be done about one: [what the key says, what the engine is asked, how the round remembers it].
    function choices(row) {
        if (!row) return [];
        if (row.path !== undefined) return [["IT STAYS", "paper-stays", "stays"], ["TO A SHELF…", "shelf", "on a shelf"], ["LET GO", "paper-go", "in the trash"]];
        const known = ["I KNOW IT NOW", "settle", "known"], plan = ["PLAN IT", "plan", "planned"], keep = ["KEEP AS A NOTE", "keep", "on the Desk"], go = ["LET GO", "settle", "let go"], page = ["OPEN THE PAGE", "page", "read"];
        const later = [walking ? "NOT TONIGHT" : "CLOSE", "leave", "stays"];
        if (row.kind === "private" && row.text === "") return [["TURN THE KEY", "key"], later];
        if (row.settled) return row.address ? [page, keep, later] : row.kind === "private" ? [later] : [keep, later];
        return ({question: [known].concat(row.address ? [page] : [], [plan, keep, later]), link: [page, keep, go, later], word: [known, keep, go, later], remark: [plan, keep, go, later], private: [["IT IS SETTLED", "settle", "settled"], later]})[row.kind];
    }
    function choose(i) {
        let row = walking ? queue[step] : opened, choice = choices(row)[i];
        if (!choice || panel.working > 0) return;
        if (choice[1] === "shelf") { shelving = !shelving; return }
        if (choice[1] === "key") { turnKey(); return }
        if (choice[1] === "leave" && !walking) { opened = null; return }
        if (choice[1] === "page") { panel.bring({address:row.address}); if (row.settled) return }
        decide(choice[1] === "page" ? "settle" : choice[1], "", choice[2]);
    }
    property bool deciding: false  // a second press would be about the thing that is just leaving
    function decide(what, shelf, word) {
        if (deciding) return;
        deciding = true;
        let row = walking ? queue[step] : opened;
        panel.call([panel.catcher, "decide"], {what:what, id:row.path || row.id, shelf:shelf || "", opened:seen.includes(row.path)}, "Couldn't do that. Nothing was changed.", r => {
            told = r.ok ? r.said : r.error; decided = r.ok; shelving = false; deciding = false;
            if (!r.ok) return;
            if (what === "plan") panel.refresh();
            panel.readCaught(); opened = null;
            if (walking) {
                onward(row.path ? row.title : row.kind === "private" ? "something only you know" : called(row), shelf || word);
                if (away) panel.showPanel();  // back to the round, with the next one
            } else read();
        });
    }
    function onward(what, became) {
        done = done.concat([[what, became]]); step++;
        if (step === queue.length && queue.some(q => q.path)) panel.call([panel.catcher, "decide"], {what:"desk-done"}, "", () => read()); else read();
    }
    // To the paper itself: Obsidian comes to the front with it, and the lamp waits in the corner.
    function openPaper(row) { panel.bring({note:row.path}, () => { told = ""; seen = seen.concat([row.path]); away = true }) }
    // Back in the room. He may have moved or deleted the paper himself: then the lamp goes on.
    function returned() {
        away = false; panel.showing = name;
        read(() => { let row = queue[step]; if (row && row.gone) { told = "“" + row.title + "” is no longer on the Desk."; decided = false; onward(row.title, "moved by you") } });
    }
    property bool decided: false   // what is told is a decision that was just written
    readonly property bool canUndo: view.undo && decided && told !== ""  // never an older one
    function undo() {
        panel.call([panel.catcher, "undecide"], null, "Couldn't take that back.", r => {
            told = r.ok ? r.said : r.error; if (!r.ok) return;
            if (walking && step > 0) { step--; done = done.slice(0, -1) }
            panel.refresh(); panel.readCaught(); read();
        });
    }
    function startRound() {
        opened = null; outside = false; corner = ""; told = ""; unlocked = false; begin(); done = []; seen = []; away = false;
        read(() => { queue = view.round.map(id => view.rows.find(r => r.id === id)).filter(r => r).concat(view.papers); step = 0 });
    }
    function endRound() { away = false; seen = []; step = -1; queue = []; done = []; shelving = false; told = ""; unlocked = false; read() }

    function key(event) {
        let enter = event.key === Qt.Key_Return || event.key === Qt.Key_Enter, esc = event.key === Qt.Key_Escape, digit = "12345678".indexOf(event.text), row = walking ? queue[step] : opened, t = event.text;
        if (t === "u" && canUndo && !panel.takeBack) undo();
        else if (row && enter && row.kind === "private" && row.text === "") turnKey();
        else if (row && t !== "" && digit >= 0) choose(digit);
        else if (row && row.path && t === "o") openPaper(row);
        else if (walking) { if (esc || (enter && step >= queue.length)) endRound(); else if (enter) return; else if (!["y", "n", "?", "+", "r", "/", "w"].includes(t)) return }
        else if (opened) { if (esc) opened = null; else return }
        else if (outside) { if (enter || esc) outside = false; else if (t === "/") search.start(); else return }
        else if (esc && corner !== "") pick(corner);
        else if (enter && corner === "private" && !unlocked && counts.private > 0) turnKey();
        else if (enter) outside = true;
        else if (event.key === Qt.Key_Tab) along(1);
        else if (event.key === Qt.Key_Backtab) along(-1);
        else if (event.key === Qt.Key_Backspace && asked.length > 0) takeBack();
        else if (t === "+" && stage.item && stage.item.page !== undefined) stage.item.page++;
        else if (t === "/") search.start();
        else if (t === "w") pick("write");
        else if (t === "r") startRound();
        else if (clue && ["y", "n", "?"].includes(t)) answer(t === "y" ? true : t === "n" ? false : null);
        else return;
        event.accepted = true;
    }

    Item {
        Layout.fillWidth: true; implicitHeight: 572
        Item {
            id: scene; width: 873; height: 570; x: (parent.width - width) / 2; clip: true
            // Each half of the room is drawn once for each light; the new picture comes up over the old one.
            component Lit: Item {
                id: lit; property string picture: ""
                onPictureChanged: { if (picture === "") return; before.source = now.source; now.source = picture; if (Theme.reducedMotion) return; now.opacity = 0; rise.restart() }
                Image { id: before; anchors.fill: parent; smooth: false }
                Image { id: now; anchors.fill: parent; smooth: false }
                NumberAnimation { id: rise; target: now; property: "opacity"; to: 1; duration: 380; easing.type: Easing.OutQuad }
            }
            Lit { width: parent.width; height: AtticArt.seam * 3; picture: loft.here ? AtticArt.room(false, loft.none, "", loft.dark ? [[145, 150, 120, 0.16]] : loft.walking ? [[190, 60, 90, 0.35]].concat(loft.atDesk ? [[70, 126, 74, 1.7]] : []) : [[74, 126, 74, loft.atDesk ? 1.7 : 1.1]], !loft.dark) : "" }
            Lit { y: AtticArt.seam * 3; width: parent.width; height: parent.height - y; picture: loft.here ? AtticArt.room(true, loft.counts, loft.spot, loft.lamps(), !loft.dark) : "" }
            Repeater {  // out of the window, a star for each thought
                model: loft.view.rows.slice(0, 200)
                Rectangle {
                    required property var modelData
                    x: 3 * Math.round(AtticArt.sash.x + 4 + AtticArt.seed(modelData.id + "x") * (AtticArt.sash.width - 9)); y: 3 * Math.round(AtticArt.sash.y + 13 + AtticArt.seed(modelData.id) * (AtticArt.sash.height - 34)); width: 3; height: 3; color: "#ffdc8a"
                    opacity: loft.alive.some(r => r.id === modelData.id) ? 1 : 0.2; Behavior on opacity { enabled: !Theme.reducedMotion; NumberAnimation { duration: 500 } }
                }
            }

            Item {  // the window
                visible: !loft.outside; x: AtticArt.sash.x * 3; y: AtticArt.sash.y * 3; width: AtticArt.sash.width * 3; height: AtticArt.sash.height * 3
                Quiet { visible: !loft.walking; anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 6 } letter: "⏎"; label: "step out"; onPressed: loft.outside = true }
                MouseArea { anchors.fill: parent; z: -1; enabled: !loft.walking; cursorShape: Qt.PointingHandCursor; onClicked: loft.outside = true }
            }
            Column {  // the detective
                visible: !loft.walking && !loft.unread; x: 18; y: 212; width: 270; spacing: 5
                Small { visible: loft.clue !== null; text: loft.clue ? loft.clue[0] : "" }
                Glow { width: parent.width; wrapMode: Text.Wrap; maximumLineCount: 2; size: 24; color: Theme.p.hi; text: loft.clue ? loft.clue[1] : loft.view.rows.length === 0 ? "Nothing up here yet." : loft.alive.length === 0 ? "Nothing fits all that." : loft.few ? (loft.alive.length === 1 ? "It was this one." : "One of these?") : "I have no more questions." }
                Row { visible: loft.clue !== null; spacing: 6; Key { letter: "y"; label: "YES"; onPressed: loft.answer(true) } Key { letter: "n"; label: "NO"; onPressed: loft.answer(false) } Key { letter: "?"; label: "NOT SURE"; onPressed: loft.answer(null) } }
                Row { spacing: 12; Small { visible: text !== ""; anchors.verticalCenter: parent.verticalCenter; text: loft.heard; color: Theme.p.read } Quiet { visible: loft.asked.length > 0; letter: "⌫"; label: "take back"; onPressed: loft.takeBack() } }
            }
            Item {  // the curtain, and what is behind it
                id: theatre
                readonly property bool open: loft.corner !== "" && !loft.walking
                x: AtticArt.stage.x * 3; y: AtticArt.stage.y * 3; width: AtticArt.stage.width * 3; height: AtticArt.stage.height * 3; clip: true
                Loader {
                    id: stage; anchors.fill: parent; active: loft.here && (loft.corner !== "" || left.x < 0); visible: active
                    property string last: "case"  // stays in sight while the curtain closes
                    sourceComponent: last === "case" ? caseView : cornerView
                    Connections { target: loft; function onCornerChanged() { if (loft.corner !== "") stage.last = loft.corner; if (theatre.open && !Theme.reducedMotion) opening.restart() } }
                }
                Component { id: caseView; AtticCase { attic: loft } }
                Component { id: cornerView; AtticStage { attic: loft; corner: stage.last } }
                Image { id: left; width: 294; height: parent.height; smooth: false; source: AtticArt.curtain; x: theatre.open ? -width - 1 : 0; Behavior on x { enabled: !Theme.reducedMotion && !opening.running; NumberAnimation { duration: 480; easing.type: Easing.InOutCubic } } }
                Image { width: 294; height: parent.height; smooth: false; mirror: true; source: AtticArt.curtain; x: parent.width - width - left.x }
                NumberAnimation { id: opening; target: left; property: "x"; from: -90; to: -left.width - 1; duration: 520; easing.type: Easing.InOutCubic }
                Column {
                    visible: left.x === 0 && !theatre.open && !loft.walking && !loft.unread; anchors.centerIn: parent; spacing: 10
                    Key { anchors.horizontalCenter: parent.horizontalCenter; filled: loft.evening; color: loft.evening ? Theme.p.hi : Theme.p.bg; letter: "r"; label: "TAKE THE LAMP: THE EVENING ROUND"; onPressed: loft.startRound() }
                    Key { anchors.horizontalCenter: parent.horizontalCenter; color: Theme.p.bg; label: "DRAW THE CURTAIN: EVERYTHING"; onPressed: loft.pick("case") }
                }
                Loader { anchors.fill: parent; active: loft.here && loft.walking; visible: active; sourceComponent: Component { AtticRound { attic: loft } } }
            }
            Repeater {  // the things, each with its name on the floor
                model: loft.corners
                Item {
                    id: thing; required property string modelData
                    readonly property var spot: AtticArt.spots[modelData]
                    readonly property bool low: modelData !== "write"
                    readonly property bool lit: loft.spot === modelData || touch.containsMouse
                    visible: !loft.walking || low; x: spot[0] * 3 - 8; width: spot[1] * 3 + 16; y: low ? (AtticArt.stand - 40) * 3 : (AtticArt.desk.y - 26) * 3; height: low ? 40 * 3 + 24 : 26 * 3
                    Rectangle { visible: thing.low; anchors.horizontalCenter: parent.horizontalCenter; y: 40 * 3 + 2; width: label.implicitWidth + 8; height: 20; color: "#c00c0a04"
                        Row { id: label; anchors.centerIn: parent; spacing: 5; Glow { size: 16; text: loft.names[thing.modelData].replace(/^The (.)/, (_, c) => c.toUpperCase()); glowing: thing.lit; color: thing.lit ? Theme.p.hi : Theme.p.text } Small { anchors.verticalCenter: parent.verticalCenter; text: loft.unread ? "" : loft.counts[thing.modelData]; color: thing.lit ? Theme.p.hi : Theme.p.muted } } }
                    MouseArea { id: touch; anchors.fill: parent; enabled: !loft.walking; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: loft.pick(thing.modelData) }
                }
            }
            MouseArea { visible: !loft.walking; x: AtticArt.lamp.x * 3; y: AtticArt.lamp.y * 3; width: AtticArt.lamp.width * 3; height: AtticArt.lamp.height * 3; cursorShape: Qt.PointingHandCursor; onClicked: loft.startRound() }

            Loader { anchors.fill: parent; active: loft.here && loft.outside; visible: active; sourceComponent: Component { AtticSky { attic: loft } } }
            Loader {
                active: loft.opened !== null; visible: active; width: 520; anchors { horizontalCenter: parent.horizontalCenter; horizontalCenterOffset: loft.outside ? 0 : 144 } y: Math.max(8, loft.outside ? (parent.height - height) / 2 - 30 : (AtticArt.stage.y + AtticArt.stage.height / 2) * 3 - height / 2)
                sourceComponent: Component { AtticCard { attic: loft; row: loft.opened } }
            }
            RowLayout {
                x: 12; width: parent.width - 24; y: parent.height - 38; height: 32; spacing: 12
                CardField { id: search; visible: !loft.walking; Layout.preferredWidth: 380; eager: false; hint: "A word you remember  /"; onLeave: loft.panel.focusKeys(); onEntered: loft.panel.focusKeys(); onEdited: { loft.opened = null; if (!loft.outside && text.trim() !== "") { loft.lock(); loft.corner = "case" } } }
                Rectangle { visible: loft.told !== ""; Layout.fillWidth: true; Layout.fillHeight: true; color: "#e00c0a04"; Glow { anchors { left: parent.left; right: parent.right; leftMargin: 8; verticalCenter: parent.verticalCenter } elide: Text.ElideRight; size: 20; color: Theme.p.hi; text: loft.told } }
                Item { visible: loft.told === ""; Layout.fillWidth: true }
                Key { visible: loft.canUndo; color: Theme.p.bg; letter: "u"; label: "UNDO"; onPressed: loft.undo() }
                Key { visible: loft.walking && loft.step < loft.queue.length; color: Theme.p.bg; label: "LEAVE THE ROUND"; onPressed: loft.endRound() }
            }
        }
    }
    // Where the light is: with the round, at the thing in use, else on the desk.
    readonly property bool dark: walking && step >= queue.length
    readonly property string spot: !walking ? corner : dark ? "" : queue[step] && queue[step].kind ? queue[step].kind : ""
    readonly property bool atDesk: spot === "write" || (walking && !dark && spot === "")
    readonly property var none: ({question:0, link:0, word:0, remark:0, private:0})
    function lamps() {
        const at = AtticArt.spots[spot];
        if (dark) return [[145, 150, 120, 0.16]];
        return (walking && !atDesk ? [] : [[74, 126, 74, atDesk ? 1.7 : 1.1]]).concat(at && spot !== "write" ? [[at[0] + at[1] / 2, 150, 44, 1.8]] : walking ? [] : [[190, 150, 90, 0.5]]);
    }
}
