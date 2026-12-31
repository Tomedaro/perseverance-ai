import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Hyprland
import QtQuick
import QtQuick.Layouts

ShellRoot {
    id: root
    readonly property string engine: Quickshell.env("PERSEVERANCE_HOME_CMD")
    readonly property string listener: Quickshell.env("PERSEVERANCE_LISTEN_CMD")
    readonly property string catcher: Quickshell.env("PERSEVERANCE_CATCH_CMD")
    readonly property string dayer: Quickshell.env("PERSEVERANCE_DAY_CMD")
    readonly property bool checked: Quickshell.env("PERSEVERANCE_CHECK") === "1"  // by dev/panel-check.sh: messages wait to be read
    property var viewData: null
    // The hours of the user's day, in minutes, as the engine has them; these count only until home is read.
    readonly property var hours: viewData ? viewData.hours : ({first:420, last:1365, evening:1080, late:1260, night:240, step:15, unknown:30, parts:{morning:"", afternoon:"", evening:""}})
    property bool shown: false
    property bool reading: false
    property bool crashed: false
    property var problems: null
    property bool refreshPending: false
    property string problemId: ""
    property bool linking: false
    property string toast: ""
    property var takeBack: null       // what UNDO does about what was just told; null = nothing
    property bool changing: false
    property var toChange: []         // pressed while another change was being written; none is dropped
    property var inflight: ({})
    property var screenTarget: null
    // The workspace the launcher opened the panel on; leaving it hides the panel ("" = none).
    property string homeWorkspace: ""
    property var moments: []
    property string listening: ""    // the moment being played
    property string listenNext: ""   // pressed while another clip was still stopping
    property var listenLast: ({})    // last clip ID per moment, for rotation
    // The rooms (docs/features/home.md). Where they lie, what their doors say and which key leads there is written in each of them.
    readonly property var rooms: [nowView, tasksRoom, caughtRoom, goalsRoom, talkView, pastView, atticRoom, lettersRoom, labRoom]
    readonly property var doors: rooms.filter(r => r.door !== "")
    property string showing: "now"
    readonly property var page: rooms.find(r => r.name === showing) || nowView
    readonly property var beside: [[-1, 0], [1, 0], [0, -1], [0, 1]].map(d => ({side:Qt.point(d[0], d[1]), room:doors.find(r => r.place.x === page.place.x + d[0] && r.place.y === page.place.y + d[1])})).filter(d => d.room)
    readonly property var arrows: ({[Qt.Key_Left]:[-1, 0], [Qt.Key_Right]:[1, 0], [Qt.Key_Up]:[0, -1], [Qt.Key_Down]:[0, 1]})
    property point cameFrom           // the place of the room shown before, for the way the next one slides in
    onPageChanged: {
        if (page !== nowView) { caughtRoom.fold(); stopListening() }
        scroller.contentY = 0;
        let x = page.place.x - cameFrom.x, y = page.place.y - cameFrom.y;
        cameFrom = page.place;
        if (shown && !Theme.reducedMotion && (x || y)) { arriving.stop(); slide.x = Math.sign(x) * 240; slide.y = Math.sign(y) * 160; scroller.opacity = 0; arriving.start() }
    }
    ParallelAnimation {
        id: arriving
        NumberAnimation { target: slide; properties: "x,y"; to: 0; duration: 280; easing.type: Easing.OutCubic }
        NumberAnimation { target: scroller; property: "opacity"; to: 1; duration: 220 }
    }
    readonly property real most: window.height - 106    // the height a room may ask for
    readonly property alias space: scroller.height      // and the one it has
    property double viewReadAt: 0
    // Where the user left off (change 0023).
    property string asking: ""        // the card's field is open: "stop" or "line"
    property bool askOnRead: false    // opened with its own shortcut: ask as soon as home is read
    property string placeSay: ""
    property string placeUndo: ""      // the engine's command that takes it back; "" = none does
    property bool placeBusy: false
    // What START opens, being asked or changed (change 0024): {id, title, scope, edit, options, keep, all, workspace, adding}
    property var learning: null
    property string learnSay: ""
    property bool learnBusy: false
    property var appList: []          // installed applications, read when one is being added
    // The Coach card: "" = none, "small", "full", "stop", "stuck", "tired", "thinking", "reply", "learn", "done",
    // or, with something prepared, "speak", "said", "after" and "preparing" (another one is on its way)
    property string coach: ""
    property string coachMonitor: ""  // where the card was asked for; "" = where the task's workspace is
    property bool coachHovered: false
    property string coachNote: ""
    property string startedId: ""     // just started: its card opens once
    property string fiveId: ""        // five minutes of this one were offered: at START they begin to run
    property int coachTurn: 0         // an answer to an older question is ignored
    property string stuckSaid: ""
    property string step: ""          // the smaller step ChatGPT offered
    property string stepSay: ""       // why there is none
    property var steps: []            // offered since "I'm stuck" was pressed
    // Something to say, prepared in advance (change 0027). The engine keeps it; `speaking` is what the card shows of it.
    property var speaking: null       // {id, key, question, words, begin, example, shown, begun}
    // What he says aloud (ADR 0026). null = nothing; stage: "asking" (the first time), "opening", "recording", "hearing", "reading"
    // (ChatGPT has the text), "done" or "failed"; with text, said, better, why, good, kept, note or error.
    property var ear: null
    property int earSeconds: 0
    readonly property bool canHear: !!onTask && !!onTask.prepare && !!viewData.aloud && viewData.aloud.languages.includes(onTask.prepare.language)
    onCoachChanged: if (coach !== "speak") stopEar(false)
    property string preparing: ""     // the task something is being prepared for
    property var toPrepare: []
    property string prepareSay: ""
    property string putAwayId: ""     // NOT THIS was pressed for this task
    property bool offerStop: false
    property string coachTold: ""
    property int working: 0           // engine calls under way
    property double time: Date.now()  // moves the clock while the panel stays open
    Timer { interval: 60000; repeat: true; running: root.shown; onTriggered: root.time = Date.now() }
    function clockAfter(start, since) { return Math.min(1439, start + Math.max(0, Math.floor((time - since) / 60000))) }
    readonly property int homeNow: viewData ? clockAfter(Days.minutesOf(viewData.clock), viewReadAt) : hours.first
    readonly property bool isEvening: !!viewData && viewData.state !== "incomplete" && (homeNow >= hours.evening || homeNow < hours.night)
    readonly property bool resumable: !!viewData && viewData.state !== "incomplete" && !crashed && problems === null
    readonly property var onTask: resumable ? viewData.resume.on : null
    // While he rests nothing invites back to work; the place is there the next day.
    readonly property bool atRest: !!viewData && viewData.resting && !onTask
    readonly property var placeTask: resumable && !atRest ? viewData.resume.place : null
    // What is planned for now comes before a place, unless it is the same task.
    readonly property bool placeTop: onTask !== null || (placeTask !== null && (!["now", "choose"].includes(viewData.state) || (viewData.state === "now" && viewData.now[0].id === placeTask.id)))
    readonly property bool onHyprland: !!Quickshell.env("HYPRLAND_INSTANCE_SIGNATURE")
    Timer { id: toastTimer; interval: root.checked ? 600000 : root.takeBack ? 15000 : 6000; onTriggered: { root.toast = ""; root.takeBack = null } }
    function say(s, undo) { toast = s; takeBack = undo || null; toastTimer.restart() }
    function screenForFocus(name) {
        let monitor = name || (onHyprland && Hyprland.focusedMonitor ? Hyprland.focusedMonitor.name : "");
        let screens = Quickshell.screens;
        if (monitor) for (let i = 0; i < screens.length; ++i) if (screens[i].name === monitor) return screens[i];
        return screens.length ? screens[0] : null;
    }
    function showPanel(monitor, workspace) {
        screenTarget = screenForFocus(monitor); homeWorkspace = workspace || ""; shown = true; problems = null;
        let back = Date.now() - leftAt < 600000; leftAt = 0;
        if (!back) { showing = "now"; nowView.reset(); tasksRoom.reset(); caughtRoom.reset(); goalsRoom.reset() }
        if (atticRoom.away) atticRoom.returned();  // the round waits where he left it
        placeSay = ""; prepareSay = ""; asking = ""; askOnRead = false; time = Date.now();
        if (coach !== "learn") learning = null;
        stopEar(false); showCoach(onTask ? "small" : "");
        if (!momentsProcess.running) momentsProcess.running = true;
        readCaught(); refresh(); Qt.callLater(() => root.focusKeys());
    }
    function hidePanel() {
        if (shown) learning = null;
        shown = false; asking = ""; problems = null; stopListening();
    }
    // He goes to a note or a page. For ten minutes the panel opens again where he was, with the same thing picked.
    property double leftAt: 0
    function leave() { leftAt = Date.now(); hidePanel() }
    // Opens a note or a page where it belongs, goes there, and is out of the way. `then`: only when it did.
    function bring(what, then) { callHome(["show"], what, "Couldn't open that.", r => { if (!r.ok) { say(r.error); return } if (then) then(); leave() }) }
    // Scrolls a selected row into view, once the rows have their places.
    function reveal(row) {
        Qt.callLater(() => {
            if (!row || !row.visible) return;
            let y = row.mapToItem(scroller.contentItem, 0, 0).y, end = y + row.height, room = Math.max(0, scroller.contentHeight - scroller.height);
            if (y < scroller.contentY) scroller.contentY = Math.max(0, y - 8);
            else if (end > scroller.contentY + scroller.height) scroller.contentY = Math.min(room, end - scroller.height + 8);
        });
    }
    function focusKeys() { keys.forceActiveFocus() }
    function refresh() {
        if (reading) { refreshPending = true; return; }
        reading = true; crashed = false;
        viewProcess.command = [engine, "view"]; viewProcess.running = true;
    }
    function action(verb, row, indexes) {
        let id = row ? row.id : "@goals";
        if (inflight[id]) return;
        if (verb === "start" || verb === "retry") stopListening();
        let next = Object.assign({}, inflight); next[id] = true; inflight = next;
        // Start moves to a fresh workspace; a failure list must survive that switch.
        if (verb === "start" || verb === "retry") homeWorkspace = "";
        let args = [engine, verb];
        if (row) args.push(row.id);
        if (indexes) for (let n of indexes) args.push(String(n));
        actionComponent.createObject(root, {command:args, verb:verb, row:row, rowId:id, running:true});
    }
    function finishedAction(proc, result) {
        let next = Object.assign({}, inflight); delete next[proc.rowId]; inflight = next;
        if (!result || !result.ok) { say(result && result.error ? result.error : "Perseverance couldn't complete that action."); return }
        if (proc.verb === "start" || proc.verb === "retry") {
            startedId = proc.rowId;
            if (fiveId === proc.rowId) fiveTimer.restart();
            fiveId = "";
            if ((result.failed && result.failed.length) || result.workspace_failed) { problems = Object.assign({title:proc.row && proc.row.title || (problems ? problems.title : "")}, result); problemId = proc.rowId; showing = "now" }  // NOW tells what did not open
            else hidePanel();
            refresh();
        } else if (proc.verb === "back") hidePanel(); else leave();
    }
    // One change to one task (ADR 0024), the same from every room: written at once, told, and UNDO beside it.
    function canChange(row) { return !!row && row.id.startsWith("task:") && !row.repeats }
    function change(row, what, then) {
        if (canChange(row)) tell(["change", row.id, what], null, then);
        else say(row && row.repeats ? "It repeats. Only TaskNotes moves it on to its next day." : "That is a time block of your daily note. Change it in Obsidian.");
    }
    // `then`: for a room that knows what to do with the answer.
    function tell(args, input, then) {
        toChange = toChange.concat([{args:args, input:input, then:then}]); changeNext();
    }
    function changeNext() {
        if (changing || !toChange.length) return;
        let next = toChange[0], undoing = next.args[0] === "undo-change";
        toChange = toChange.slice(1); changing = true; placeSay = ""; placeUndo = "";  // there is one way back, for the last change
        callHome(next.args, next.input, "Couldn't change that. Try again.", r => {
            changing = false; say(r.ok ? r.said : r.error, r.ok && !undoing ? undoChange : null);
            if (next.then) next.then(r);
            if (r.ok && r.prepare && r.prepare.length) prepareRows(r.prepare);
            if (toChange.length) changeNext(); else refresh();
        });
    }
    function undoChange() { tell(["undo-change"], null) }
    // The letters that mean the same wherever a task is picked.
    function taskKey(typed, row) {
        if (typed === "d") change(row, "done");
        else if (typed === "t") change(row, "day:" + dayIn(1));
        else if (typed === "l") change(row, "let-go");
        else if (typed === "o") action("open", row);
        else return false;
        return true;
    }
    function goalAnswered(goal) { callHome(["goal-answered", "--", goal], null, "", () => refresh()) }
    // The day as the engine has it: what is shown and what is written are about the same one. `n` days after it.
    function dayIn(n) { return Days.before(viewData ? viewData.day : Days.iso(Days.dayAt(0)), -n) }
    function lateNow() { return (viewData ? homeNow : new Date().getHours() * 60) >= hours.late }
    // Rest on purpose: nothing is offered, and no pause comes up, until the night is over or he starts something.
    function rest(on) { callHome([on ? "rest" : "wake"], null, "Couldn't save that. Try again.", r => { if (!r.ok) say(r.error); nowView.reset(); refresh() }) }
    // Resume (change 0023): the engine owns the places; the panel shows them and passes on what was pressed.
    function carryOn() { if (onTask && onTask.back) action("back", null); else action("start", onTask || placeTask) }
    function stopHere() { if (onTask) { nowView.reset(); placeSay = ""; asking = "stop" } }
    // `undo`: the command that takes it back, or "". Without `told` the engine says what happened.
    function setPlace(args, input, told, undo) {
        if (placeBusy) return;
        placeBusy = true;
        let task = onTask;
        callHome(args, input, "Couldn't save that. Try again.", r => {
            placeBusy = false; asking = "";
            // A finished task is a change like any other: in the panel it is told where they all are, with the same UNDO.
            if (shown && r.ok && undo === "undo-change") { say(r.said, undoChange); placeSay = ""; placeUndo = "" }
            else { toast = ""; takeBack = null; placeSay = r.ok ? told || r.said : r.error; placeUndo = r.ok ? undo : "" }
            learning = r.ok && task && r.apps && r.apps.length ? learnFrom(task, r.apps) : null; learnSay = "";
            // In the card a line that wasn't saved stays in its field.
            if (!shown && (r.ok || coach !== "stop")) showCoach(learning ? "learn" : "done");
            focusKeys(); refresh();
        });
    }
    function undoPlace() { setPlace([placeUndo], null, placeUndo === "undo-change" ? "" : "Undone.", "") }
    // The open applications are looked at only here, and only while nothing is remembered for this task.
    function lookToo(args) { return onTask.kit ? args : args.concat(["--look"]) }
    function stopTask(text) { if (onTask) setPlace(lookToo(["stop"]), {line:text}, text.trim() ? "Your place is saved." : "Saved without a line.", "undo-place") }
    function saveLine(text) {
        if (asking === "stop") stopTask(text);
        else if (placeTask) setPlace(["line", placeTask.id], {line:text}, "Your line is changed.", "undo-place");
    }
    // For a task that is over, only what its project should open is still worth asking.
    function finishTask() { if (onTask) { setPlace(onTask.scope ? lookToo(["finish"]) : ["finish"], null, "", onTask.repeats ? "" : "undo-change") } }
    // What START opens (change 0024). Options are "app:ID", "page:URL" or "step:N" of what is remembered already.
    readonly property string learnTitle: !learning ? "" : learning.edit ? "What should open for “" + learning.title + "”?" : "Open these next time?"
    function learnFrom(task, apps) {
        let options = apps.map(a => ({key:"app:" + a.id, label:a.name}));
        return {id:task.id, title:task.title, scope:task.scope || null, edit:false, options:options, keep:options.slice(0, 5).map(o => o.key), all:!!task.scope, workspace:0, adding:false};
    }
    function editOpens(row) {
        let options = (row.kit ? row.kit.labels : []).map((l, i) => ({key:"step:" + i, label:l}));
        placeSay = ""; learnSay = "";
        learning = {id:row.id, title:row.title, scope:row.scope || null, edit:true, options:options, keep:options.map(o => o.key), all:row.kit ? row.kit.all : !!row.scope, workspace:row.kit ? row.kit.workspace || 0 : 0, adding:false, prepare:row.prepare || null};
        if (!options.length) addOpen();
    }
    function patchLearning(patch) { if (learning) learning = Object.assign({}, learning, patch); learnSay = "" }
    function toggleOpen(key) { patchLearning({keep:learning.keep.includes(key) ? learning.keep.filter(k => k !== key) : learning.keep.concat([key])}) }
    function addOpen() {
        patchLearning({adding:true});
        callHome(["apps"], null, "", r => { if (r.ok) appList = r.apps });
    }
    function appMatches(text) {
        let t = text.trim().toLowerCase();
        if (t === "") return [];
        return appList.filter(a => a.name.toLowerCase().includes(t) && !learning.options.some(o => o.key === "app:" + a.id))
            .sort((a, b) => b.name.toLowerCase().startsWith(t) - a.name.toLowerCase().startsWith(t)).slice(0, 6);
    }
    function addOption(key, label) { patchLearning({adding:false, options:learning.options.filter(o => o.key !== key).concat([{key:key, label:label}]), keep:learning.keep.filter(k => k !== key).concat([key])}) }
    function addApp(app) { addOption("app:" + app.id, app.name) }
    function enterOpen(text) {
        let t = text.trim(), found = appMatches(t);
        if (/^(https?:\/\/)?[^\s\/]+\.[^\s\/.]{2,}(\/\S*)?$/i.test(t)) {
            let url = /^https?:\/\//i.test(t) ? t : "https://" + t;
            addOption("page:" + url, url.replace(/^https?:\/\/(www\.)?/i, "").split(/[\/?#]/)[0]);
        } else if (found.length) addApp(found[0]);
        else { learnSay = t === "" ? "" : "No app with that name. A page needs its address."; return false }
        return true;
    }
    function listOf(names) { return names.length < 2 ? names.join("") : names.slice(0, -1).join(", ") + " and " + names[names.length - 1] }
    function shorter(s, n) { return s.length > n ? s.slice(0, n - 1) + "…" : s }
    function saveOpens() {
        let l = learning;
        if (!l || learnBusy) return;
        learnBusy = true;
        callHome(["remember", l.id], {keep:l.keep, all:l.all, workspace:l.workspace}, "Couldn't save that. Try again.", r => {
            learnBusy = false;
            if (!r.ok) { learnSay = r.error; return }
            learning = null; placeUndo = "";
            placeSay = "START will open " + (listOf(r.opens) || "nothing") + (l.all ? " for " + l.scope : " for this task") + (l.workspace ? ", on workspace " + l.workspace : "") + ".";
            if (!shown) showCoach("done");
            refresh();
        });
    }
    function dismissLearning() { learning = null; learnSay = ""; if (!shown) showCoach("done") }
    function learnKey(event) {
        if (!learning) return false;
        if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) saveOpens();
        else if (event.key === Qt.Key_Escape) dismissLearning();
        else return false;
        return true;
    }
    // The Coach card (change 0024): in the corner of the started task's workspace while home is hidden.
    readonly property string taskMonitor: {
        if (!onTask) return "";
        if (!onHyprland) return Quickshell.screens.length ? Quickshell.screens[0].name : "";
        let found = onTask.workspace ? Hyprland.monitors.values.find(m => m.activeWorkspace && String(m.activeWorkspace.id) === onTask.workspace) : null;
        return found ? found.name : "";
    }
    readonly property string coachWhere: coachMonitor || taskMonitor
    readonly property var coachScreen: { let name = coachWhere, screens = Quickshell.screens; for (let i = 0; i < screens.length; ++i) if (screens[i].name === name) return screens[i]; return null }
    readonly property bool coachAsks: ["stop", "stuck", "learn", "said"].includes(coach)
    readonly property bool coachOn: !shown && coach !== "" && coachScreen !== null && (onTask !== null || ["learn", "done"].includes(coach))
    function showCoach(state) {
        // Anything but the small fire stays where it was opened, until it is done.
        if (state === "full" && speakable() && coachNote === "") {
            state = "speak"; ear = null;
            if (!speaking || speaking.id !== onTask.id || speaking.key !== onTask.prepare.set.key)
                speaking = Object.assign({id:onTask.id, shown:[], begun:false}, onTask.prepare.set);
        }
        coachMonitor = ["", "small"].includes(state) ? "" : ["full", "speak"].includes(state) ? coachMonitor : coachWhere || (screenForFocus("") || {name:""}).name;
        if (["stop", "full", "speak"].includes(state)) placeSay = "";
        if (state === "small") { coachNote = ""; offerStop = false }
        coach = state;
    }
    function cardKey() {
        if (!shown && coach === "learn") return true;
        if (!onTask) return false;
        if (shown) { showing = "now"; stopHere(); return true }
        if (["full", "speak"].includes(coach)) showCoach("stop");
        else if (!["stop", "stuck", "thinking", "said", "preparing"].includes(coach)) { coachMonitor = (screenForFocus("") || {name:""}).name; showCoach("full") }
        return true;
    }
    onOnTaskChanged: {
        if (onTask) {
            if (startedId === onTask.id) {
                startedId = ""; putAwayId = ""; coachNote = ""; showCoach("full");
                if (onTask.prepare && onTask.prepare.allowed === true && !onTask.prepare.ready) prepareRows([onTask.id]);
            } else if (coach === "") showCoach("small");
            else if (["full", "preparing"].includes(coach) && speakable()) showCoach("full");  // it has just become ready
        }
        else { fiveTimer.stop(); if (!["", "learn", "done"].includes(coach)) showCoach("") }
    }
    readonly property alias resting: restTimer.running
    readonly property alias restTime: restTimer.interval
    function fiveMore() { fiveTimer.restart(); showCoach("full") }
    Timer { id: restTimer; interval: root.coachNote !== "" || (root.onTask && root.preparing === root.onTask.id) ? 20000 : 9000; running: root.coachOn && root.coach === "full" && !root.coachHovered; onTriggered: root.showCoach("small") }
    Timer { interval: root.checked ? 600000 : 6000; running: root.coachOn && root.coach === "done" && !root.coachHovered; onTriggered: root.showCoach(root.onTask ? "small" : "") }
    Timer { id: fiveTimer; interval: 300000; onTriggered: if (["small", "full"].includes(root.coach)) { root.coachNote = "That was five minutes. Stop here, or go on."; root.showCoach("full") } }
    // A start from an earlier day, or a task finished in Obsidian, should not keep its fire.
    Timer { interval: 1800000; repeat: true; running: root.onTask !== null && !root.shown; onTriggered: root.refresh() }
    function askSmaller(words) {
        if (!onTask || words.trim() === "") return;
        let turn = ++coachTurn;
        stuckSaid = words; step = ""; showCoach("thinking");
        callDay(["smaller"], {title:onTask.title, words:words, before:steps}, "No answer came back. You can ask again.", r => {
            if (turn !== coachTurn || coach !== "thinking") return;
            if (r.ok) { step = r.step; steps = steps.concat([r.step]) }
            else stepSay = r.error;
            showCoach("reply");
        });
    }
    // Something to say (change 0027).
    function speakable() { return !!onTask && !!onTask.prepare && !!onTask.prepare.set && putAwayId !== onTask.id }  // not a property: it would lag behind onTask
    function readyMark(row) { return !row.prepare ? "" : row.prepare.ready ? "◆ ready" : preparing === row.id ? "◇ preparing…" : "" }
    function readyLine(row) { return !row.prepare ? "" : row.prepare.ready ? "◆ READY  a question, a few words and a way to begin" : preparing === row.id ? "◇ preparing something to say…" : "" }
    function prepareRows(ids) { toPrepare = toPrepare.concat(ids.filter(id => !toPrepare.includes(id) && id !== preparing)); prepareNext() }
    // One at a time, in the background. The first failure ends the queue: the next would fail the same way.
    function prepareNext() {
        if (preparing !== "" || !toPrepare.length) return;
        preparing = toPrepare[0]; toPrepare = toPrepare.slice(1);
        callDay(["prepare", preparing], null, "Nothing could be prepared. START works as always.", r => {
            preparing = "";
            if (!r.ok) { toPrepare = []; prepareSay = r.error }
            else if (!toPrepare.length && !r.late) prepareSay = "";
            refresh(); prepareNext();
        });
    }
    function allowPreparing(language, yes, id) {
        callHome(["allow", language, yes ? "yes" : "no"], null, "Couldn't save that. Try again.", r => {
            if (!r.ok) { prepareSay = r.error; return }
            if (learning && learning.prepare) patchLearning({prepare:Object.assign({}, learning.prepare, {allowed:yes})});
            prepareSay = yes ? "Yes. The first one takes a few seconds." : "Nothing will be prepared for " + language + ".";
            if (!yes) toPrepare = [];  // what another language still needs is prepared at START
            if (yes && id !== "") prepareRows([id]);
            refresh();
        });
    }
    function showOne(row) {
        if (preparing !== "") return;
        preparing = row.id; prepareSay = "Preparing one. It starts by itself in a few seconds.";
        callDay(["prepare", row.id, "--once"], null, "Nothing came back this time.", r => {
            preparing = ""; prepareSay = !r.ok ? r.error : r.fits || r.late ? "" : "“" + row.title + "” is not something to say aloud, so nothing was prepared.";
            if (r.ok && r.fits && shown && !onTask) action("start", row); else refresh();
        });
    }
    function toggleWord(index) { speaking = Object.assign({}, speaking, {shown:speaking.shown.includes(index) ? speaking.shown.filter(i => i !== index) : speaking.shown.concat([index])}) }
    function showBeginning() { speaking = Object.assign({}, speaking, {begun:true}) }
    function speakUp() { if (viewData.aloud.correct === null) ear = {stage:"asking"}; else startEar() }
    function allowEar(yes, then) {
        callDay(["ear", yes ? "yes" : "no"], null, "Couldn't save that. Try again.", r => {
            if (r.ok) viewData = Object.assign({}, viewData, {aloud:Object.assign({}, viewData.aloud, {correct:yes})});
            if (then) then(r);
        });
    }
    function answerEar(yes) { allowEar(yes, r => { if (coach !== "speak") return; if (r.ok) startEar(); else ear = {stage:"failed", error:r.error} }) }
    function startEar() {
        if (!onTask || !speaking) return;
        ear = {stage:"opening"}; earSeconds = 0;
        if (earProcess.running) return;  // the one he did not want is still closing; its end begins this one
        earProcess.ended = false; earProcess.stdinEnabled = true; earProcess.command = [dayer, "speak", onTask.id, speaking.key]; earProcess.running = true;
    }
    // Ends the recording; its engine then writes it down, or, if he does not want it, throws it away.
    function stopEar(keep) {
        if (!ear || !["opening", "recording"].includes(ear.stage)) return;
        ear = keep ? {stage:"hearing"} : null;
        if (keep) earProcess.write("yes");  // without it nothing is used
        earProcess.ended = true; earProcess.stdinEnabled = false;
    }
    Timer { interval: 1000; repeat: true; running: !!root.ear && root.ear.stage === "recording"; onTriggered: root.earSeconds++ }
    Process {
        id: earProcess
        stdout: SplitParser { onRead: data => {
            let r = null; try { r = JSON.parse(data) } catch (e) { return }
            if (earProcess.ended && root.ear && root.ear.stage === "opening") return;  // from the one before
            if (!root.ear || root.coach !== (root.ear.text ? "said" : "speak")) return;  // he has left it
            if (r.stage === "recording") root.ear = {stage:"recording"};
            else if (r.stage === "hearing") root.ear = {stage:"hearing"};  // also when the five minutes are over
            else if (r.ok === false) root.ear = {stage:"failed", error:r.error};
            else { root.ear = Object.assign({}, r, {stage:r.stage || "done"}); root.showCoach("said"); if (r.kept) root.refresh() }
        } }
        property bool ended: false    // the present one was told to end
        onExited: (code, status) => {
            if (ended && root.ear && root.ear.stage === "opening") { Qt.callLater(root.startEar); return }
            if (root.ear && !["done", "failed", "asking"].includes(root.ear.stage) && root.coach === "speak") root.ear = {stage:"failed", error:"The recording broke off."};
        }
    }
    function anotherQuestion() {
        if (!onTask || preparing !== "") return;
        let id = onTask.id;
        preparing = id; putAwayId = ""; coachNote = ""; showCoach("preparing");
        callDay(["prepare", id, "--another"].concat(onTask.prepare && onTask.prepare.allowed === true ? [] : ["--once"]), null, "Nothing came back this time.", r => {
            preparing = "";
            if (coach === "preparing" && onTask && onTask.id === id && !(r.ok && r.fits)) { coachNote = !r.ok ? r.error : r.late ? "Nothing new was prepared." : "Nothing to say aloud came back for this task."; showCoach("full") }
            refresh();  // the card shows it once home has read it
        });
    }
    // A reply is about the exercise it was sent for: another task may have been started meanwhile.
    function aboutSpeaking(verb, input, then) {
        if (!onTask || !speaking || speaking.id !== onTask.id) return;
        let id = onTask.id, key = speaking.key;
        callHome([verb, id, key], input, "", r => { if (onTask && onTask.id === id && speaking && speaking.key === key) then(r); refresh() });
    }
    function answered(missing) {
        aboutSpeaking("said", {missing:missing}, r => {
            coachTold = missing.trim() === "" ? "Done with this one." : r.ok ? "“" + missing.trim() + "” is saved for practice." : "Couldn't save the word.";
            speaking = null; showCoach("after");
        });
    }
    function putAway() {
        aboutSpeaking("put-away", null, r => {
            offerStop = r.ok && r.times > 1;
            if (r.ok) putAwayId = onTask.id;
            coachNote = !r.ok ? "That one was already gone." : offerStop ? "Put away " + (r.times === 2 ? "twice" : r.times + " times") + " in a row. Shall I stop preparing for " + onTask.prepare.language + "?" : "Put away. The task is yours as it was.";
            showCoach("full");
        });
    }
    function bringBack() { putAwayId = ""; coachNote = ""; offerStop = false; showCoach("full") }
    function stopPreparing() {
        let language = onTask.prepare.language;
        callHome(["allow", language, "no"], null, "Couldn't save that. Try again.", r => { toPrepare = []; putAwayId = ""; offerStop = false; coachNote = r.ok ? "Nothing will be prepared for " + language + ". You can change that on home." : r.error; showCoach("full"); refresh() });
    }
    // The step becomes the task's line: private, and the first thing to change when the user stops.
    function takeStep() {
        callHome(["line", onTask.id], {line:step}, "Couldn't save that. Try again.", r => {
            if (r.ok) showCoach("full"); else { step = ""; stepSay = r.error }
            refresh();
        });
    }
    Component.onCompleted: refresh()  // the small fire is back after a restart

    function readCaught() { caughtRoom.read() }
    // projects: the whole new list; null = this heading is not a goal.
    function linkGoal(name, projects) {
        if (linking) return;
        linking = true;
        callDay(projects ? ["link", "--", name].concat(projects) : ["link", "--not-a-goal", "--", name], null, "Couldn't save that. Try again.", r => {
            linking = false;
            if (r.ok) refresh(); else say(r.error);
        });
    }
    // Runs an engine, with `input` as JSON or, for a string, as it is. `done` gets its answer: {ok:true, …}, or {ok:false, error}
    // with what to tell the user; `fallback` is told when the engine said nothing.
    function call(command, input, fallback, done) {
        engineCall.createObject(root, {command:command, input:typeof input === "string" ? input : input ? JSON.stringify(input) : "",
            done:r => done(r && (r.ok || r.error) ? r : {ok:false, error:fallback}), running:true});
    }
    function callHome(args, input, fallback, done) { call([engine].concat(args), input, fallback, done) }
    function callDay(args, input, fallback, done) { call([dayer].concat(args), input, fallback, done) }
    Component {
        id: engineCall
        Process {
            id: callProcess
            property string input
            property var done
            property var result: null
            Component.onCompleted: root.working++
            Component.onDestruction: root.working--
            stdinEnabled: true
            stdout: SplitParser { onRead: data => { try { callProcess.result = JSON.parse(data) } catch (e) {} } }
            onStarted: { if (input !== "") write(input); stdinEnabled = false }
            onExited: (code, status) => { done(result); destroy() }
        }
    }
    // Listen (change 0015): plays only on a press. One clip at a time; a press on another key waits for the stop.
    function listen(moment) {
        if (!listenProcess.running) { startListening(moment); return }
        listenNext = listening === moment ? "" : moment;
        listening = ""; listenProcess.running = false;
    }
    function startListening(moment) {
        if (!shown || listenProcess.running) return;
        listening = moment;
        listenProcess.command = [listener, "play", moment, "--after", String(listenLast[moment] || 0)];
        listenProcess.running = true;
    }
    function stopListening() { listenNext = ""; listening = ""; listenProcess.running = false }
    IpcHandler {
        target: "perseverance"
        function toggle(): void { if (root.shown) root.hidePanel(); else root.showPanel() }
        // The launcher has already switched to `workspace`, which lives on `monitor`.
        function toggleOn(monitor: string, workspace: string): void { if (root.shown) root.hidePanel(); else root.showPanel(monitor, workspace) }
        function show(): void { root.showPanel() }
        // The morning reminder opens TASKS directly.
        function planOn(monitor: string, workspace: string): void { root.leftAt = 0; root.showPanel(monitor, workspace); tasksRoom.enter() }
        // Its own shortcut: stop the task that was started, else show home with the last place first.
        function resumeOn(monitor: string, workspace: string): void { root.leftAt = 0; root.showPanel(monitor, workspace); root.askOnRead = true }
        // The same shortcut from any workspace, while a task is started: its card, then where to stop. False: show home.
        function card(): bool { return root.cardKey() }
        // One line over whatever is there; with the panel open, its own line.
        function catchHere(): void { if (root.shown) caughtRoom.write(); else quickCatch.show() }
        function hide(): void { root.hidePanel() }
    }
    // For dev/panel-check.sh only (change 0025): whether anything is still under way, and where something is on the screen.
    IpcHandler {
        target: "perseverance-check"
        enabled: root.checked
        function idle(): bool {
            return !root.reading && !root.refreshPending && root.working === 0 && Object.keys(root.inflight).length === 0 && caughtRoom.idle && !momentsProcess.running && !(earProcess.running && root.ear && !["recording", "asking"].includes(root.ear.stage));
        }
        // The centre of the NTH (from 1) button with this label, else of the NTH text that starts with it; "" = not there.
        function find(label: string, nth: int): string {
            let keys = [], texts = [], screen = window.screen || quietWindow.screen || askingWindow.screen, full = [window, pauseView.window, quickCatch.window];
            for (let w of full.concat([quietWindow, askingWindow, lampWindow])) {
                if (!w.visible) continue;
                let left = full.includes(w) ? 0 : screen.width - w.margins.right - w.width, top = full.includes(w) ? 0 : screen.height - w.margins.bottom - w.height;
                let visit = item => {
                    if (!item.visible) return;
                    let list = item.label === label && item.pressed ? keys : typeof item.text === "string" && item.text !== "" && item.text.startsWith(label) ? texts : null;
                    if (list) { let p = item.mapToItem(null, item.width / 2, item.height / 2); list.push(Math.round(left + p.x) + " " + Math.round(top + p.y)) }
                    for (let child of item.children) visit(child);
                };
                visit(w.contentItem);
            }
            return (keys.length ? keys : texts)[nth - 1] || "";
        }
    }
    Connections { target: Theme; function onKeyPressed() { root.focusKeys() } }
    Connections {
        target: root.onHyprland ? Hyprland : null
        function onFocusedWorkspaceChanged() {
            let ws = Hyprland.focusedWorkspace;
            if (root.shown && root.homeWorkspace !== "" && ws && String(ws.id) !== root.homeWorkspace) root.hidePanel();
        }
    }
    Process {
        id: viewProcess
        property string line: ""
        stdout: SplitParser { onRead: data => { viewProcess.line += data } }
        onStarted: line = ""
        onExited: (code, status) => {
            root.reading = false;
            try {
                if (code !== 0 || status !== 0) throw new Error("engine failed");
                let v = JSON.parse(line);
                if (v.version !== 1 || !Array.isArray(v.now) || !Array.isArray(v.today) || !Array.isArray(v.small) || !Array.isArray(v.loose) || !Array.isArray(v.ahead) || !v.goals || !v.resume) throw new Error("invalid view");
                root.viewData = v; root.viewReadAt = Date.now(); root.crashed = false; phoneSoon.restart();
                if (root.askOnRead) { root.askOnRead = false; if (root.onTask) root.stopHere() }
            } catch (e) { root.crashed = true }
            if (root.refreshPending) { root.refreshPending = false; Qt.callLater(() => root.refresh()) }
        }
    }
    Process {
        id: momentsProcess
        property var found: []
        command: [root.listener, "moments"]
        stdout: SplitParser { onRead: data => { try { momentsProcess.found = JSON.parse(data) } catch (e) {} } }
        onStarted: found = []
        onExited: (code, status) => { root.moments = code === 0 && Array.isArray(found) ? found : [] }
    }
    Process {
        id: listenProcess
        stdout: SplitParser { onRead: data => {
            if (root.listening === "") return;
            try { root.listenLast = Object.assign({}, root.listenLast, {[root.listening]: JSON.parse(data).id}) } catch (e) {}
        } }
        onExited: (code, status) => {
            // "" = stopped on purpose.
            if (root.listening !== "" && (code !== 0 || status !== 0)) root.say("Couldn't play that clip.");
            let next = root.listenNext; root.listenNext = ""; root.listening = "";
            if (next !== "") Qt.callLater(() => root.startListening(next));
        }
    }
    Component {
        id: actionComponent
        Process {
            id: actionProcess
            property string verb
            property var row
            property string rowId
            property bool received: false
            stdout: SplitParser { onRead: data => {
                if (actionProcess.received) return;
                actionProcess.received = true;
                let result = null; try { result = JSON.parse(data) } catch (e) {}
                root.finishedAction(actionProcess, result);
            } }
            onExited: (code, status) => {
                if (!received) root.finishedAction(actionProcess, null);
                destroy();
            }
        }
    }
    Pause { id: pauseView; panel: root }
    QuickCatch { id: quickCatch; panel: root }
    // The phone gets the times of the plan as a file (ADR 0021): after every read here, and for what changed in Obsidian.
    // When it has too few things to say aloud, one more is prepared at a time (ADR 0027). After a failure not again for an hour.
    property bool phonePreparing: false
    property double phoneLater: 0
    function tellPhone() {
        callHome(["tell-phone"], null, "", r => {
            if (!r.ok || !r.prepare || phonePreparing || Date.now() < phoneLater) return;
            phonePreparing = true;
            callDay(["prepare-for-phone"], null, "", made => { phonePreparing = false; if (made.ok && made.made) tellPhone(); else phoneLater = Date.now() + 3600000 });
        });
    }
    Timer { id: phoneSoon; interval: 3000; onTriggered: root.tellPhone() }
    Timer { interval: 600000; repeat: true; running: true; onTriggered: root.tellPhone() }
    component CoachWindow: PanelWindow {
        screen: root.coachScreen
        anchors { right: true; bottom: true }
        margins { right: 18; bottom: 18 }
        color: "transparent"
        WlrLayershell.exclusionMode: ExclusionMode.Normal
    }
    // Two windows, because a window is given the keyboard when it appears: this one never is, so it cannot
    // interrupt what the user is typing elsewhere.
    CoachWindow {
        id: quietWindow
        visible: root.coachOn && !root.coachAsks
        implicitWidth: root.coach === "small" ? pill.implicitWidth : quietCard.implicitWidth; implicitHeight: root.coach === "small" ? pill.implicitHeight : quietCard.implicitHeight
        WlrLayershell.layer: root.coach === "small" ? WlrLayer.Top : WlrLayer.Overlay  // the small fire stays under a full-screen window
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
        Loader { id: quietCard; anchors.fill: parent; active: root.coachOn && !root.coachAsks && root.coach !== "small"; sourceComponent: Component { CoachCard { panel: root } } }
        Rectangle {
            id: pill
            visible: root.coach === "small"; implicitWidth: pillRow.implicitWidth + 21; implicitHeight: 34; radius: 3; color: Theme.p.bg; border.color: pillMouse.containsMouse ? Theme.p.hi : Theme.p.line
            Row {
                id: pillRow; x: 9; anchors.verticalCenter: parent.verticalCenter; spacing: 9
                Flame {}
                Glow { anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, 300); elide: Text.ElideRight; text: root.onTask ? root.onTask.title : ""; size: 18; color: Theme.p.hi }
            }
            MouseArea { id: pillMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.showCoach("full") }
        }
    }
    CoachWindow {
        id: askingWindow
        visible: root.coachOn && root.coachAsks
        implicitWidth: askingCard.implicitWidth; implicitHeight: askingCard.implicitHeight
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand
        Loader { id: askingCard; anchors.fill: parent; focus: true; active: root.coachOn && root.coachAsks; sourceComponent: Component { CoachCard { panel: root } } }
    }
    // The evening round, while he looks at one of its papers in Obsidian: above the card of a started task, on the screen he is on.
    PanelWindow {
        id: lampWindow
        readonly property var below: quietWindow.visible ? quietWindow : askingWindow.visible ? askingWindow : null
        visible: atticRoom.away && !root.shown
        screen: root.screenForFocus("") || root.screenTarget
        anchors { right: true; bottom: true }
        margins { right: 18; bottom: 18 + (below ? below.implicitHeight + 10 : 0) }
        implicitWidth: 470; implicitHeight: lampCard.implicitHeight
        color: "transparent"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.exclusionMode: ExclusionMode.Normal
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
        AtticCard { id: lampCard; width: parent.width; corner: true; attic: atticRoom; row: atticRoom.queue[atticRoom.step] || null; note: (atticRoom.step + 1) + " of " + atticRoom.queue.length }
    }
    PanelWindow {
        id: window
        visible: root.shown
        screen: root.screenTarget
        anchors { top: true; bottom: true; left: true; right: true }
        color: "transparent"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.exclusionMode: ExclusionMode.Normal // stay clear of the bar's reserved strip
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand
        Item {
            id: keys
            anchors.fill: parent; focus: true
            Keys.onPressed: event => {
                if (root.page.learns && root.learnKey(event)) { event.accepted = true; return }
                root.page.key(event);
                if (event.accepted) return;
                let arrow = root.arrows[event.key], digit = Number(event.text) - 1, next = null;
                if (arrow) { let d = root.beside.find(d => d.side.x === arrow[0] && d.side.y === arrow[1]); next = d ? d.room : null }
                else if (event.text !== "") next = root.doors[digit] || root.rooms.find(r => r.hotkey === event.text) || null;
                if (event.key === Qt.Key_Escape) { if (root.page === nowView) root.hidePanel(); else nowView.enter() }
                else if (event.text === "u" && root.takeBack) root.takeBack();
                else if (next) next.enter();
                else return;
                event.accepted = true;
            }
            MouseArea { anchors.fill: parent; onClicked: root.hidePanel() }
            Item {
                id: panel
                anchors.centerIn: parent
                width: Math.min(960, parent.width - 30)
                height: Math.min(Math.max(root.page.implicitHeight + chrome, 650), parent.height - 30)
                readonly property int chrome: 76 + (said.visible ? said.height + 6 : 0)  // the frame, and what was just said
                Rectangle {
                    id: frame; anchors.fill: parent; anchors.margins: 10; radius: 4; color: Theme.p.bg; border.color: Theme.p.line
                    Repeater { model: Math.max(0, Math.floor(frame.height / 3)); Rectangle { required property int index; x: 1; y: index * 3; width: frame.width - 2; height: 1; color: "#000000"; opacity: 0.16 } }
                }
                MouseArea { anchors.fill: parent; onClicked: root.focusKeys() }
                Flickable {
                    id: scroller
                    anchors { left: parent.left; right: parent.right; top: parent.top; bottom: parent.bottom; leftMargin: 44; rightMargin: 44; topMargin: 42; bottomMargin: panel.chrome - 42 }
                    transform: Translate { id: slide }
                    contentHeight: root.page.height; clip: true; boundsBehavior: Flickable.StopAtBounds
                    NowView { id: nowView; panel: root; onTest: labRoom.begin("week") }
                    TasksRoom { id: tasksRoom; panel: root }
                    CaughtRoom { id: caughtRoom; panel: root }
                    GoalsRoom { id: goalsRoom; onStep: id => tasksRoom.show(id); panel: root; conversation: talkView }
                    TalkView { id: talkView; panel: root }
                    AtticRoom { id: atticRoom; panel: root }
                    LettersRoom { id: lettersRoom; panel: root }
                    LabRoom { id: labRoom; panel: root }
                    PastView { id: pastView; panel: root; onTalk: talkView.open(""); onThought: id => atticRoom.show(id) }
                }
                RowLayout {
                    id: said
                    visible: root.toast !== ""; height: 26; anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: 44; rightMargin: 44; bottomMargin: 34 }
                    Glow { Layout.fillWidth: true; text: root.toast; elide: Text.ElideRight; size: 22; color: Theme.p.hi }
                    Key { visible: root.takeBack !== null; label: "UNDO"; letter: "u"; onPressed: root.takeBack() }
                }
                Repeater {
                    model: root.beside
                    Door {
                        required property var modelData
                        side: modelData.side; label: modelData.room.door; badge: modelData.room.badge; onPressed: modelData.room.enter()
                        x: side.x < 0 ? frame.x - width / 2 : side.x > 0 ? frame.x + frame.width - width / 2 : (panel.width - width) / 2
                        y: side.y < 0 ? frame.y - height / 2 : side.y > 0 ? frame.y + frame.height - height / 2 : (panel.height - height) / 2
                    }
                }
                Rectangle { x: 34; y: -5; width: heading.implicitWidth + 16; height: 30; color: Theme.p.bg; Glow { id: heading; anchors.centerIn: parent; text: "PERSEVERANCE"; size: 28; font.letterSpacing: 3; color: Theme.p.hi; glow: 0.7 } }
                Rectangle { anchors.right: parent.right; anchors.rightMargin: 34; y: 0; width: dateText.implicitWidth + 16; height: 20; color: Theme.p.bg; Small { id: dateText; anchors.centerIn: parent; text: root.viewData ? root.viewData.date + " · " + root.viewData.clock : "" } }
            }
        }
    }
}
