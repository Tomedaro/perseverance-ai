import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Hyprland
import QtQuick
import QtQuick.Layouts

ShellRoot {
    id: root
    readonly property string engine: Quickshell.env("PERSEVERANCE_HOME_CMD") || "perseverance-home"
    readonly property string planner: Quickshell.env("PERSEVERANCE_PLAN_CMD") || "perseverance-open"
    readonly property string listener: Quickshell.env("PERSEVERANCE_LISTEN_CMD") || ""
    readonly property string catcher: Quickshell.env("PERSEVERANCE_CATCH_CMD") || ""
    readonly property string dayer: Quickshell.env("PERSEVERANCE_DAY_CMD") || ""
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
    property var undoRow: null
    property int fit: 0
    property int selection: 0
    property bool choosePicked: false
    property var inflight: ({})
    property var screenTarget: null
    // The workspace the launcher opened the panel on; leaving it hides the panel ("" = none).
    property string homeWorkspace: ""
    property var moments: []
    property string listening: ""    // the moment being played
    property string listenNext: ""   // pressed while another clip was still stopping
    property var listenLast: ({})    // last clip ID per moment, for rotation
    property string showing: "home"   // or "plan", "evening"
    onShowingChanged: if (showing !== "home") { kept = ""; caughtSection.opened = ""; stopListening() }
    readonly property bool planning: showing === "plan"
    readonly property bool closing: showing === "evening"
    property string kept: ""          // after keeping: what happened, with UNDO
    property bool keptUndo: false
    property double viewReadAt: 0
    property bool keptNext: false     // offer to plan the next day
    property string keptLine: ""      // where the first task moved to tomorrow starts
    // Where the user left off (change 0023).
    property string asking: ""        // the card's field is open: "stop" or "line"
    property bool askOnRead: false    // opened with its own shortcut: ask as soon as home is read
    property string placeSay: ""
    property bool placeUndo: false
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
    property int coachTurn: 0         // an answer to an older question is ignored
    property string stuckSaid: ""
    property string step: ""          // the smaller step ChatGPT offered
    property string stepSay: ""       // why there is none
    property var steps: []            // offered since "I'm stuck" was pressed
    // Something to say, prepared in advance (change 0027). The engine keeps it; `speaking` is what the card shows of it.
    property var speaking: null       // {id, question, words, begin, example, shown, begun}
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
    readonly property bool isEvening: dayer !== "" && !!viewData && viewData.state !== "incomplete" && !viewData.closed && (homeNow >= hours.evening || homeNow < hours.night)
    readonly property var page: planning ? planView : closing ? eveningView : body
    // Answers come first; the loose ends give way so the panel stays short.
    readonly property int looseShown: catcher !== "" ? 3 : 1000
    readonly property bool resumable: !!viewData && viewData.state !== "incomplete" && !crashed && problems === null
    readonly property var onTask: resumable ? viewData.resume.on : null
    // After the day is closed nothing invites back to work; the place is there the next day.
    readonly property var placeTask: resumable && !viewData.closed ? viewData.resume.place : null
    // What is planned for now comes before a place, unless it is the same task.
    readonly property bool placeTop: onTask !== null || (placeTask !== null && (!["now", "choose"].includes(viewData.state) || (viewData.state === "now" && viewData.now[0].id === placeTask.id)))
    readonly property bool placeBelow: placeTask !== null && !placeTop
    readonly property bool nowHidden: placeTop && (onTask !== null || viewData.state === "empty" || viewData.now.some(r => r.id === placeTask.id))
    readonly property bool cardFirst: placeTop && !choosePicked
    readonly property bool onHyprland: !!Quickshell.env("HYPRLAND_INSTANCE_SIGNATURE")
    Timer { id: toastTimer; interval: 6000; onTriggered: { root.toast = ""; root.undoRow = null } }
    function say(s, row) { toast = s; undoRow = row || null; toastTimer.restart() }
    function screenForFocus(name) {
        let monitor = name || (onHyprland && Hyprland.focusedMonitor ? Hyprland.focusedMonitor.name : "");
        let screens = Quickshell.screens;
        if (monitor) for (let i = 0; i < screens.length; ++i) if (screens[i].name === monitor) return screens[i];
        return screens.length ? screens[0] : null;
    }
    function showPanel(monitor, workspace) {
        screenTarget = screenForFocus(monitor); homeWorkspace = workspace || ""; shown = true; selection = 0; choosePicked = false; problems = null;
        showing = "home"; kept = ""; keptLine = ""; placeSay = ""; prepareSay = ""; asking = ""; askOnRead = false; time = Date.now();
        if (coach !== "learn") learning = null;
        showCoach(onTask ? "small" : "");
        if (listener !== "" && !momentsProcess.running) momentsProcess.running = true;
        caughtSection.reset(); goalsSection.opened = ""; readCaught();
        refresh(); Qt.callLater(() => root.focusKeys());
    }
    function hidePanel() {
        if (shown) learning = null;
        shown = false; asking = ""; problems = null; stopListening();
    }
    // Scrolls a selected row into view, once the rows have their places.
    function reveal(row) {
        Qt.callLater(() => {
            if (!row || !row.visible) return;
            let y = row.mapToItem(scroller.contentItem, 0, 0).y, end = y + row.height, room = Math.max(0, scroller.contentHeight - scroller.height);
            if (y < scroller.contentY) scroller.contentY = Math.max(0, y - 8);
            else if (end > scroller.contentY + scroller.height) scroller.contentY = Math.min(room, end - scroller.height + 8);
        });
    }
    onPageChanged: scroller.contentY = 0
    function focusKeys() { keys.forceActiveFocus() }
    function refresh() {
        if (reading) { refreshPending = true; return; }
        reading = true; crashed = false;
        viewProcess.command = [engine, "view"]; viewProcess.running = true;
    }
    function entries() {
        if (!viewData) return [];
        let a = [];
        if (!nowHidden) for (let r of viewData.now) a.push({kind:"now", row:r});
        for (let r of viewData.today.rows) if (r.status !== "done") a.push({kind:"today", row:r});
        if (catcher !== "") for (let r of caughtSection.rows) a.push({kind:"caught", row:r});
        for (let r of viewData.loose.rows.slice(0, looseShown)) a.push({kind:"loose", row:r});
        return a;
    }
    // Nothing in the lists is selected while the card of the task the user was on comes first.
    function selected() { let a = entries(); return !cardFirst && selection >= 0 && selection < a.length ? a[selection] : null }
    function select(kind, index) {
        let a = entries(), count = 0;
        for (let i = 0; i < a.length; i++) if (a[i].kind === kind) { if (count++ === index) { selection = i; choosePicked = true; return } }
    }
    function selectToday(index) { select("today", viewData.today.rows.slice(0, index).filter(r => r.status !== "done").length) }
    function isSelected(kind, id) { let s = selected(); return s && s.kind === kind && s.row.id === id }
    function activate(openOnly) {
        if (cardFirst) { if (openOnly) action("open", onTask || placeTask); else carryOn(); return }
        let s = selected(); if (!s) return;
        if (s.kind === "caught") { caughtSection.toggle(s.row); return }
        if (!openOnly && viewData.state === "choose" && s.kind === "now" && !choosePicked) return;
        action(!openOnly && s.row.action === "start" ? "start" : "open", s.row);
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
            if ((result.failed && result.failed.length) || result.workspace_failed) { problems = result; problemId = proc.rowId }
            else hidePanel();
            refresh();
        } else if (proc.verb === "let-go") { say("Let go: " + proc.row.title + ". It stays in your vault.", proc.row); refresh() }
        else if (proc.verb === "undo-let-go") { say("Undone"); refresh() }
        else hidePanel();
    }
    function askPlanner() { Quickshell.execDetached([planner]); hidePanel() }
    function lateNow() { return (viewData ? homeNow : new Date().getHours() * 60) >= hours.late }
    function plan() { if (dayer === "") askPlanner(); else planView.open(lateNow()) }  // late in the evening, tomorrow
    // Resume (change 0023): the engine owns the places; the panel shows them and passes on what was pressed.
    function lineUnder(row) { return (onTask && onTask.id === row.id) || (placeTask && placeTask.id === row.id) ? "" : row.line }
    function carryOn() { if (onTask && onTask.back) action("back", null); else action("start", onTask || placeTask) }
    function stopHere() { if (onTask) { placeSay = ""; asking = "stop" } }
    function setPlace(args, input, told, canUndo) {
        if (placeBusy) return;
        placeBusy = true;
        let task = onTask;
        callHome(args, input, "Couldn't save that. Try again.", r => {
            placeBusy = false; asking = "";
            placeSay = r.ok ? told : r.error; placeUndo = r.ok && canUndo;
            learning = r.ok && task && r.apps && r.apps.length ? learnFrom(task, r.apps) : null; learnSay = "";
            // In the card a line that wasn't saved stays in its field.
            if (!shown && (r.ok || coach !== "stop")) showCoach(learning ? "learn" : "done");
            focusKeys(); refresh();
        });
    }
    // The open applications are looked at only here, and only while nothing is remembered for this task.
    function lookToo(args) { return onTask.kit ? args : args.concat(["--look"]) }
    function stopTask(text) { if (onTask) setPlace(lookToo(["stop"]), {line:text}, text.trim() ? "Your place is saved." : "Saved without a line.", true) }
    function saveLine(text) {
        if (asking === "stop") stopTask(text);
        else if (placeTask) setPlace(["line", placeTask.id], {line:text}, "Your line is changed.", true);
    }
    function finishTask() { if (onTask) setPlace(lookToo(["finish"]), null, onTask.repeats ? "Good. It repeats, so tick it in TaskNotes too." : "Good. The evening close will have it marked as done.", true) }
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
            learning = null; placeUndo = false;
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
            state = "speak";
            if (!speaking || speaking.id !== onTask.id || speaking.question !== onTask.prepare.set.question)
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
        if (shown) { showing = "home"; stopHere(); return true }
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
    Timer { interval: 6000; running: root.coachOn && root.coach === "done" && !root.coachHovered; onTriggered: root.showCoach(root.onTask ? "small" : "") }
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
    // The first task on home for which nothing was answered yet; while a task runs nothing is asked.
    readonly property var askRow: {
        if (!resumable || onTask || dayer === "") return null;
        let rows = (placeTask ? [placeTask] : []).concat(viewData.now, viewData.today.rows.filter(r => r.status !== "done"), viewData.loose.rows.slice(0, looseShown));
        return rows.find(r => r.prepare && r.prepare.allowed === null) || null;
    }
    function readyMark(row) { return !row.prepare ? "" : row.prepare.ready ? "◆ ready" : preparing === row.id ? "◇ preparing…" : "" }
    function readyLine(row) { return !row.prepare || row.finished ? "" : row.prepare.ready ? "◆ READY  a question, a few words and a way to begin" : preparing === row.id ? "◇ preparing something to say…" : "" }
    function prepareRows(ids) { toPrepare = toPrepare.concat(ids.filter(id => !toPrepare.includes(id) && id !== preparing)); prepareNext() }
    // One at a time, in the background. The first failure ends the queue: the next would fail the same way.
    function prepareNext() {
        if (preparing !== "" || !toPrepare.length) return;
        preparing = toPrepare[0]; toPrepare = toPrepare.slice(1);
        callDay(["prepare", preparing], null, "Nothing could be prepared. START works as always.", r => {
            preparing = "";
            if (!r.ok) { toPrepare = []; prepareSay = r.error }
            else if (!toPrepare.length) prepareSay = "";
            refresh(); prepareNext();
        });
    }
    function allowPreparing(language, yes, id) {
        callHome(["allow", language, yes ? "yes" : "no"], null, "Couldn't save that. Try again.", r => {
            if (!r.ok) { prepareSay = r.error; return }
            if (learning && learning.prepare) patchLearning({prepare:Object.assign({}, learning.prepare, {allowed:yes})});
            prepareSay = yes ? "Yes. The first one takes a few seconds." : "Nothing will be prepared for " + language + ".";
            if (yes && id !== "") prepareRows([id]);
            refresh();
        });
    }
    function showOne(row) {
        if (preparing !== "") return;
        preparing = row.id; prepareSay = "Preparing one. It starts by itself in a few seconds.";
        callDay(["prepare", row.id, "--once"], null, "Nothing came back this time.", r => {
            preparing = ""; prepareSay = !r.ok ? r.error : r.fits ? "" : "“" + row.title + "” is not something to say aloud, so nothing was prepared.";
            if (r.ok && r.fits && shown) action("start", row);
        });
    }
    function toggleWord(index) { speaking = Object.assign({}, speaking, {shown:speaking.shown.includes(index) ? speaking.shown.filter(i => i !== index) : speaking.shown.concat([index])}) }
    function showBeginning() { speaking = Object.assign({}, speaking, {begun:true}) }
    function anotherQuestion() {
        if (!onTask || preparing !== "") return;
        preparing = onTask.id; putAwayId = ""; coachNote = ""; showCoach("preparing");
        callDay(["prepare", onTask.id, "--another"].concat(onTask.prepare && onTask.prepare.allowed === true ? [] : ["--once"]), null, "Nothing came back this time.", r => {
            preparing = "";
            if (!r.ok && coach === "preparing") { coachNote = r.error; showCoach("full") }
            refresh();  // the card shows it once home has read it
        });
    }
    function answered(missing) {
        if (!onTask) return;
        callHome(["said", onTask.id], {missing:missing}, "", r => {
            coachTold = missing.trim() === "" ? "Good. That was one real answer." : r.ok ? "The next one will bring back “" + missing.trim() + "”." : "Good. The word couldn't be saved.";
            speaking = null; showCoach("after"); refresh();
        });
    }
    function putAway() {
        callHome(["put-away", onTask.id], null, "", r => {
            putAwayId = onTask ? onTask.id : ""; offerStop = r.ok && r.times > 1;
            coachNote = offerStop ? "Put away " + (r.times === 2 ? "twice" : r.times + " times") + " in a row. Shall I stop preparing for " + onTask.prepare.language + "?" : "Put away. The task is yours as it was.";
            showCoach("full");
        });
    }
    function bringBack() { putAwayId = ""; coachNote = ""; offerStop = false; showCoach("full") }
    function stopPreparing() {
        let language = onTask.prepare.language;
        callHome(["allow", language, "no"], null, "Couldn't save that. Try again.", r => { putAwayId = ""; offerStop = false; coachNote = r.ok ? "Nothing will be prepared for " + language + ". You can change that on home." : r.error; showCoach("full"); refresh() });
    }
    // The step becomes the task's line: private, and the first thing to change when the user stops.
    function takeStep() {
        callHome(["line", onTask.id], {line:step}, "Couldn't save that. Try again.", r => {
            if (r.ok) showCoach("full"); else { step = ""; stepSay = r.error }
            refresh();
        });
    }
    Component.onCompleted: refresh()  // the small fire is back after a restart

    function undoDay() {
        keptUndo = false; keptNext = false; keptLine = "";
        callDay(["undo"], null, "Couldn't undo that.", r => { kept = r.ok ? ["Everything is back as it was."].concat(r.failed).join(" ") : r.error; dropDraft(); refresh(); readCaught() });
    }
    function readCaught() { caughtSection.read() }
    function dropDraft() { planView.day = null }
    function planNext() { planView.open(eveningView.day.next !== Days.iso(Days.dayAt(0))) }
    // projects: the whole new list; null = this heading is not a goal.
    function linkGoal(name, projects) {
        if (linking) return;
        linking = true;
        callDay(projects ? ["link", "--", name].concat(projects) : ["link", "--not-a-goal", "--", name], null, "Couldn't save that. Try again.", r => {
            linking = false;
            if (r.ok) { planView.goalLinked(name, projects); refresh() }
            else if (planning) planView.say = r.error;
            else say(r.error);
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
        // The reminders open the Plan view and the closing view directly.
        function planOn(monitor: string, workspace: string): void { root.showPanel(monitor, workspace); root.plan() }
        function closeOn(monitor: string, workspace: string): void { root.showPanel(monitor, workspace); eveningView.open() }
        // Its own shortcut: stop the task that was started, else show home with the last place first.
        function resumeOn(monitor: string, workspace: string): void { root.showPanel(monitor, workspace); root.askOnRead = true }
        // The same shortcut from any workspace, while a task is started: its card, then where to stop. False: show home.
        function card(): bool { return root.cardKey() }
        function hide(): void { root.hidePanel() }
    }
    // For dev/panel-check.sh only (change 0025): whether anything is still under way, and where something is on the screen.
    IpcHandler {
        target: "perseverance-check"
        enabled: Quickshell.env("PERSEVERANCE_CHECK") === "1"
        function idle(): bool {
            return !root.reading && !root.refreshPending && root.working === 0 && Object.keys(root.inflight).length === 0 && caughtSection.idle && !momentsProcess.running;
        }
        // The centre of the NTH (from 1) button with this label, else of the NTH text that starts with it; "" = not there.
        function find(label: string, nth: int): string {
            let keys = [], texts = [], screen = window.screen || quietWindow.screen || askingWindow.screen;
            for (let w of [window, quietWindow, askingWindow]) {
                if (!w.visible) continue;
                let left = w === window ? 0 : screen.width - w.margins.right - w.width, top = w === window ? 0 : screen.height - w.margins.bottom - w.height;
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
                if (v.version !== 1 || !Array.isArray(v.now) || !v.today || !v.loose || !v.goals || !v.resume) throw new Error("invalid view");
                root.viewData = v; root.viewReadAt = Date.now(); root.crashed = false;
                root.selection = Math.min(root.selection, Math.max(0, root.entries().length - 1));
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
                Glow { anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, 300); elide: Text.ElideRight; text: root.onTask ? root.onTask.title : ""; font.family: Theme.face(text); font.pixelSize: Theme.px(text, 18); color: Theme.p.hi }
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
                if (root.planning) { planView.key(event); return }
                if (root.closing) { eveningView.key(event); return }
                if (caughtSection.key(event)) { event.accepted = true; return }
                if (root.learnKey(event)) { event.accepted = true; return }
                if (event.key === Qt.Key_Escape) root.hidePanel();
                else if (event.key === Qt.Key_Down || event.key === Qt.Key_Up) {
                    // The first press leaves the card of the task the user was on.
                    let n = root.entries().length;
                    if (n) { root.selection = root.cardFirst ? 0 : Math.max(0, Math.min(n - 1, root.selection + (event.key === Qt.Key_Down ? 1 : -1))); root.choosePicked = true }
                }
                else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) root.activate(false);
                else if (event.text === "o") root.activate(true);
                else if (event.text === "s" && root.onTask) root.stopHere();
                else if (event.text === "n" && (root.onTask || root.placeTask)) root.carryOn();
                else if (event.text === "l") { let s = root.selected(); if (s && s.kind === "loose") root.action("let-go", s.row) }
                else if (event.text === "u") { if (root.undoRow) root.action("undo-let-go", root.undoRow) }
                else if (event.text === "p") root.plan();
                else if (event.text === "e" && root.dayer !== "") eveningView.open();
                else if (event.text === "g") root.action("open-goals", null);
                else if (event.text === "c" && root.catcher !== "") caughtSection.write();
                else if ("1230".includes(event.text) && event.text !== "") root.fit = ({"1":5,"2":15,"3":45,"0":0})[event.text];
                else return;
                event.accepted = true;
            }
            MouseArea { anchors.fill: parent; onClicked: root.hidePanel() }
            Item {
                id: panel
                anchors.centerIn: parent
                width: Math.min(960, parent.width - 30)
                height: Math.min(root.page.implicitHeight + 76, parent.height - 30)
                Rectangle {
                    id: frame; anchors.fill: parent; anchors.margins: 10; radius: 4; color: Theme.p.bg; border.color: Theme.p.line
                    Repeater { model: Math.max(0, Math.floor(frame.height / 3)); Rectangle { required property int index; x: 1; y: index * 3; width: frame.width - 2; height: 1; color: "#000000"; opacity: 0.16 } }
                }
                MouseArea { anchors.fill: parent; onClicked: root.focusKeys() }
                Flickable {
                    id: scroller
                    anchors { left: parent.left; right: parent.right; top: parent.top; bottom: parent.bottom; leftMargin: 44; rightMargin: 44; topMargin: 42; bottomMargin: 34 }
                    contentHeight: root.page.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
                    PlanView { id: planView; panel: root; visible: root.planning; width: parent.width }
                    EveningView { id: eveningView; panel: root; visible: root.closing; width: parent.width }
                    ColumnLayout {
                        id: body; visible: !root.planning && !root.closing; width: parent.width; spacing: 15
                        Kicker {
                            readonly property int ahead: root.viewData ? root.viewData.today.rows.reduce((n, r) => n + (r.status !== "done" && (r.time === "—" || Days.minutesOf(r.time) + (r.estimate || 0) > root.homeNow) ? r.estimate || 0 : 0), 0) : 0
                            label: root.reading ? "READING…" : "TODAY"
                            side: root.viewData && root.viewData.state === "incomplete" ? "MAY BE INCOMPLETE" : ahead ? Days.lengthOf(ahead) + " still planned" : ""
                        }
                        Landscape {
                            hours: root.hours
                            Layout.fillWidth: true; Layout.topMargin: -6; Layout.bottomMargin: -8; rows: 46; now: root.homeNow
                            fire: !root.placeTask ? -1 : root.placeTask.at ? Days.minutesOf(root.placeTask.at) : root.homeNow - 20
                            flags: !root.viewData ? [] : root.viewData.today.rows.map((r, k) => ({at:Days.minutesOf(r.time === "—" ? "" : r.time), dur:r.estimate, n:k + 1, mine:true, picked:false, past:r.status === "done" || Days.minutesOf(r.time) + (r.estimate || 15) < root.homeNow})).filter(f => f.at >= 0)
                        }
                        Loader { active: root.placeTop; visible: active; Layout.fillWidth: true; sourceComponent: Component { PlaceCard { panel: root } } }
                        Small { visible: !!root.viewData && root.viewData.odd !== "" && !root.crashed; Layout.fillWidth: true; wrapMode: Text.Wrap; text: root.viewData ? root.viewData.odd : "" }
                        Rectangle {
                            visible: !root.nowHidden
                            Layout.fillWidth: true; implicitHeight: nowContents.implicitHeight + 28; color: Theme.p.selected; border.color: Theme.p.line; radius: 2
                            Rectangle { width: 3; height: parent.height; color: Theme.p.hi }
                            ColumnLayout {
                                id: nowContents; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14; leftMargin: 23 } spacing: 8
                                RowLayout {
                                    visible: root.crashed || (root.viewData && root.viewData.state === "incomplete")
                                    Layout.fillWidth: true
                                    Glow { Layout.fillWidth: true; text: root.crashed ? "Perseverance couldn't start its engine." : (root.viewData && root.viewData.message ? root.viewData.message : ""); font.family: Theme.face(text); font.pixelSize: Theme.px(text, 28); color: Theme.p.hi; wrapMode: Text.Wrap }
                                    Key { label: "RETRY"; onPressed: root.refresh() }
                                }
                                ColumnLayout {
                                    visible: root.problems !== null; Layout.fillWidth: true
                                    Glow { text: "STARTED, WITH PROBLEMS"; font.family: Theme.face(text); font.pixelSize: Theme.px(text, 28); color: Theme.p.hi }
                                    Repeater { model: root.problems ? root.problems.failed : []; Small { required property var modelData; text: "Couldn't open " + modelData.label } }
                                    Small { visible: root.problems && root.problems.workspace_failed; text: "Couldn't switch the workspace; opened here instead." }
                                    RowLayout { Key { visible: root.problems && root.problems.failed.length > 0; label: "RETRY"; onPressed: root.action("retry", {id:root.problemId}, root.problems.failed.map(x => x.index)) } Key { label: "CLOSE"; onPressed: root.hidePanel() } }
                                }
                                Glow { visible: !root.crashed && !root.problems && root.viewData && root.viewData.state === "choose"; text: "Two things are scheduled now"; font.family: Theme.face(text); font.pixelSize: Theme.px(text, 25); color: Theme.p.hi }
                                Repeater {
                                    model: !root.crashed && !root.problems && root.viewData ? root.viewData.now : []
                                    RowLayout {
                                        id: nowRow; required property var modelData; required property int index; Layout.fillWidth: true; opacity: root.reading ? 0.5 : 1
                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            Glow { Layout.fillWidth: true; text: nowRow.modelData.title; elide: Text.ElideRight; font.family: Theme.face(text); font.pixelSize: Theme.px(text, 34); color: Theme.p.hi }
                                            Small { text: [nowRow.modelData.when, nowRow.modelData.project, nowRow.modelData.estimate !== null ? nowRow.modelData.estimate + " MIN" : null, nowRow.modelData.finished ? "FINISHED" : null].filter(x => x).join(" · ") }
                                            Small { visible: text !== ""; color: Theme.p.hi; text: root.readyLine(nowRow.modelData) }
                                            OpensLine { panel: root; Layout.fillWidth: true; visible: nowRow.modelData.action === "start" && !nowRow.modelData.finished; row: nowRow.modelData }
                                        }
                                        Key { visible: !nowRow.modelData.finished; big: true; filled: root.isSelected("now", nowRow.modelData.id) && (root.viewData.state !== "choose" || root.choosePicked); label: nowRow.modelData.action === "start" ? "▶ START" : "OPEN"; onPressed: { root.select("now", nowRow.index); root.activate(false) } }
                                        Key { visible: nowRow.modelData.action === "start"; label: "NOTE"; onPressed: { root.select("now", nowRow.index); root.activate(true) } }
                                        Key { visible: nowRow.index === 0 && root.dayer !== ""; label: "CHANGE THE DAY"; onPressed: root.plan() }
                                    }
                                }
                                RowLayout {
                                    readonly property bool closed: !!root.viewData && root.viewData.closed === true
                                    visible: !root.crashed && !root.problems && root.viewData && root.viewData.state === "empty"
                                    Glow { Layout.fillWidth: true; text: parent.closed ? "That's it for today" : "Nothing scheduled today"; font.family: Theme.face(text); font.pixelSize: Theme.px(text, 30); color: Theme.p.hi }
                                    Key { visible: !parent.closed && !!root.viewData && root.viewData.loose.rows.some(r => root.fit === 0 || (r.estimate !== null && r.estimate <= root.fit)); label: "START A LOOSE END"; onPressed: { let row = root.viewData.loose.rows.find(r => root.fit === 0 || (r.estimate !== null && r.estimate <= root.fit)); root.action("start", row) } }
                                    Key { visible: !parent.closed; label: "PLAN"; onPressed: root.plan() }
                                }
                            }
                        }
                        Loader { active: root.placeBelow; visible: active; Layout.fillWidth: true; sourceComponent: Component { PlaceCard { panel: root; quiet: true } } }
                        RowLayout {
                            visible: root.placeSay !== ""; Layout.fillWidth: true
                            Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: root.placeSay; font.family: Theme.face(text); font.pixelSize: Theme.px(text, 22); color: Theme.p.hi }
                            Key { visible: root.placeUndo; label: "UNDO"; onPressed: root.setPlace(["undo-place"], null, "Undone.", false) }
                        }
                        Loader { active: root.askRow !== null && root.preparing === "" && root.kept === "" && root.learning === null; visible: active; Layout.fillWidth: true; sourceComponent: Component { PrepareAsk { panel: root; row: root.askRow } } }
                        Told { visible: root.prepareSay !== ""; text: root.prepareSay }
                        // What START should open: asked once after a stop, or changed by hand (change 0024).
                        Loader {
                            id: choiceBox
                            active: root.shown && root.learning !== null; visible: active; Layout.fillWidth: true
                            onLoaded: root.reveal(choiceBox)  // it may have been asked for from a row further down
                            sourceComponent: Component {
                                Rectangle {
                                    implicitHeight: asked.implicitHeight + 28; radius: 2; color: "transparent"; border.color: Theme.p.line
                                    ColumnLayout {
                                        id: asked; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14; leftMargin: 23 } spacing: 9
                                        Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: root.learnTitle; font.family: Theme.face(text); font.pixelSize: Theme.px(text, 26); color: Theme.p.hi }
                                        Opens { panel: root; Layout.fillWidth: true; onLeave: root.focusKeys() }
                                    }
                                }
                            }
                        }
                        RowLayout {
                            visible: root.kept !== ""; Layout.fillWidth: true
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 4
                                Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: root.kept; font.family: Theme.face(text); font.pixelSize: Theme.px(text, 22); color: Theme.p.hi }
                                Line { visible: root.keptLine !== ""; text: root.keptLine }
                            }
                            Key { visible: root.keptNext; label: eveningView.day && eveningView.day.after_midnight ? "PLAN " + Days.dayName(eveningView.day.next).toUpperCase() : "PLAN TOMORROW"; onPressed: root.planNext() }
                            Key { visible: root.keptUndo; label: "UNDO"; onPressed: root.undoDay() }
                        }
                        RowLayout {
                            visible: root.isEvening && root.kept === ""; Layout.fillWidth: true
                            Glow { Layout.fillWidth: true; text: "How did the day go?"; font.family: Theme.face(text); font.pixelSize: Theme.px(text, 22) }
                            Key { label: "CLOSE THE DAY"; onPressed: eveningView.open() }
                        }
                        ColumnLayout {
                            visible: !!root.viewData && root.viewData.today.rows.length > 0
                            Layout.fillWidth: true; spacing: 0; opacity: root.reading || (root.viewData && root.viewData.state === "incomplete") ? 0.5 : 1
                            Repeater {
                                model: root.viewData ? root.viewData.today.rows : []
                                Rectangle {
                                    id: todayRow; required property var modelData; required property int index; Layout.fillWidth: true; implicitHeight: line !== "" ? 50 : 32
                                    readonly property string line: root.lineUnder(modelData)
                                    readonly property bool over: modelData.status === "done" || modelData.finished
                                    readonly property bool picked: !!root.isSelected("today", modelData.id)
                                    onPickedChanged: if (picked) root.reveal(todayRow)
                                    color: root.isSelected("today", modelData.id) || todayHover.hovered ? Theme.p.selected : "transparent"
                                    HoverHandler { id: todayHover; enabled: todayRow.modelData.status !== "done" }
                                    MouseArea { anchors.fill: parent; enabled: todayRow.modelData.status !== "done"; onClicked: { root.selectToday(todayRow.index); root.activate(false) } }
                                    RowLayout { x: 10; width: parent.width - 20; height: 32; spacing: 10
                                        Small { Layout.preferredWidth: 46; text: todayRow.modelData.time; font.pixelSize: 13; color: todayRow.over ? Theme.p.muted : Theme.p.read }
                                        Flag { n: todayRow.index + 1; mine: true; opacity: todayRow.over ? 0.4 : 1 }
                                        Glow { Layout.fillWidth: true; text: todayRow.modelData.title; elide: Text.ElideRight; font.family: Theme.face(text); font.pixelSize: Theme.px(text, 23); font.strikeout: todayRow.modelData.status === "done"; color: todayRow.over ? Theme.p.faint : todayRow.modelData.status === "current" ? Theme.p.hi : Theme.p.text; glowing: !todayRow.over }
                                        Key { visible: todayHover.hovered && todayRow.modelData.action === "start"; label: "NOTE"; onPressed: { root.selectToday(todayRow.index); root.activate(true) } }
                                        Key { visible: todayHover.hovered && todayRow.modelData.action === "start"; label: "OPENS…"; onPressed: root.editOpens(todayRow.modelData) }
                                        Small { visible: text !== "" && todayRow.modelData.status !== "done"; color: Theme.p.hi; text: root.readyMark(todayRow.modelData) }
                                        Small { text: todayRow.modelData.status === "done" ? "done" : todayRow.modelData.finished ? "finished" : todayRow.modelData.estimate ? Days.lengthOf(todayRow.modelData.estimate) : "" }
                                    }
                                    Small { visible: todayRow.line !== ""; x: 96; y: 29; width: parent.width - 106; elide: Text.ElideRight; text: "↳ " + todayRow.line; color: Theme.p.read }
                                }
                            }
                            Small { visible: root.viewData && root.viewData.today.more > 0; Layout.leftMargin: 10; text: root.viewData ? root.viewData.today.more + " more in TaskNotes" : "" }
                        }
                        CaughtSection { id: caughtSection; panel: root; visible: root.catcher !== ""; Layout.fillWidth: true }
                        RowLayout {
                            visible: root.moments.length > 0; Layout.fillWidth: true; spacing: 8
                            Small { text: "LISTEN" }
                            Repeater { model: root.moments; Key { required property var modelData; label: modelData.label; filled: root.listening === modelData.id; onPressed: root.listen(modelData.id) } }
                        }
                        RowLayout { visible: root.toast !== ""; Layout.fillWidth: true; Glow { Layout.fillWidth: true; text: root.toast; font.family: Theme.face(text); font.pixelSize: Theme.px(text, 22); color: Theme.p.hi } Key { visible: root.undoRow !== null; label: "UNDO"; onPressed: root.action("undo-let-go", root.undoRow) } }
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 6; opacity: root.reading || (root.viewData && root.viewData.state === "incomplete") ? 0.5 : 1
                            RowLayout { Layout.fillWidth: true; Glow { text: "LOOSE ENDS"; font.family: Theme.face(text); font.pixelSize: Theme.px(text, 22); font.letterSpacing: 2; color: Theme.p.hi } Item { Layout.fillWidth: true } Repeater { model: [5,15,45,0]; Key { required property int modelData; label: modelData ? modelData + "m" : "ANY"; filled: root.fit === modelData; onPressed: root.fit = modelData } } }
                            Small { text: "Unfinished and unscheduled. Say how much time you have." }
                            Repeater {
                                model: root.viewData ? root.viewData.loose.rows.slice(0, root.looseShown) : []
                                Item {
                                    id: loose; required property var modelData; required property int index; Layout.fillWidth: true; implicitHeight: line !== "" ? 54 : 38
                                    readonly property string line: root.lineUnder(modelData)
                                    readonly property bool picked: !!root.isSelected("loose", modelData.id)
                                    onPickedChanged: if (picked) root.reveal(loose)
                                    readonly property bool fits: root.fit === 0 || (modelData.estimate !== null && modelData.estimate <= root.fit)
                                    opacity: fits ? 1 : 0.3
                                    Rectangle { anchors.fill: parent; color: hover.hovered || root.isSelected("loose", loose.modelData.id) ? Theme.p.selected : "transparent" }
                                    HoverHandler { id: hover }
                                    MouseArea { anchors.fill: parent; onClicked: { root.select("loose", loose.index); root.activate(false) } }
                                    Rectangle { id: chip; x: 4; anchors.verticalCenter: parent.verticalCenter; width: 40; height: 20; color: "transparent"; border.color: Theme.p.control; Small { anchors.centerIn: parent; text: loose.modelData.estimate === null ? "?" : loose.modelData.estimate + "m" } }
                                    Column { anchors.left: chip.right; anchors.leftMargin: 10; anchors.right: looseActions.left; anchors.verticalCenter: parent.verticalCenter
                                        Glow { width: parent.width; text: loose.modelData.title; elide: Text.ElideRight; font.family: Theme.face(text); font.pixelSize: Theme.px(text, 22) }
                                        Small { text: [loose.modelData.project, loose.modelData.carried_from ? "from " + loose.modelData.carried_from : null, root.readyMark(loose.modelData)].filter(x => x).join(" · "); visible: text !== ""; color: Theme.p.muted }
                                        Small { visible: loose.line !== ""; width: parent.width; elide: Text.ElideRight; text: "↳ " + loose.line; color: Theme.p.read }
                                    }
                                    Row { id: looseActions; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 5; visible: hover.hovered || root.isSelected("loose", loose.modelData.id)
                                        Key { label: "START"; onPressed: { root.select("loose", loose.index); root.activate(false) } }
                                        Key { label: "NOTE"; onPressed: { root.select("loose", loose.index); root.activate(true) } }
                                        Key { label: "OPENS…"; onPressed: root.editOpens(loose.modelData) }
                                        Key { label: "LET GO"; onPressed: { root.select("loose", loose.index); root.action("let-go", loose.modelData) } }
                                    }
                                }
                            }
                            Small {
                                readonly property int more: root.viewData ? root.viewData.loose.more + Math.max(0, root.viewData.loose.rows.length - root.looseShown) : 0
                                visible: more > 0; text: more + " more"
                            }
                        }
                        GoalsSection { id: goalsSection; panel: root; Layout.fillWidth: true }
                    }
                }
                Rectangle { x: 34; y: -5; width: heading.implicitWidth + 16; height: 30; color: Theme.p.bg; Glow { id: heading; anchors.centerIn: parent; text: "PERSEVERANCE"; font.family: Theme.face(text); font.pixelSize: Theme.px(text, 28); font.letterSpacing: 3; color: Theme.p.hi; glow: 0.7 } }
                Rectangle { anchors.right: parent.right; anchors.rightMargin: 34; y: 0; width: dateText.implicitWidth + 16; height: 20; color: Theme.p.bg; Small { id: dateText; anchors.centerIn: parent; text: root.viewData ? root.viewData.date + " · " + root.viewData.clock : "" } }
                Rectangle { x: 34; y: parent.height - 20; width: hints.implicitWidth + 16; height: 20; color: Theme.p.bg; Small { id: hints; anchors.centerIn: parent; text: root.planning ? "↑↓ select   ← → move   x leave out   + add   w words   k keep this day   esc back" : root.closing ? "↑↓ select   d done   t tomorrow   w its line   l let go   + something else   k close the day   esc back" : root.asking !== "" ? "⏎ save   esc back" : (root.onTask ? "s stop here   n back to it   " : root.placeTask ? "n continue   " : "") + (root.catcher !== "" ? "c catch   " : "") + "↑↓ select   ⏎ start   o note   l let go   " + (root.onTask || root.placeTask ? "" : "u undo   1–3 fit · 0 any   ") + "p plan   " + (root.dayer !== "" ? "e evening   " : "") + "g goals   esc close" } }
            }
        }
    }
}
