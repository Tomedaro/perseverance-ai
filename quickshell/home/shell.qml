import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Hyprland
import QtQuick
import QtQuick.Layouts
import QtQuick.Effects

ShellRoot {
    id: root
    property bool reducedMotion: Quickshell.env("PERSEVERANCE_REDUCED_MOTION") === "1"
    readonly property string engine: Quickshell.env("PERSEVERANCE_HOME_CMD") || "perseverance-home"
    readonly property string planner: Quickshell.env("PERSEVERANCE_PLAN_CMD") || "perseverance-open"
    readonly property string listener: Quickshell.env("PERSEVERANCE_LISTEN_CMD") || ""
    readonly property string catcher: Quickshell.env("PERSEVERANCE_CATCH_CMD") || ""
    readonly property string dayer: Quickshell.env("PERSEVERANCE_DAY_CMD") || ""
    readonly property string mono: "JetBrainsMono Nerd Font"
    readonly property string crt: vt.status === FontLoader.Ready ? vt.name : mono
    // VT323 covers Latin only. Other scripts (Cyrillic, …) use the mono face, scaled to VT323's visual size,
    // so a Russian title doesn't jump out bigger than its neighbours.
    readonly property var latin: /^[\u0000-\u024F\u1E00-\u1EFF\u2000-\u206F\u20A0-\u20CF\u2100-\u21FF\u2460-\u27BF]*$/
    function face(s) { return latin.test(s || "") ? crt : mono }
    function px(s, n) { return latin.test(s || "") ? n : Math.round(n * 0.7) }
    readonly property bool noGoals: !!viewData && viewData.goals.note && viewData.goals.rows.length === 0 && !viewData.warnings.includes("goals_note_too_large")
    // Amber Cathode; muted and control match the bar's contrast-checked values (~/NixOS modules/themes/amber-cathode.nix).
    readonly property var p: ({bg:"#0c0a04", surface:"#110e06", selected:"#221a08", border:"#2a2208", line:"#5a4410", control:"#9d7527", read:"#f0b46a", text:"#e07828", hi:"#ffb000", muted:"#b67432", faint:"#6a4e14", glow:"#ffc844"})
    property var viewData: null
    property bool shown: false
    property bool reading: false
    property bool crashed: false
    property var problems: null
    property bool refreshPending: false
    property string problemId: ""
    property string goalOpen: ""      // the goal whose projects are being chosen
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
    property var caught: null         // the Catch view (change 0018); null = not read yet
    property bool catchUnread: false  // another read was asked for while one was running
    property string caughtOpen: ""    // the thought shown in full
    property string deleting: ""      // DELETE was pressed once
    property bool earlierShown: false
    property bool keepPrivate: false
    // The open plan card (change 0019). planDay: "" = no day, "?" = its day has passed and a new one is needed.
    property string planFor: ""       // a remark whose ADD TO PLAN was pressed
    property string planDay: ""
    property string planTime: ""
    property int planWeek: 0          // the first day shown, counted from today
    readonly property var planTimes: [["MORNING", "09:00"], ["AFTERNOON", "14:00"], ["EVENING", "19:00"], ["NO TIME", ""]]
    // Plan the day (change 0020). Nothing is written before KEEP THIS DAY.
    property bool planning: false     // the Plan view is shown instead of home
    property var day: null            // the day as the engine read it; null = not read yet
    property double dayReadAt: 0
    property var planItems: []        // the user's own things and the suggestions (mine: false), by time
    property string planPicked: ""    // ID of the selected item
    property int planHave: 0          // minutes the user has; 0 = not said
    property string planSay: ""
    property string planBusy: ""      // what is running: "reading", "drafting", "keeping"
    property bool planFailed: false   // the day could not be read
    property bool planAdding: false
    property var planLeftOut: []      // suggestions the user refused, not offered again
    property var planRemoved: []      // his own things that go back to the loose ends
    property int planTurn: 0          // an answer to an older question is ignored
    property string kept: ""          // after keeping: what happened, with UNDO
    property bool keptUndo: false
    property double viewReadAt: 0
    // Close the day (change 0021). Nothing is written before CLOSE THE DAY.
    property bool closing: false      // the closing view is shown instead of home
    property var evening: null        // what the day held, as the engine read it; null = not read yet
    property double eveningReadAt: 0
    property var closeItems: []       // the day's things; choice: "" (leave as it is), "done", "tomorrow" or "let go"
    property string closePicked: ""
    property string closeSay: ""
    property string closeBusy: ""     // what is running: "reading", "closing"
    property bool closeFailed: false
    property bool closeAdding: false
    property int closeTurn: 0
    property bool keptNext: false     // offer to plan the next day
    property string keptLine: ""      // where the first task moved to tomorrow starts
    property var closeLines: ({})     // lines typed in the closing view, by task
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
    // The Coach card: "" = none, "small", "full", "stop", "stuck", "tired", "thinking", "reply", "learn" or "done"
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
    property int working: 0           // engine calls under way
    property int minute: 0            // makes the clock move while the panel stays open
    Timer { interval: 60000; repeat: true; running: root.shown; onTriggered: root.minute++ }
    function clockAfter(start, since) { minute; return Math.min(1439, start + Math.floor((Date.now() - since) / 60000)) }
    readonly property int homeNow: viewData ? clockAfter(minutesOf(viewData.clock), viewReadAt) : 420
    readonly property int closeNow: evening ? (evening.after_midnight ? 1440 : clockAfter(evening.now, eveningReadAt)) : homeNow
    readonly property var closeLoose: evening ? evening.loose.filter(r => !closeItems.some(i => i.id === r.id)) : []
    readonly property bool isEvening: dayer !== "" && !!viewData && viewData.state !== "incomplete" && !viewData.closed && (homeNow >= 1080 || homeNow < 240)
    readonly property var page: planning ? planBody : closing ? closeBody : body
    readonly property int planNow: day ? clockAfter(day.now, dayReadAt) : 420
    readonly property int planTotal: planItems.reduce((n, i) => n + (i.dur || 0), 0)
    readonly property bool planOver: planHave > 0 && planTotal > planHave
    readonly property var planLoose: !day ? [] : day.caught.concat(planRemoved, day.loose).filter(r => !planItems.some(i => i.id === r.id))
    readonly property var planGoal: day && day.projects.length ? day.goals.find(g => g.ask) || null : null
    // An answer that was just opened counts as read at once, but keeps its place while it is open.
    readonly property var caughtRows: !caught ? [] : caught.rows.concat(caught.earlier.filter(r => r.id === caughtOpen))
        .sort((a, b) => b.at - a.at).concat(earlierShown ? caught.earlier.filter(r => r.id !== caughtOpen) : [])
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
    FontLoader { id: vt; source: Quickshell.env("PERSEVERANCE_VT323") ? "file://" + Quickshell.env("PERSEVERANCE_VT323") : "" }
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
        planning = false; closing = false; kept = ""; keptLine = ""; placeSay = ""; asking = ""; askOnRead = false; minute++;
        if (coach !== "learn") learning = null;
        showCoach(onTask ? "small" : "");
        if (listener !== "" && !momentsProcess.running) momentsProcess.running = true;
        caughtOpen = ""; deleting = ""; earlierShown = false; goalOpen = ""; readCaught();
        refresh(); Qt.callLater(() => keys.forceActiveFocus());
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
        if (catcher !== "") for (let r of caughtRows) a.push({kind:"caught", row:r});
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
        if (s.kind === "caught") { openCaught(s.row); return }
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
    function lateNow() { return (viewData ? homeNow : new Date().getHours() * 60) >= 1260 }
    function plan() { if (dayer === "") askPlanner(); else openPlan(lateNow()) }  // from 21:00, tomorrow
    // Resume (change 0023): the engine owns the places; the panel shows them and passes on what was pressed.
    function lineUnder(row) { return (onTask && onTask.id === row.id) || (placeTask && placeTask.id === row.id) ? "" : row.line }
    function carryOn() { if (onTask && onTask.back) action("back", null); else action("start", onTask || placeTask) }
    function stopHere() { if (onTask) { placeSay = ""; asking = "stop" } }
    function setPlace(args, input, told, canUndo) {
        if (placeBusy) return;
        placeBusy = true;
        let task = onTask;
        dayComponent.createObject(root, {command:[engine].concat(args), input:input ? JSON.stringify(input) : "", done:r => {
            let ok = !!r && r.ok;
            placeBusy = false; asking = "";
            placeSay = ok ? told : r && r.error ? r.error : "Couldn't save that. Try again."; placeUndo = ok && canUndo;
            learning = ok && task && r.apps && r.apps.length ? learnFrom(task, r.apps) : null; learnSay = "";
            // In the card a line that wasn't saved stays in its field.
            if (!shown && (ok || coach !== "stop")) showCoach(learning ? "learn" : "done");
            keys.forceActiveFocus(); refresh();
        }, running:true});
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
        learning = {id:row.id, title:row.title, scope:row.scope || null, edit:true, options:options, keep:options.map(o => o.key), all:row.kit ? row.kit.all : !!row.scope, workspace:row.kit ? row.kit.workspace || 0 : 0, adding:false};
        if (!options.length) addOpen();
    }
    function patchLearning(patch) { if (learning) learning = Object.assign({}, learning, patch); learnSay = "" }
    function toggleOpen(key) { patchLearning({keep:learning.keep.includes(key) ? learning.keep.filter(k => k !== key) : learning.keep.concat([key])}) }
    function addOpen() {
        patchLearning({adding:true});
        dayComponent.createObject(root, {command:[engine, "apps"], input:"", done:r => { if (r && r.ok) appList = r.apps }, running:true});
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
        dayComponent.createObject(root, {command:[engine, "remember", l.id], input:JSON.stringify({keep:l.keep, all:l.all, workspace:l.workspace}), done:r => {
            learnBusy = false;
            if (!r || !r.ok) { learnSay = r && r.error ? r.error : "Couldn't save that. Try again."; return }
            learning = null; placeUndo = false;
            placeSay = "START will open " + (listOf(r.opens) || "nothing") + (l.all ? " for " + l.scope : " for this task") + (l.workspace ? ", on workspace " + l.workspace : "") + ".";
            if (!shown) showCoach("done");
            refresh();
        }, running:true});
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
    readonly property bool coachAsks: ["stop", "stuck", "learn"].includes(coach)
    readonly property bool coachOn: !shown && coach !== "" && coachScreen !== null && (onTask !== null || ["learn", "done"].includes(coach))
    function showCoach(state) {
        // Anything but the small fire stays where it was opened, until it is done.
        coachMonitor = ["", "small"].includes(state) ? "" : state === "full" ? coachMonitor : coachWhere || (screenForFocus("") || {name:""}).name;
        if (["stop", "full"].includes(state)) placeSay = "";
        if (state === "small") coachNote = "";
        coach = state;
    }
    function cardKey() {
        if (!shown && coach === "learn") return true;
        if (!onTask) return false;
        if (shown) { planning = false; closing = false; stopHere(); return true }
        if (coach === "full") showCoach("stop");
        else if (!["stop", "stuck", "thinking"].includes(coach)) { coachMonitor = (screenForFocus("") || {name:""}).name; showCoach("full") }
        return true;
    }
    onOnTaskChanged: {
        if (onTask) { if (startedId === onTask.id) { startedId = ""; showCoach("full") } else if (coach === "") showCoach("small") }
        else { fiveTimer.stop(); if (!["", "learn", "done"].includes(coach)) showCoach("") }
    }
    Timer { id: restTimer; interval: root.coachNote !== "" ? 20000 : 9000; running: root.coachOn && root.coach === "full" && !root.coachHovered; onTriggered: root.showCoach("small") }
    Timer { interval: 6000; running: root.coachOn && root.coach === "done" && !root.coachHovered; onTriggered: root.showCoach(root.onTask ? "small" : "") }
    Timer { id: fiveTimer; interval: 300000; onTriggered: if (["small", "full"].includes(root.coach)) { root.coachNote = "That was five minutes. Stop here, or go on."; root.showCoach("full") } }
    // A start from an earlier day, or a task finished in Obsidian, should not keep its fire.
    Timer { interval: 1800000; repeat: true; running: root.onTask !== null && !root.shown; onTriggered: root.refresh() }
    function askSmaller(words) {
        if (!onTask || words.trim() === "") return;
        let turn = ++coachTurn;
        stuckSaid = words; step = ""; showCoach("thinking");
        callDay(["smaller"], {title:onTask.title, words:words, before:steps}, r => {
            if (turn !== coachTurn || coach !== "thinking") return;
            if (r && r.ok) { step = r.step; steps = steps.concat([r.step]) }
            else stepSay = r && r.error ? r.error : "No answer came back. You can ask again.";
            showCoach("reply");
        });
    }
    // The step becomes the task's line: private, and the first thing to change when the user stops.
    function takeStep() {
        let text = step;
        dayComponent.createObject(root, {command:[engine, "line", onTask.id], input:JSON.stringify({line:text}), done:r => {
            if (r && r.ok) showCoach("full"); else { step = ""; stepSay = r && r.error ? r.error : "Couldn't save that. Try again." }
            refresh();
        }, running:true});
    }
    Component.onCompleted: refresh()  // the small fire is back after a restart

    function minutesOf(s) { return s ? Number(s.slice(0, 2)) * 60 + Number(s.slice(3, 5)) : -1 }
    function clockOf(m) { return String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0") }
    function lengthOf(m) { return m < 60 ? m + "m" : Math.floor(m / 60) + "h" + (m % 60 ? " " + String(m % 60).padStart(2, "0") + "m" : "") }
    function callDay(args, input, done) { dayComponent.createObject(root, {command:[dayer].concat(args), input:input ? JSON.stringify(input) : "", done:done, running:true}) }
    function openPlan(tomorrow) {
        planning = true; closing = false; caughtOpen = ""; kept = ""; stopListening();
        // A draft that was left is still there for half an hour.
        if (day && day.tomorrow === tomorrow && day.day === iso(dayAt(tomorrow ? 1 : 0)) && Date.now() - dayReadAt < 1800000) return;
        day = null; planItems = []; planLeftOut = []; planRemoved = []; planAdding = false; planFailed = false; planSay = ""; planBusy = "reading";
        let turn = ++planTurn;
        callDay(tomorrow ? ["view", "--tomorrow"] : ["view"], null, r => {
            if (turn !== planTurn) return;
            planBusy = "";
            if (!r || !r.ok) { planFailed = true; planSay = r && r.error ? r.error : "Couldn't read your tasks."; return }
            day = r; dayReadAt = Date.now(); setPlan(r.items.map(i => planItem(i, true)));
            planPicked = planItems.length ? planItems[0].id : "";
            if (r.kept) planSay = "This is the day you kept. Changes count when you keep it again.";
            else if (planOver) planSay = "This is more than you have, so I added nothing. What can wait?";
            else draft("");
        });
    }
    function planItem(r, mine) { return {id:r.id, rev:r.rev || "", fixed:!!r.fixed, dated:!!r.dated, title:r.title, project:r.project || null, at:r.at || "", dur:r.dur || null, mine:mine, why:r.why || ""} }
    function setPlan(list) { planItems = list.slice().sort((a, b) => (a.at || "99").localeCompare(b.at || "99")) }
    function planPayload(words) { return Object.assign({}, day, {now:planNow, items:planItems, removed:planRemoved, have:planHave, words:words, left_out:planLeftOut.map(i => i.id), left_out_titles:planLeftOut.map(i => i.title)}) }
    function draft(words) {
        if (!day || planBusy !== "") return;
        planBusy = "drafting";
        let turn = ++planTurn;
        callDay(["draft"], planPayload(words), r => {
            if (turn !== planTurn) return;
            planBusy = "";
            if (!r || !r.ok) { planSay = r && r.error ? r.error : "No suggestions came back. You can plan without them."; return }
            // What the user did meanwhile wins.
            let mine = planItems.filter(i => i.mine);
            setPlan(mine.concat(r.suggestions.filter(s => !mine.some(i => i.id === s.id) && !planLeftOut.some(i => i.id === s.id))));
            planSay = r.say;
            if (planIndex() < 0) planPicked = planItems.length ? planItems[0].id : "";
        });
    }
    function planIndex() { return planItems.findIndex(i => i.id === planPicked) }
    function changePicked(patch) { let i = planIndex(); if (i >= 0 && !planItems[i].fixed) setPlan(planItems.map((x, k) => k === i ? Object.assign({}, x, patch) : x)) }
    function firstStart() { return day && day.tomorrow ? 420 : Math.max(420, Math.ceil(planNow / 15) * 15) }
    function movePicked(minutes) { changePicked({at:clockOf(Math.max(firstStart(), Math.min(1365, minutes)))}) }
    function shiftPicked(by) { let i = planIndex(); if (i >= 0) movePicked(planItems[i].at ? minutesOf(planItems[i].at) + by : freeTime(planItems[i].dur)) }
    function freeTime(dur) {
        for (let t = Math.max(firstStart(), 540); t < 1350; t += 15)
            if (!planItems.some(i => i.at && t < minutesOf(i.at) + (i.dur || 30) && t + (dur || 30) > minutesOf(i.at))) return t;
        return Math.min(1365, firstStart());
    }
    function dropItem(item) {
        if (item.fixed) return;
        let k = planItems.findIndex(i => i.id === item.id);
        if (!item.mine) { planLeftOut = planLeftOut.concat([item]); planSay = item.id.startsWith("new:") ? "Left out." : "Left out. It stays where it was." }
        else if (day.items.some(i => i.id === item.id)) { planRemoved = planRemoved.concat([item]); planSay = "Not on this day. When you keep the day, it goes to your loose ends." }
        else planSay = "Left out. It stays where it was.";
        setPlan(planItems.filter(i => i.id !== item.id));
        planPicked = planItems.length ? planItems[Math.min(k, planItems.length - 1)].id : "";
    }
    function addItem(row) {
        let item = planItem(row, true);
        planRemoved = planRemoved.filter(i => i.id !== row.id); planLeftOut = planLeftOut.filter(i => i.id !== row.id);
        if (!item.at || minutesOf(item.at) < firstStart()) item.at = clockOf(freeTime(item.dur));
        setPlan(planItems.concat([item])); planPicked = item.id; planAdding = false;
        planSay = item.dur ? "Added at " + item.at + ". Move it with ← →." : "How long would it take, roughly?";
    }
    function clearSuggestions() { planLeftOut = planLeftOut.concat(planItems.filter(i => !i.mine)); setPlan(planItems.filter(i => i.mine)); if (planIndex() < 0) planPicked = planItems.length ? planItems[0].id : ""; planSay = "Only your own things now." }
    function keepDay() {
        if (!day || planBusy === "keeping") return;
        if (!planItems.length && !planRemoved.length) { planSay = "Nothing to keep yet."; return }
        planBusy = "keeping";
        let turn = ++planTurn, name = day.tomorrow ? "Tomorrow" : "This day";
        callDay(["keep"], planPayload(""), r => {
            if (turn !== planTurn) return;
            planBusy = "";
            if (!r || !r.ok) { planSay = r && r.error ? r.error : "Couldn't keep this day. Try again."; return }
            day = null; planning = false; selection = 0;
            kept = [name + " is kept."].concat(r.failed).join(" "); keptLine = ""; keptUndo = true; keptNext = false;
            refresh(); readCaught();
        });
    }
    function undoDay() {
        keptUndo = false; keptNext = false; keptLine = "";
        callDay(["undo"], null, r => { kept = r && r.ok ? ["Everything is back as it was."].concat(r.failed).join(" ") : r && r.error ? r.error : "Couldn't undo that."; day = null; refresh(); readCaught() });
    }
    function dayName(s) { return fromIso(s).toLocaleDateString(Qt.locale("en_GB"), "dddd") }
    function openClose() {
        if (dayer === "") { askPlanner(); return }
        closing = true; planning = false; caughtOpen = ""; kept = ""; stopListening();
        evening = null; closeItems = []; closeLines = {}; closePicked = ""; closeAdding = false; closeFailed = false; closeSay = ""; closeBusy = "reading";
        let turn = ++closeTurn;
        callDay(["evening"], null, r => {
            if (turn !== closeTurn) return;
            closeBusy = "";
            if (!r || !r.ok) { closeFailed = true; closeSay = r && r.error ? r.error : "Couldn't read your tasks."; return }
            evening = r; eveningReadAt = Date.now();
            // What was called finished during the day comes marked, also when it was not planned.
            closeItems = r.items.map(i => Object.assign({}, i, {choice:i.finished && !i.done && !i.fixed ? "done" : ""}))
                .concat(r.loose.filter(i => i.finished).map(i => Object.assign({}, i, {at:"", done:false, added:true, choice:"done"})));
            let open = closeItems.filter(i => !i.done && !i.fixed), first = open.find(i => i.choice === "") || open[0];
            closePicked = first ? first.id : "";
            closeAdding = open.length === 0 && r.loose.length > 0;
            closeSay = open.length ? "What you don't mark stays as it is." : closeItems.some(i => i.done) ? "Everything you planned is finished." : "Nothing was planned. Did you finish something anyway?";
        });
    }
    function choose(id, choice) {
        let item = closeItems.find(i => i.id === id);
        if (!item || item.done || item.fixed || closeBusy !== "") return;
        let next = item.choice === choice ? "" : choice;
        closePicked = id;
        // Something added from the loose ends goes back there when nothing is chosen for it.
        closeItems = next === "" && item.added ? closeItems.filter(i => i.id !== id) : closeItems.map(i => i.id === id ? Object.assign({}, i, {choice:next}) : i);
        closeSay = next === "let go" ? "Let go. It leaves your days and loose ends, and stays in your vault." : "What you don't mark stays as it is.";
    }
    // Keys go on to the next thing without a choice, so a day closes with one key each.
    function chooseNext(choice) {
        let k = closeItems.findIndex(i => i.id === closePicked);
        choose(closePicked, choice);
        let rest = closeItems.slice(k + 1).concat(closeItems.slice(0, Math.max(0, k))).find(i => !i.done && !i.fixed && i.choice === "");
        let now = closeItems.find(i => i.id === closePicked);
        if (rest && (!now || now.choice !== "")) closePicked = rest.id;
    }
    function addFinished(row) {
        if (closeBusy !== "") return;
        closeItems = closeItems.concat([Object.assign({}, row, {at:"", done:false, added:true, choice:"done"})]); closePicked = row.id;
        closeAdding = closeLoose.length > 0;
    }
    function closeDay() {
        if (!evening || closeBusy !== "") return;
        closeBusy = "closing";
        let turn = ++closeTurn, name = dayName(evening.day);
        let chosen = closeItems.filter(i => i.choice !== "").map(i => Object.assign({}, i, {line:closeLines[i.id] ?? i.line}));
        callDay(["close"], {day:evening.day, items:chosen}, r => {
            if (turn !== closeTurn) return;
            closeBusy = "";
            if (!r || !r.ok) { closeSay = r && r.error ? r.error : "Couldn't close this day. Try again."; return }
            closing = false; selection = 0; day = null;
            let first = chosen.find(i => i.choice === "tomorrow" && i.line.trim() !== "");
            kept = [name + " is closed."].concat(r.lit.length ? ["You moved " + r.lit.join(" and ") + " forward."] : [], r.failed, first ? [(evening.after_midnight ? dayName(evening.next) : "Tomorrow") + ", “" + first.title + "” starts here:"] : []).join(" ");
            keptLine = first ? first.line.trim() : ""; keptUndo = true; keptNext = true;
            refresh(); readCaught();
        });
    }
    function planNext() { openPlan(evening.next !== iso(dayAt(0))) }
    function closeViewKey(event) {
        let open = closeItems.filter(i => !i.done && !i.fixed), k = open.findIndex(i => i.id === closePicked), typed = event.text;
        if (event.key === Qt.Key_Escape) closing = false;
        else if (event.key === Qt.Key_Down || event.key === Qt.Key_Up) { if (open.length) closePicked = open[Math.max(0, Math.min(open.length - 1, k + (event.key === Qt.Key_Down ? 1 : -1)))].id }
        else if (typed === "d") chooseNext("done");
        else if (typed === "t") chooseNext("tomorrow");
        else if (typed === "l") chooseNext("let go");
        else if (typed === "w") { let i = closeItems.findIndex(i => i.id === closePicked && i.choice === "tomorrow"); if (i >= 0) closeRows.itemAt(i).write() }
        else if (typed === "+") closeAdding = !closeAdding;
        else if (typed === "k") closeDay();
        else return;
        event.accepted = true;
    }
    // projects: the whole new list; null = this heading is not a goal.
    function linkGoal(name, projects) {
        if (linking) return;
        linking = true;
        callDay(projects ? ["link", "--", name].concat(projects) : ["link", "--not-a-goal", "--", name], null, r => {
            linking = false;
            if (!r || !r.ok) { if (planning) planSay = "Couldn't save that. Try again."; else say("Couldn't save that. Try again."); return }
            if (day) day = Object.assign({}, day, {goals:day.goals.filter(g => projects || g.name !== name).map(g => g.name === name ? Object.assign({}, g, {ask:false, projects:projects}) : g)});
            refresh();
        });
    }
    function toggleProject(goal, project) {
        linkGoal(goal.name, goal.projects.includes(project) ? goal.projects.filter(p => p !== project) : goal.projects.concat([project]));
    }
    function planViewKey(event) {
        let i = planIndex(), typed = event.text;
        if (event.key === Qt.Key_Escape) planning = false;
        else if (event.key === Qt.Key_Down || event.key === Qt.Key_Up) { if (planItems.length) planPicked = planItems[Math.max(0, Math.min(planItems.length - 1, i + (event.key === Qt.Key_Down ? 1 : -1)))].id }
        else if (event.key === Qt.Key_Left || event.key === Qt.Key_Right) shiftPicked(event.key === Qt.Key_Right ? 15 : -15);
        else if (typed === "x") { if (i >= 0) dropItem(planItems[i]) }
        else if (typed === "+") planAdding = !planAdding;
        else if (typed === "w") wordsField.forceActiveFocus();
        else if (typed === "k") keepDay();
        else return;
        event.accepted = true;
    }
    Component {
        id: dayComponent
        Process {
            id: dayProcess
            property string input
            property var done
            property var result: null
            Component.onCompleted: root.working++
            Component.onDestruction: root.working--
            stdinEnabled: true
            stdout: SplitParser { onRead: data => { try { dayProcess.result = JSON.parse(data) } catch (e) {} } }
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
    // Catch: the engine owns the files; the panel shows them and passes on what was pressed.
    function readCaught() {
        if (catcher === "") return;
        if (caughtProcess.running) { catchUnread = true; return }
        caughtProcess.running = true;
    }
    function openCaught(row) {
        deleting = ""; planFor = "";
        caughtOpen = caughtOpen === row.id ? "" : row.id;
        if (row.plan) draftPlan(row);
        if (row.state === "ready" || (row.state === "plan" && caughtOpen === row.id)) catchAction(["read", row.id]);
        // Closing a read thought folds it into "earlier"; keep the selection on something that exists.
        Qt.callLater(() => { let i = entries().findIndex(e => e.kind === "caught" && e.row.id === row.id); selection = Math.max(0, i) });
    }
    function deleteCaught(row) {
        if (deleting !== row.id) { deleting = row.id; return }
        deleting = ""; caughtOpen = ""; catchAction(["delete", row.id]);
    }
    // Days are local "2026-12-27" strings; a day is not always 24 hours long.
    function dayAt(n) { let d = new Date(); return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n) }
    function iso(d) { return Qt.formatDate(d, "yyyy-MM-dd") }
    function fromIso(s) { let p = s.slice(0, 10).split("-"); return new Date(Number(p[0]), p[1] - 1, Number(p[2])) }
    function daysTo(s) { return Math.round((fromIso(s) - dayAt(0)) / 864e5) }
    function longWhen(s) { return s ? fromIso(s).toLocaleDateString(Qt.locale("en_GB"), "dddd d MMMM") + (s.length > 10 ? ", " + s.slice(11) : "") : "No day yet" }
    function shortWhen(s) { return s ? fromIso(s).toLocaleDateString(Qt.locale("en_GB"), "ddd d MMM").toUpperCase() + (s.length > 10 ? " " + s.slice(11) : "") : "no day" }
    function choosing(row) { return row.state === "plan" || (planFor === row.id && ["ready", "read"].includes(row.state)) }
    function pickDay(day) { planDay = day; if (day.length === 10) planWeek = Math.floor(daysTo(day) / 7) * 7 }
    function draftPlan(row) { planTime = row.plan.time; planWeek = 0; pickDay(row.plan.day !== "" && daysTo(row.plan.day) < 0 ? "?" : row.plan.day) }
    function addPlan(row) {
        if (planDay === "?" || (planDay !== "" && daysTo(planDay) < 0)) { say("Pick a day first."); return }
        catchAction(["plan", row.id, planDay === "" ? "someday" : planDay + (planTime ? "T" + planTime.replace(":", "") : "")].concat(row.clash ? ["--new"] : []));
    }
    // Keys on an open card: ← → day, t time, a add.
    function planKey(event) {
        let s = selected();
        if (!s || s.kind !== "caught" || caughtOpen !== s.row.id || !choosing(s.row)) return false;
        if (event.key === Qt.Key_Left || event.key === Qt.Key_Right) {
            let n = (planDay.length === 10 ? daysTo(planDay) : -1) + (event.key === Qt.Key_Right ? 1 : -1);
            pickDay(n < 0 ? "" : iso(dayAt(n)));
        } else if (event.text === "t") planTime = planTimes[(planTimes.findIndex(t => t[1] === planTime) + 1) % 4][1];
        else if (event.text === "a") addPlan(s.row);
        else return false;
        return true;
    }
    function catchAction(args, text) { catchComponent.createObject(root, {command:[catcher].concat(args), text:text || "", adding:args[0] === "add", running:true}) }
    function addCaught(text) { if (text.trim() !== "") catchAction(keepPrivate ? ["add", "--private"] : ["add"], text) }
    Timer { interval: 3000; repeat: true; running: root.shown && !!root.caught && root.caught.rows.some(r => ["waiting", "adding"].includes(r.state)); onTriggered: root.readCaught() }
    Process {
        id: caughtProcess
        property string line: ""
        property string shownLine: ""  // an unchanged view is not assigned again, so rows are not rebuilt under the pointer
        command: [root.catcher, "view"]
        stdout: SplitParser { onRead: data => { caughtProcess.line = data } }
        onStarted: line = ""
        onExited: (code, status) => {
            let found = null; try { found = JSON.parse(line) } catch (e) {}
            if (code !== 0 || !found || found.version !== 1) root.say(found && found.error ? found.error : "Couldn't read your caught thoughts.");
            else if (line !== shownLine) { shownLine = line; root.caught = found }
            if (root.catchUnread) { root.catchUnread = false; Qt.callLater(() => root.readCaught()) }
        }
    }
    Component {
        id: catchComponent
        Process {
            id: catchProcess
            property string text
            property bool adding
            property var result: null
            Component.onCompleted: root.working++
            Component.onDestruction: root.working--
            stdinEnabled: true
            stdout: SplitParser { onRead: data => { try { catchProcess.result = JSON.parse(data) } catch (e) {} } }
            onStarted: { if (adding) write(text); stdinEnabled = false }
            onExited: (code, status) => {
                if (!result || !result.ok) root.say(result && result.error ? result.error : "Couldn't save that. Try again.");
                // The text stays in the field until it is safely stored.
                else if (adding) { if (field.text === text) field.text = ""; root.keepPrivate = false }
                else if (command[1] === "plan") root.refresh();
                root.readCaught();
                destroy();
            }
        }
    }
    IpcHandler {
        target: "perseverance"
        function toggle(): void { if (root.shown) root.hidePanel(); else root.showPanel() }
        // The launcher has already switched to `workspace`, which lives on `monitor`.
        function toggleOn(monitor: string, workspace: string): void { if (root.shown) root.hidePanel(); else root.showPanel(monitor, workspace) }
        function show(): void { root.showPanel() }
        // The reminders open the Plan view and the closing view directly.
        function planOn(monitor: string, workspace: string): void { root.showPanel(monitor, workspace); root.plan() }
        function closeOn(monitor: string, workspace: string): void { root.showPanel(monitor, workspace); root.openClose() }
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
            return !root.reading && !root.refreshPending && root.working === 0 && Object.keys(root.inflight).length === 0 && !caughtProcess.running && !root.catchUnread && !momentsProcess.running;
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
    component Glow: Text {
        id: t
        property real glow: 0.4
        property bool glowing: true
        color: root.p.text; textFormat: Text.PlainText; renderType: Text.NativeRendering
        layer.enabled: glowing
        layer.effect: MultiEffect { shadowEnabled: true; shadowColor: root.p.glow; shadowOpacity: 0.55; shadowBlur: t.glow; blurMax: 20; autoPaddingEnabled: true }
        Behavior on color { enabled: !root.reducedMotion; ColorAnimation { duration: 260 } }
    }
    component Small: Text { color: root.p.muted; font.family: root.mono; font.pixelSize: 11; textFormat: Text.PlainText }
    component Key: Rectangle {
        id: key
        property string label: ""
        property bool filled: false
        property bool big: false
        property bool picked: false
        signal pressed()
        // Extra padding: at fractional scales the hinted pixel font draws wider than its measured width.
        implicitWidth: labelText.implicitWidth + (big ? 42 : 26); implicitHeight: big ? 48 : 26
        radius: 2; color: filled ? (mouse.containsMouse ? root.p.glow : root.p.hi) : picked ? root.p.line : (mouse.containsMouse ? root.p.selected : "transparent")
        border.color: filled || picked || mouse.containsMouse ? root.p.hi : root.p.control
        Glow { id: labelText; anchors.centerIn: parent; text: key.label; font.family: key.big ? root.crt : root.mono; font.pixelSize: key.big ? 28 : 11; color: key.filled ? root.p.bg : root.p.hi; glowing: !key.filled }
        // Focus first: pressing may rebuild the row this key is in.
        MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { keys.forceActiveFocus(); key.pressed() } }
    }
    component PlanCard: Column {
        id: card
        property var row
        readonly property bool dated: root.planDay.length === 10
        width: parent ? parent.width : 0; spacing: 9
        Glow { width: parent.width; wrapMode: Text.Wrap; text: card.row.plan.title; font.family: root.face(text); font.pixelSize: root.px(text, 26); color: root.p.hi }
        Small { color: root.p.read; font.pixelSize: 13; text: root.planDay === "?" ? "That was for " + root.longWhen(card.row.plan.day) + ". Pick a new day." : card.dated ? root.longWhen(root.planDay) : "Which day?" }
        Row {
            spacing: 4
            Key { height: 42; label: "◂"; onPressed: root.planWeek = Math.max(0, root.planWeek - 7) }
            Repeater {
                model: 7
                Rectangle {
                    id: cell; required property int index
                    readonly property var date: root.dayAt(root.planWeek + index)
                    readonly property bool picked: root.planDay === root.iso(date)
                    width: 48; height: 42; radius: 2; color: picked ? root.p.line : cellMouse.containsMouse ? root.p.selected : "transparent"; border.color: picked || cellMouse.containsMouse ? root.p.hi : root.p.border
                    Small { anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 5 } font.pixelSize: 9; text: cell.date.toLocaleDateString(Qt.locale("en_GB"), "ddd").toUpperCase(); color: cell.picked ? root.p.hi : root.p.muted }
                    Small { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 4 } font.pixelSize: 14; text: cell.date.getDate(); color: cell.picked ? root.p.hi : root.p.read }
                    MouseArea { id: cellMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { root.planDay = root.iso(cell.date); keys.forceActiveFocus() } }
                }
            }
            Key { height: 42; label: "▸"; onPressed: root.planWeek += 7 }
            Key { height: 42; label: "NO DAY"; picked: root.planDay === ""; onPressed: root.planDay = "" }
        }
        Small { visible: card.dated; color: root.p.read; font.pixelSize: 13; text: root.planTime ? "At " + root.planTime : "What time?" }
        Row {
            visible: card.dated; spacing: 4
            Repeater { model: root.planTimes; Key { required property var modelData; label: modelData[0]; picked: root.planTime === modelData[1]; onPressed: root.planTime = modelData[1] } }
            Rectangle {
                readonly property bool own: !root.planTimes.some(t => t[1] === root.planTime)
                width: 66; height: 26; radius: 2; color: own ? root.p.line : root.p.surface; border.color: own || timeField.activeFocus ? root.p.hi : root.p.control
                TextInput {
                    id: timeField
                    function typed() { let t = /^([01]?\d|2[0-3])[:.]?([0-5]\d)$/.exec(text); return t && text.length > 3 ? t[1].padStart(2, "0") + ":" + t[2] : "" }
                    function follow() { if (typed() !== root.planTime || root.planTime === "") text = root.planTimes.some(t => t[1] === root.planTime) ? "" : root.planTime }
                    anchors.fill: parent; horizontalAlignment: TextInput.AlignHCenter; verticalAlignment: TextInput.AlignVCenter
                    color: root.p.hi; font.family: root.mono; font.pixelSize: 11; maximumLength: 5; selectByMouse: true
                    Component.onCompleted: follow()
                    onTextEdited: if (typed() !== "") root.planTime = typed()
                    Connections { target: root; function onPlanTimeChanged() { timeField.follow() } }
                    Keys.onPressed: event => { if ([Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape].includes(event.key)) { keys.forceActiveFocus(); event.accepted = true } }
                    Small { visible: timeField.text === ""; anchors.centerIn: parent; text: "10:30…" }
                }
            }
        }
        Small { visible: card.row.clash !== ""; width: parent.width; wrapMode: Text.Wrap; color: root.p.read; text: "You already have a task called “" + card.row.clash + "”. Add this one with its date in the name?" }
        Small { text: "← → day   t time   a add" }
    }
    component Line: RowLayout {
        property string text: ""
        Layout.fillWidth: true; spacing: 10
        Rectangle { Layout.fillHeight: true; implicitWidth: 2; color: root.p.line }
        Text { Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText; font.family: root.mono; font.pixelSize: 15; color: root.p.read; text: parent.text }
    }
    // The task that was started, or the place where one was left (change 0023).
    component PlaceCard: Rectangle {
        id: card
        property bool quiet: false
        readonly property var row: root.onTask || root.placeTask || ({id:"", title:"", line:"", when:"", since:"", opens:""})
        readonly property bool running: root.onTask !== null
        implicitHeight: cardBody.implicitHeight + 28; radius: 2; color: quiet ? "transparent" : root.p.selected; border.color: root.p.line; opacity: root.reading ? 0.7 : 1
        Rectangle { width: 3; height: parent.height; color: card.quiet ? root.p.line : root.p.hi }
        Connections { target: root; function onAskingChanged() { if (root.asking !== "") { placeField.text = card.row.line; placeField.forceActiveFocus(); placeField.selectAll() } } }
        ColumnLayout {
            id: cardBody; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14; leftMargin: 23 } spacing: 10
            RowLayout {
                Layout.fillWidth: true; spacing: 8
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 5
                    Small { text: card.running ? "YOU STARTED THIS AT " + card.row.since : (card.row.started ? "YOU STARTED THIS · " : "YOU STOPPED HERE · ") + card.row.when.toUpperCase() }
                    Glow { Layout.fillWidth: true; text: card.row.title; elide: Text.ElideRight; font.family: root.face(text); font.pixelSize: root.px(text, 34); color: root.p.hi }
                    Line { visible: card.row.line !== ""; text: card.row.line }
                    OpensLine { Layout.fillWidth: true; visible: card.row.id !== ""; row: card.row; verb: card.running ? "START" : "CONTINUE" }
                    Small { visible: card.row.old === true; Layout.topMargin: 3; font.pixelSize: 13; color: root.p.read; text: "It's been a while. Is this still the right next step?" }
                }
                Key { big: true; filled: !card.quiet; label: card.running && card.row.back ? "BACK TO IT" : "▶ CONTINUE"; onPressed: root.carryOn() }
                Key { visible: card.running; big: true; label: "STOP HERE"; onPressed: root.stopHere() }
            }
            RowLayout {
                visible: root.asking === ""; Layout.fillWidth: true; spacing: 8
                Key { visible: !card.running; label: card.row.line !== "" ? "CHANGE THE LINE" : "ADD A LINE"; onPressed: root.asking = "line" }
                Key { visible: !card.running; label: "FORGET THIS PLACE"; onPressed: root.setPlace(["forget", card.row.id], null, "Forgotten. “" + card.row.title + "” itself stays in your tasks.", true) }
                Key { label: "NOTE"; onPressed: root.action("open", card.row) }
                Item { Layout.fillWidth: true }
                Key { visible: root.nowHidden && root.dayer !== ""; label: root.viewData && root.viewData.state === "empty" ? "PLAN" : "CHANGE THE DAY"; onPressed: root.plan() }
            }
            ColumnLayout {
                visible: root.asking !== ""; Layout.fillWidth: true; spacing: 9
                Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: root.p.line }
                Small { font.pixelSize: 13; color: root.p.read; text: root.asking === "stop" ? "What comes first when you return? One line is enough, or none." : "Change your line, or leave it empty." }
                Rectangle {
                    Layout.fillWidth: true; implicitHeight: 34; radius: 2; color: root.p.surface; border.color: placeField.activeFocus ? root.p.hi : root.p.line
                    TextInput {
                        id: placeField
                        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 11; rightMargin: 11 }
                        clip: true; color: root.p.read; selectionColor: root.p.line; selectedTextColor: root.p.hi; font.family: root.mono; font.pixelSize: 13; maximumLength: 300; selectByMouse: true
                        Keys.onPressed: event => {
                            if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) root.saveLine(text);
                            else if (event.key === Qt.Key_Escape) { root.asking = ""; keys.forceActiveFocus() }
                            else return;
                            event.accepted = true;
                        }
                        Small { visible: placeField.text === ""; anchors.verticalCenter: parent.verticalCenter; text: "For example: check the date, then write the last sentence"; font.pixelSize: 13 }
                    }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onPressed: event => { placeField.forceActiveFocus(); event.accepted = false } }
                }
                RowLayout {
                    Layout.fillWidth: true; spacing: 8
                    Key { filled: true; label: root.asking === "stop" ? "SAVE MY PLACE" : "SAVE"; onPressed: root.saveLine(placeField.text) }
                    Key { visible: root.asking === "stop"; label: "IT'S FINISHED"; onPressed: root.finishTask() }
                    Item { Layout.fillWidth: true }
                    Key { label: "BACK"; onPressed: root.asking = "" }
                }
            }
        }
    }
    component Flag: Rectangle {
        property int n
        property bool mine
        implicitWidth: 20; implicitHeight: 17; color: mine ? root.p.hi : "transparent"; border.color: root.p.hi
        Text { anchors.centerIn: parent; text: parent.n; font.family: root.crt; font.pixelSize: 16; color: parent.mine ? root.p.bg : root.p.hi; textFormat: Text.PlainText }
    }
    component Kicker: RowLayout {
        property string label: ""
        property string side: ""
        Layout.fillWidth: true; spacing: 10
        Glow { text: parent.label; font.family: root.face(text); font.pixelSize: root.px(text, 22); font.letterSpacing: 2; color: root.p.hi }
        Rectangle { Layout.fillWidth: true; height: 1; color: root.p.border }
        Small { text: parent.side; visible: text !== "" }
    }
    // What START opens for a task. Pressing it opens the choice.
    component OpensLine: Small {
        property var row
        property string verb: "START"
        elide: Text.ElideRight; color: opensMouse.containsMouse ? root.p.hi : root.p.muted
        text: (root.learning && root.learning.id === row.id ? "▾ " : "▸ ") + (row.opens ? verb + " OPENS  " + row.opens : row.kit ? verb + " OPENS NOTHING" : "OPENS NOTHING YET. IT LEARNS WHAT YOU USE") + (row.kit && row.kit.workspace ? "  · ON WORKSPACE " + row.kit.workspace : "") + (row.kit && !row.kit.all && row.scope ? "  · ONLY FOR THIS TASK" : "")
        MouseArea { id: opensMouse; anchors.fill: parent; anchors.margins: -3; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { keys.forceActiveFocus(); if (root.learning && root.learning.id === parent.row.id) root.learning = null; else root.editOpens(parent.row) } }
    }
    // The choice itself, on home and in the card.
    component Opens: ColumnLayout {
        id: opens
        readonly property var asked: root.learning || ({options:[], keep:[], scope:null, all:false, adding:false, edit:false})
        signal leave()  // the text field was left; the keyboard goes back to where the choice is shown
        spacing: 9
        Flow {
            visible: opens.asked.options.length > 0 || !opens.asked.adding; Layout.fillWidth: true; spacing: 6
            Repeater { model: opens.asked.options; Key { required property var modelData; picked: opens.asked.keep.includes(modelData.key); label: (picked ? "■ " : "□ ") + modelData.label; onPressed: root.toggleOpen(modelData.key) } }
            Key { visible: !opens.asked.adding; label: "+ AN APP OR PAGE"; onPressed: root.addOpen() }
        }
        Rectangle {
            visible: opens.asked.adding; Layout.fillWidth: true; implicitHeight: 32; radius: 2; color: root.p.surface; border.color: addField.activeFocus ? root.p.hi : root.p.line
            TextInput {
                id: addField
                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 11; rightMargin: 11 }
                clip: true; color: root.p.read; selectionColor: root.p.line; selectedTextColor: root.p.hi; font.family: root.mono; font.pixelSize: 13; maximumLength: 2000; selectByMouse: true
                onVisibleChanged: if (visible) { text = ""; forceActiveFocus() }
                Component.onCompleted: if (visible) forceActiveFocus()
                Keys.onPressed: event => {
                    if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) { if (root.enterOpen(text)) opens.leave() }
                    else if (event.key === Qt.Key_Escape) { root.patchLearning({adding:false}); opens.leave() }
                    else return;
                    event.accepted = true;
                }
                Small { visible: addField.text === ""; anchors.verticalCenter: parent.verticalCenter; text: "An app's name, or a page's address"; font.pixelSize: 13 }
            }
            MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onPressed: event => { addField.forceActiveFocus(); event.accepted = false } }
        }
        Flow {
            visible: opens.asked.adding && addField.text.trim() !== ""; Layout.fillWidth: true; spacing: 6
            Repeater { model: opens.asked.adding ? root.appMatches(addField.text) : []; Key { required property var modelData; label: modelData.name; onPressed: { root.addApp(modelData); opens.leave() } } }
        }
        Flow {
            visible: !!opens.asked.scope; Layout.fillWidth: true; spacing: 6
            Small { height: 26; verticalAlignment: Text.AlignVCenter; text: "FOR" }
            Key { label: "EVERY " + root.shorter(opens.asked.scope || "", 24).toUpperCase() + " TASK"; picked: opens.asked.all; onPressed: root.patchLearning({all:true}) }
            Key { label: "ONLY THIS ONE"; picked: !opens.asked.all; onPressed: root.patchLearning({all:false}) }
        }
        Flow {
            Layout.fillWidth: true; spacing: 6
            Small { height: 26; verticalAlignment: Text.AlignVCenter; text: "ON" }
            Key { label: "A FRESH WORKSPACE"; picked: opens.asked.workspace === 0; onPressed: root.patchLearning({workspace:0}) }
            Repeater { model: 10; Key { required property int index; label: String(index + 1); picked: opens.asked.workspace === index + 1; onPressed: root.patchLearning({workspace:index + 1}) } }
        }
        Small { visible: root.learnSay !== ""; Layout.fillWidth: true; wrapMode: Text.Wrap; color: root.p.read; font.pixelSize: 13; text: root.learnSay }
        Row {
            spacing: 8
            Key { filled: true; label: opens.asked.keep.length === 0 && !opens.asked.workspace ? "OPEN NOTHING" : opens.asked.edit ? "SAVE" : "YES, NEXT TIME"; onPressed: root.saveOpens() }
            Key { label: opens.asked.edit ? "BACK" : "NOT NOW"; onPressed: root.dismissLearning() }
        }
    }
    component Flame: Item {
        implicitWidth: 20; implicitHeight: 20
        readonly property var shades: ({"4":"#6b3c0c", "5":"#a05a10", "6":"#d9821a", "7":"#ffb000", "8":"#ffdc8a"})
        Repeater { model: 25; Rectangle { required property int index; readonly property string shade: "..7...78...787.6787654445"[index]; visible: shade !== "."; x: index % 5 * 4; y: Math.floor(index / 5) * 4; width: 4; height: 4; color: parent.shades[shade] || "transparent" } }
    }
    component CardField: Rectangle {
        id: cardField
        property string hint: ""
        property alias text: cardInput.text
        signal entered()
        signal leave()
        implicitHeight: 32; radius: 2; color: root.p.surface; border.color: cardInput.activeFocus ? root.p.hi : root.p.line
        TextInput {
            id: cardInput
            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 11; rightMargin: 11 }
            clip: true; color: root.p.read; selectionColor: root.p.line; selectedTextColor: root.p.hi; font.family: root.mono; font.pixelSize: 13; maximumLength: 300; selectByMouse: true
            Component.onCompleted: { forceActiveFocus(); selectAll() }
            Keys.onPressed: event => {
                if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) cardField.entered();
                else if (event.key === Qt.Key_Escape) cardField.leave();
                else return;
                event.accepted = true;
            }
            Small { visible: cardInput.text === ""; width: parent.width; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; text: cardField.hint; font.pixelSize: 13 }
        }
        MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onPressed: event => { cardInput.forceActiveFocus(); event.accepted = false } }
    }
    // One part of the card. It exists only while it is shown, so its field starts fresh and takes the keyboard.
    component Part: Loader { property var when: []; active: when.includes(root.coach); visible: active; Layout.fillWidth: true }
    component Told: Text { Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText; font.family: root.mono; font.pixelSize: 13; color: root.p.read }
    component Loud: Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 4; elide: Text.ElideRight; font.family: root.face(text); font.pixelSize: root.px(text, 27); color: root.p.hi }
    component CoachCard: Rectangle {
        id: coachCard
        readonly property var task: root.onTask || ({title:"", line:"", since:"", id:""})
        implicitWidth: 396; implicitHeight: parts.implicitHeight + 28; radius: 4; color: root.p.bg; border.color: root.p.line
        Rectangle { width: 3; height: parent.height; color: root.p.hi }
        HoverHandler { onHoveredChanged: root.coachHovered = hovered }
        Component.onDestruction: root.coachHovered = false
        FocusScope {
            id: choice; focus: true; anchors.fill: parent
            Keys.onPressed: event => { if (root.learnKey(event)) event.accepted = true }
            ColumnLayout {
                id: parts; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14; leftMargin: 17 } spacing: 9
                RowLayout {
                    Layout.fillWidth: true; spacing: 9
                    Flame {}
                    Small { visible: root.coach !== "done"; Layout.fillWidth: true; wrapMode: Text.Wrap; text: root.coach === "learn" ? root.placeSay.toUpperCase() : root.coach === "reply" && root.step !== "" ? "A SMALLER STEP" : "SINCE " + coachCard.task.since }
                    Loud { visible: root.coach === "done"; font.pixelSize: root.px(text, 21); text: root.placeSay }
                    Key { visible: root.coach === "done" && root.placeUndo; label: "UNDO"; onPressed: root.setPlace(["undo-place"], null, "Undone.", false) }
                    Key { visible: !["learn", "done"].includes(root.coach); label: "–"; onPressed: root.showCoach("small") }
                }
                Loud { visible: ["full", "stop"].includes(root.coach); text: coachCard.task.title }
                Line { visible: root.coach === "full" && coachCard.task.line !== ""; text: coachCard.task.line }
                Told { visible: root.coach === "full" && root.coachNote !== ""; text: root.coachNote }
                Flow {
                    visible: root.coach === "full"; Layout.fillWidth: true; spacing: 8
                    Key { visible: root.onHyprland && root.taskMonitor === "" && !!root.onTask && root.onTask.back; filled: true; label: "BACK TO IT"; onPressed: root.carryOn() }
                    Key { label: "STOP HERE"; onPressed: root.showCoach("stop") }
                    Key { label: "FINISHED"; onPressed: root.finishTask() }
                    Key { visible: root.dayer !== ""; label: "I'M STUCK"; onPressed: { root.steps = []; root.showCoach("stuck") } }
                }
                Rectangle {
                    property real rest: 1
                    visible: root.coach === "full"; Layout.preferredWidth: parent.width * rest; implicitHeight: 2; color: root.p.line
                    NumberAnimation on rest { running: restTimer.running && !root.reducedMotion; from: 1; to: 0; duration: restTimer.interval }
                }
                Part { when: ["stop"]; sourceComponent: Component { ColumnLayout { spacing: 9
                    Told { text: "What comes first when you return? One line, or none." }
                    CardField { id: stopField; Layout.fillWidth: true; hint: "For example: begin with Saturday evening"; text: coachCard.task.line; onEntered: root.stopTask(text); onLeave: root.showCoach("full") }
                    Told { visible: root.placeSay !== ""; text: root.placeSay }
                    Row { spacing: 8; Key { filled: true; label: "SAVE MY PLACE"; onPressed: root.stopTask(stopField.text) } Key { label: "BACK"; onPressed: root.showCoach("full") } }
                } } }
                Part { when: ["stuck"]; sourceComponent: Component { ColumnLayout { spacing: 9
                    Loud { text: "What's in the way?" }
                    Flow { Layout.fillWidth: true; spacing: 6
                        Repeater { model: ["I don't know how to begin", "It's too big", "Something is missing"]; Key { required property string modelData; label: modelData; onPressed: root.askSmaller(modelData) } }
                        Key { label: "I'm tired"; onPressed: root.showCoach("tired") }
                    }
                    CardField { Layout.fillWidth: true; hint: "Or say it in your words"; onEntered: root.askSmaller(text); onLeave: root.showCoach("full") }
                    Small { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "ChatGPT gets the task's name and what you say here. Not your line, and not your apps." }
                } } }
                Part { when: ["tired"]; sourceComponent: Component { ColumnLayout { spacing: 9
                    Loud { text: "Then stop here." }
                    Told { text: "It will still be here tomorrow. Or do five minutes and stop after that." }
                    Row { spacing: 8; Key { filled: true; label: "STOP HERE"; onPressed: root.showCoach("stop") } Key { label: "FIVE MORE MINUTES"; onPressed: { fiveTimer.restart(); root.showCoach("full") } } }
                } } }
                Told { visible: root.coach === "thinking"; text: "The Council is looking for a smaller step…" }
                Part { when: ["reply"]; sourceComponent: Component { ColumnLayout { spacing: 9
                    Loud { text: root.step || root.stepSay }
                    Flow { Layout.fillWidth: true; spacing: 8
                        Key { visible: root.step !== ""; filled: true; label: "I'LL DO THAT"; onPressed: root.takeStep() }
                        Key { label: root.step !== "" ? "ANOTHER ONE" : "TRY AGAIN"; onPressed: root.askSmaller(root.stuckSaid) }
                        Key { label: "STOP HERE"; onPressed: root.showCoach("stop") }
                    }
                } } }
                Part { when: ["learn"]; sourceComponent: Component { ColumnLayout { spacing: 9
                    Component.onCompleted: choice.forceActiveFocus()
                    Loud { text: root.learnTitle }
                    Opens { Layout.fillWidth: true; onLeave: choice.forceActiveFocus() }
                    Small { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "You had them open here. I read their names just now, nothing else." }
                } } }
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
        Loader { id: quietCard; anchors.fill: parent; active: root.coachOn && !root.coachAsks && root.coach !== "small"; sourceComponent: Component { CoachCard {} } }
        Rectangle {
            id: pill
            visible: root.coach === "small"; implicitWidth: pillRow.implicitWidth + 21; implicitHeight: 34; radius: 3; color: root.p.bg; border.color: pillMouse.containsMouse ? root.p.hi : root.p.line
            Row {
                id: pillRow; x: 9; anchors.verticalCenter: parent.verticalCenter; spacing: 9
                Flame {}
                Glow { anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, 300); elide: Text.ElideRight; text: root.onTask ? root.onTask.title : ""; font.family: root.face(text); font.pixelSize: root.px(text, 18); color: root.p.hi }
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
        Loader { id: askingCard; anchors.fill: parent; focus: true; active: root.coachOn && root.coachAsks; sourceComponent: Component { CoachCard {} } }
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
                if (root.planning) { root.planViewKey(event); return }
                if (root.closing) { root.closeViewKey(event); return }
                if (root.planKey(event)) { event.accepted = true; return }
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
                else if (event.text === "e" && root.dayer !== "") root.openClose();
                else if (event.text === "g") root.action("open-goals", null);
                else if (event.text === "c" && root.catcher !== "") field.forceActiveFocus();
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
                    id: frame; anchors.fill: parent; anchors.margins: 10; radius: 4; color: root.p.bg; border.color: root.p.line
                    Repeater { model: Math.max(0, Math.floor(frame.height / 3)); Rectangle { required property int index; x: 1; y: index * 3; width: frame.width - 2; height: 1; color: "#000000"; opacity: 0.16 } }
                }
                MouseArea { anchors.fill: parent; onClicked: keys.forceActiveFocus() }
                Flickable {
                    id: scroller
                    anchors { left: parent.left; right: parent.right; top: parent.top; bottom: parent.bottom; leftMargin: 44; rightMargin: 44; topMargin: 42; bottomMargin: 34 }
                    contentHeight: root.page.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
                    ColumnLayout {
                        id: planBody; visible: root.planning; width: parent.width; spacing: 10
                        RowLayout {
                            Layout.fillWidth: true; spacing: 10
                            Glow { text: root.day ? "YOUR " + root.fromIso(root.day.day).toLocaleDateString(Qt.locale("en_GB"), "dddd").toUpperCase() : "READING…"; font.family: root.crt; font.pixelSize: 22; font.letterSpacing: 2; color: root.p.hi }
                            Rectangle { Layout.fillWidth: true; height: 1; color: root.p.border }
                            Key { label: "TODAY"; picked: !!root.day && !root.day.tomorrow; onPressed: root.openPlan(false) }
                            Key { label: "TOMORROW"; picked: !!root.day && root.day.tomorrow; onPressed: root.openPlan(true) }
                        }
                        Landscape {
                            Layout.fillWidth: true; mono: root.mono; crt: root.crt; editable: true
                            now: root.planNow; ahead: !root.day || root.day.tomorrow
                            readonly property var shownItems: root.planItems.map((i, k) => ({item:i, n:k + 1})).filter(e => e.item.at !== "")
                            flags: shownItems.map(e => ({at:root.minutesOf(e.item.at), dur:e.item.dur, n:e.n, mine:e.item.mine, picked:e.item.id === root.planPicked, past:!ahead && root.minutesOf(e.item.at) + (e.item.dur || 15) < root.planNow}))
                            onPick: index => { root.planPicked = shownItems[index].item.id; keys.forceActiveFocus() }
                            onMove: minutes => root.movePicked(minutes)
                        }
                        RowLayout {
                            Layout.fillWidth: true; spacing: 6
                            Small { text: "TIME YOU HAVE" }
                            Repeater { model: [["1h", 60], ["2h", 120], ["4h", 240], ["ALL DAY", 0]]; Key { required property var modelData; label: modelData[0]; picked: root.planHave === modelData[1]; onPressed: root.planHave = modelData[1] } }
                            Item { Layout.fillWidth: true }
                            Small {
                                readonly property int unknown: root.planItems.filter(i => !i.dur).length
                                color: root.planOver ? root.p.glow : root.p.muted
                                text: root.lengthOf(root.planTotal) + " planned" + (unknown ? " + " + unknown + " without a length" : "") + (root.planOver ? " · " + root.lengthOf(root.planTotal - root.planHave) + " too much" : root.planHave ? " · fits" : "")
                            }
                        }
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 0
                            Repeater {
                                model: root.planItems
                                Rectangle {
                                    id: planRow; required property var modelData; required property int index
                                    onPickedChanged: if (picked) root.reveal(planRow)
                                    readonly property bool picked: root.planPicked === modelData.id
                                    Layout.fillWidth: true; implicitHeight: planColumn.implicitHeight + 14; color: picked || planHover.hovered ? root.p.selected : "transparent"
                                    HoverHandler { id: planHover }
                                    MouseArea { anchors.fill: parent; onClicked: { root.planPicked = planRow.modelData.id; keys.forceActiveFocus() } }
                                    Rectangle { visible: planRow.index > 0; width: parent.width; height: 1; color: root.p.border }
                                    ColumnLayout {
                                        id: planColumn; anchors { left: parent.left; right: parent.right; top: parent.top; topMargin: 7; leftMargin: 10; rightMargin: 10 } spacing: 4
                                        RowLayout {
                                            Layout.fillWidth: true; spacing: 10
                                            Small { Layout.preferredWidth: 46; text: planRow.modelData.at || "—"; font.pixelSize: 13; color: root.p.read }
                                            Flag { n: planRow.index + 1; mine: planRow.modelData.mine }
                                            Glow { Layout.fillWidth: true; text: planRow.modelData.title; elide: Text.ElideRight; font.family: root.face(text); font.pixelSize: root.px(text, 23); color: root.p.hi }
                                            Small { text: (planRow.modelData.dur ? root.lengthOf(planRow.modelData.dur) : "how long?") + " · " + (planRow.modelData.fixed ? "repeats" : planRow.modelData.mine ? "yours" : "suggested") }
                                            Key { visible: !planRow.modelData.fixed && (planRow.picked || root.planOver); label: !planRow.modelData.mine ? "LEAVE OUT" : root.day && root.day.tomorrow ? "NOT TOMORROW" : "NOT TODAY"; onPressed: root.dropItem(planRow.modelData) }
                                        }
                                        Text { visible: text !== ""; Layout.leftMargin: 86; Layout.fillWidth: true; wrapMode: Text.Wrap; textFormat: Text.PlainText; text: planRow.modelData.why; font.family: root.mono; font.pixelSize: 12; color: root.p.read }
                                        RowLayout {
                                            visible: planRow.picked && !planRow.modelData.fixed; Layout.leftMargin: 86; spacing: 5
                                            Key { label: "◂ EARLIER"; onPressed: root.shiftPicked(-15) }
                                            Key { label: "LATER ▸"; onPressed: root.shiftPicked(15) }
                                            Key { label: "NO TIME"; picked: planRow.modelData.at === ""; onPressed: root.changePicked({at:""}) }
                                            Small { text: " takes" }
                                            Repeater { model: [5, 15, 30, 60, 90]; Key { required property int modelData; label: root.lengthOf(modelData); picked: planRow.modelData.dur === modelData; onPressed: root.changePicked({dur:modelData}) } }
                                        }
                                    }
                                }
                            }
                            Glow { visible: !!root.day && root.planItems.length === 0; Layout.topMargin: 6; text: root.planBusy === "drafting" ? "Nothing here yet." : "An open day. That's allowed."; font.family: root.crt; font.pixelSize: 25 }
                        }
                        ColumnLayout {
                            visible: root.planAdding; Layout.fillWidth: true; spacing: 2
                            Kicker { label: "ADD"; side: "loose ends and caught plans" }
                            Repeater {
                                model: root.planLoose.slice(0, 10)
                                Rectangle {
                                    id: addRow; required property var modelData; Layout.fillWidth: true; implicitHeight: 32; color: addMouse.containsMouse ? root.p.selected : "transparent"
                                    RowLayout { anchors { fill: parent; leftMargin: 10; rightMargin: 10 } spacing: 10
                                        Rectangle { implicitWidth: 40; implicitHeight: 20; color: "transparent"; border.color: root.p.control; Small { anchors.centerIn: parent; text: addRow.modelData.dur ? root.lengthOf(addRow.modelData.dur) : "?" } }
                                        Glow { Layout.fillWidth: true; text: addRow.modelData.title; elide: Text.ElideRight; font.family: root.face(text); font.pixelSize: root.px(text, 21) }
                                        Small { text: addRow.modelData.id.startsWith("caught:") ? "caught" : addRow.modelData.since ? "from " + addRow.modelData.since : addRow.modelData.project || "" }
                                    }
                                    MouseArea { id: addMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { keys.forceActiveFocus(); root.addItem(addRow.modelData) } }
                                }
                            }
                            Small { visible: root.planLoose.length === 0; text: "No loose ends." }
                            Small { visible: root.planLoose.length > 10; Layout.leftMargin: 10; text: (root.planLoose.length - 10) + " more in TaskNotes" }
                        }
                        Text {
                            Layout.fillWidth: true; Layout.topMargin: 4; wrapMode: Text.Wrap; textFormat: Text.PlainText; font.family: root.mono; font.pixelSize: 13; color: root.p.read
                            text: ({reading:"Reading your tasks…", drafting:"The Council is drafting. You can already change your own things.", keeping:"Keeping this day…"})[root.planBusy] || root.planSay
                            opacity: root.planBusy !== "" ? 0.7 : 1
                        }
                        Key { visible: root.planFailed; label: "RETRY"; onPressed: root.openPlan(root.lateNow()) }
                        ColumnLayout {
                            visible: root.planGoal !== null; Layout.fillWidth: true; spacing: 6
                            Small { Layout.fillWidth: true; wrapMode: Text.Wrap; color: root.p.read; text: root.planGoal ? "Which project belongs to your goal “" + root.planGoal.name + "”?" : "" }
                            Flow {
                                Layout.fillWidth: true; spacing: 6
                                Repeater { model: root.planGoal ? root.day.projects : []; Key { required property string modelData; label: modelData; onPressed: root.linkGoal(root.planGoal.name, [modelData]) } }
                                Key { label: "NO PROJECT YET"; onPressed: root.linkGoal(root.planGoal.name, []) }
                                Key { label: "NOT A GOAL"; onPressed: root.linkGoal(root.planGoal.name, null) }
                            }
                        }
                        Rectangle {
                            Layout.fillWidth: true; implicitHeight: 34; radius: 2; color: root.p.surface; border.color: wordsField.activeFocus ? root.p.hi : root.p.line
                            TextInput {
                                id: wordsField
                                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 11; rightMargin: 11 }
                                clip: true; color: root.p.read; selectionColor: root.p.line; selectedTextColor: root.p.hi; font.family: root.mono; font.pixelSize: 13; maximumLength: 500
                                Keys.onPressed: event => {
                                    if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) { if (text.trim() !== "" && root.planBusy === "" && root.day) { root.draft(text.trim()); text = "" } }
                                    else if (event.key === Qt.Key_Escape) keys.forceActiveFocus();
                                    else return;
                                    event.accepted = true;
                                }
                                Small { visible: wordsField.text === ""; anchors.verticalCenter: parent.verticalCenter; text: "What's different this day? Say it in your words"; font.pixelSize: 13 }
                            }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onPressed: event => { wordsField.forceActiveFocus(); event.accepted = false } }
                        }
                        Row { spacing: 6; opacity: root.planBusy === "" && root.day ? 1 : 0.4; Repeater { model: ["less", "only the evening", "I'm tired", "something else"]; Key { required property string modelData; label: modelData; onPressed: root.draft(modelData) } } }
                        RowLayout {
                            Layout.fillWidth: true; Layout.topMargin: 6; spacing: 8
                            Key { big: true; filled: true; label: "KEEP THIS DAY"; onPressed: root.keepDay() }
                            Item { Layout.fillWidth: true }
                            Key { label: root.planAdding ? "CLOSE" : "+ ADD SOMETHING"; onPressed: root.planAdding = !root.planAdding }
                            Key { visible: root.planItems.some(i => !i.mine); label: "CLEAR SUGGESTIONS"; onPressed: root.clearSuggestions() }
                        }
                    }
                    ColumnLayout {
                        id: closeBody; visible: root.closing; width: parent.width; spacing: 10
                        Kicker {
                            readonly property int finished: root.closeItems.filter(i => i.done || i.choice === "done").length
                            label: root.evening ? "CLOSE " + root.dayName(root.evening.day).toUpperCase() : "READING…"; side: finished ? finished + " done" : ""
                        }
                        Landscape {
                            Layout.fillWidth: true; Layout.topMargin: -4; mono: root.mono; crt: root.crt; rows: 46; now: root.closeNow
                            // A flag is filled once its task is done.
                            flags: root.closeItems.map((i, k) => ({at:root.minutesOf(i.at), dur:i.dur, n:k + 1, mine:i.done || i.choice === "done", picked:i.id === root.closePicked, past:["tomorrow", "let go"].includes(i.choice)})).filter(f => f.at >= 0)
                        }
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 0
                            Repeater {
                                id: closeRows
                                model: root.closeItems
                                Rectangle {
                                    id: closeRow; required property var modelData; required property int index
                                    readonly property bool open: !modelData.done && !modelData.fixed
                                    readonly property bool finished: modelData.done || modelData.choice === "done"
                                    readonly property bool leaving: ["tomorrow", "let go"].includes(modelData.choice)
                                    readonly property bool picked: root.closePicked === modelData.id
                                    onPickedChanged: if (picked) root.reveal(closeRow)
                                    readonly property bool writing: open && modelData.choice === "tomorrow"
                                    function write() { closeLine.forceActiveFocus(); closeLine.selectAll() }
                                    Layout.fillWidth: true; implicitHeight: !open ? 34 : writing ? 82 : modelData.choice === "" && modelData.line !== "" ? 56 : 42; color: open && (picked || closeHover.hovered) ? root.p.selected : "transparent"
                                    HoverHandler { id: closeHover }
                                    MouseArea { anchors.fill: parent; enabled: closeRow.open; onClicked: { root.closePicked = closeRow.modelData.id; keys.forceActiveFocus() } }
                                    Rectangle { visible: closeRow.index > 0; width: parent.width; height: 1; color: root.p.border }
                                    RowLayout { x: 10; width: parent.width - 20; height: closeRow.open ? 42 : 34; spacing: 10
                                        Small { Layout.preferredWidth: 46; text: closeRow.modelData.at || "—"; font.pixelSize: 13; color: closeRow.finished ? root.p.muted : root.p.read }
                                        Flag { n: closeRow.index + 1; mine: closeRow.finished; opacity: closeRow.leaving || closeRow.modelData.done ? 0.4 : 1 }
                                        Glow { Layout.fillWidth: true; text: closeRow.modelData.title; elide: Text.ElideRight; font.family: root.face(text); font.pixelSize: root.px(text, 23); font.strikeout: closeRow.modelData.done; color: closeRow.modelData.done || closeRow.leaving ? root.p.faint : closeRow.finished ? root.p.hi : root.p.text; glowing: closeRow.modelData.choice === "done" }
                                        Small { visible: !closeRow.open; text: closeRow.modelData.done ? "done" : closeRow.modelData.id.startsWith("note:") ? "time block" : "repeats, tick it in TaskNotes" }
                                        Repeater {
                                            model: closeRow.open ? [["DONE", "done"], [root.evening && root.evening.after_midnight ? root.dayName(root.evening.next).toUpperCase() : "TOMORROW", "tomorrow"], ["LET GO", "let go"]] : []
                                            Key { required property var modelData; label: modelData[0]; picked: closeRow.modelData.choice === modelData[1]; onPressed: root.choose(closeRow.modelData.id, modelData[1]) }
                                        }
                                    }
                                    Small { visible: closeRow.open && !closeRow.writing && closeRow.modelData.choice === "" && closeRow.modelData.line !== ""; x: 96; y: 35; width: parent.width - 106; elide: Text.ElideRight; text: "↳ " + closeRow.modelData.line; color: root.p.read }
                                    Rectangle {
                                        visible: closeRow.writing; x: 96; y: 42; width: parent.width - 106; height: 32; radius: 2; color: root.p.surface; border.color: closeLine.activeFocus ? root.p.hi : root.p.line
                                        TextInput {
                                            id: closeLine
                                            anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 11; rightMargin: 11 }
                                            clip: true; color: root.p.read; selectionColor: root.p.line; selectedTextColor: root.p.hi; font.family: root.mono; font.pixelSize: 13; maximumLength: 300; selectByMouse: true
                                            Component.onCompleted: text = root.closeLines[closeRow.modelData.id] ?? closeRow.modelData.line
                                            // Kept outside closeItems: a new list would rebuild this row while the user types.
                                            onTextEdited: root.closeLines[closeRow.modelData.id] = text
                                            Keys.onPressed: event => { if ([Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape].includes(event.key)) { keys.forceActiveFocus(); event.accepted = true } }
                                            Small { visible: closeLine.text === ""; anchors.verticalCenter: parent.verticalCenter; text: "Where will you pick it up? One line, or nothing"; font.pixelSize: 13 }
                                        }
                                        MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onPressed: event => { root.closePicked = closeRow.modelData.id; closeLine.forceActiveFocus(); event.accepted = false } }
                                    }
                                }
                            }
                        }
                        ColumnLayout {
                            visible: root.closeAdding; Layout.fillWidth: true; spacing: 2
                            Kicker { label: "ALSO DONE?"; side: "your loose ends" }
                            Repeater {
                                model: root.closeLoose.slice(0, 10)
                                Rectangle {
                                    id: alsoRow; required property var modelData; Layout.fillWidth: true; implicitHeight: 32; color: alsoMouse.containsMouse ? root.p.selected : "transparent"
                                    RowLayout { anchors { fill: parent; leftMargin: 10; rightMargin: 10 } spacing: 10
                                        Rectangle { implicitWidth: 13; implicitHeight: 13; color: "transparent"; border.color: alsoMouse.containsMouse ? root.p.hi : root.p.control }
                                        Glow { Layout.fillWidth: true; text: alsoRow.modelData.title; elide: Text.ElideRight; font.family: root.face(text); font.pixelSize: root.px(text, 21) }
                                        Small { text: alsoRow.modelData.since ? "from " + alsoRow.modelData.since : alsoRow.modelData.project || "" }
                                    }
                                    MouseArea { id: alsoMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { keys.forceActiveFocus(); root.addFinished(alsoRow.modelData) } }
                                }
                            }
                            Small { visible: root.closeLoose.length === 0; text: "No loose ends." }
                            Small { visible: root.closeLoose.length > 10; Layout.leftMargin: 10; text: (root.closeLoose.length - 10) + " more in TaskNotes" }
                        }
                        Text {
                            Layout.fillWidth: true; Layout.topMargin: 4; wrapMode: Text.Wrap; textFormat: Text.PlainText; font.family: root.mono; font.pixelSize: 13; color: root.p.read
                            text: ({reading:"Reading your day…", closing:"Closing the day…"})[root.closeBusy] || root.closeSay
                        }
                        Key { visible: root.closeFailed; label: "RETRY"; onPressed: root.openClose() }
                        RowLayout {
                            visible: !root.closeFailed; Layout.fillWidth: true; Layout.topMargin: 6; spacing: 8
                            Key { big: true; filled: true; label: "CLOSE THE DAY"; onPressed: root.closeDay() }
                            Item { Layout.fillWidth: true }
                            Key { visible: root.closeAdding || root.closeLoose.length > 0; label: root.closeAdding ? "HIDE LOOSE ENDS" : "+ SOMETHING ELSE I DID"; onPressed: root.closeAdding = !root.closeAdding }
                        }
                    }
                    ColumnLayout {
                        id: body; visible: !root.planning && !root.closing; width: parent.width; spacing: 15
                        Kicker {
                            readonly property int ahead: root.viewData ? root.viewData.today.rows.reduce((n, r) => n + (r.status !== "done" && (r.time === "—" || root.minutesOf(r.time) + (r.estimate || 0) > root.homeNow) ? r.estimate || 0 : 0), 0) : 0
                            label: root.reading ? "READING…" : "TODAY"
                            side: root.viewData && root.viewData.state === "incomplete" ? "MAY BE INCOMPLETE" : ahead ? root.lengthOf(ahead) + " still planned" : ""
                        }
                        Landscape {
                            Layout.fillWidth: true; Layout.topMargin: -6; Layout.bottomMargin: -8; mono: root.mono; crt: root.crt; rows: 46; now: root.homeNow
                            fire: !root.placeTask ? -1 : root.placeTask.at ? root.minutesOf(root.placeTask.at) : root.homeNow - 20
                            flags: !root.viewData ? [] : root.viewData.today.rows.map((r, k) => ({at:root.minutesOf(r.time === "—" ? "" : r.time), dur:r.estimate, n:k + 1, mine:true, picked:false, past:r.status === "done" || root.minutesOf(r.time) + (r.estimate || 15) < root.homeNow})).filter(f => f.at >= 0)
                        }
                        Loader { active: root.placeTop; visible: active; Layout.fillWidth: true; sourceComponent: Component { PlaceCard {} } }
                        Rectangle {
                            visible: !root.nowHidden
                            Layout.fillWidth: true; implicitHeight: nowContents.implicitHeight + 28; color: root.p.selected; border.color: root.p.line; radius: 2
                            Rectangle { width: 3; height: parent.height; color: root.p.hi }
                            ColumnLayout {
                                id: nowContents; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14; leftMargin: 23 } spacing: 8
                                RowLayout {
                                    visible: root.crashed || (root.viewData && root.viewData.state === "incomplete")
                                    Layout.fillWidth: true
                                    Glow { Layout.fillWidth: true; text: root.crashed ? "Perseverance couldn't start its engine." : (root.viewData && root.viewData.message ? root.viewData.message : ""); font.family: root.face(text); font.pixelSize: root.px(text, 28); color: root.p.hi; wrapMode: Text.Wrap }
                                    Key { label: "RETRY"; onPressed: root.refresh() }
                                }
                                ColumnLayout {
                                    visible: root.problems !== null; Layout.fillWidth: true
                                    Glow { text: "STARTED, WITH PROBLEMS"; font.family: root.face(text); font.pixelSize: root.px(text, 28); color: root.p.hi }
                                    Repeater { model: root.problems ? root.problems.failed : []; Small { required property var modelData; text: "Couldn't open " + modelData.label } }
                                    Small { visible: root.problems && root.problems.workspace_failed; text: "Couldn't switch the workspace; opened here instead." }
                                    RowLayout { Key { visible: root.problems && root.problems.failed.length > 0; label: "RETRY"; onPressed: root.action("retry", {id:root.problemId}, root.problems.failed.map(x => x.index)) } Key { label: "CLOSE"; onPressed: root.hidePanel() } }
                                }
                                Glow { visible: !root.crashed && !root.problems && root.viewData && root.viewData.state === "choose"; text: "Two things are scheduled now"; font.family: root.face(text); font.pixelSize: root.px(text, 25); color: root.p.hi }
                                Repeater {
                                    model: !root.crashed && !root.problems && root.viewData ? root.viewData.now : []
                                    RowLayout {
                                        id: nowRow; required property var modelData; required property int index; Layout.fillWidth: true; opacity: root.reading ? 0.5 : 1
                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            Glow { Layout.fillWidth: true; text: nowRow.modelData.title; elide: Text.ElideRight; font.family: root.face(text); font.pixelSize: root.px(text, 34); color: root.p.hi }
                                            Small { text: [nowRow.modelData.when, nowRow.modelData.project, nowRow.modelData.estimate !== null ? nowRow.modelData.estimate + " MIN" : null, nowRow.modelData.finished ? "FINISHED" : null].filter(x => x).join(" · ") }
                                            OpensLine { Layout.fillWidth: true; visible: nowRow.modelData.action === "start" && !nowRow.modelData.finished; row: nowRow.modelData }
                                        }
                                        Key { visible: !nowRow.modelData.finished; big: true; filled: root.isSelected("now", nowRow.modelData.id) && (root.viewData.state !== "choose" || root.choosePicked); label: nowRow.modelData.action === "start" ? "▶ START" : "OPEN"; onPressed: { root.select("now", nowRow.index); root.activate(false) } }
                                        Key { visible: nowRow.modelData.action === "start"; label: "NOTE"; onPressed: { root.select("now", nowRow.index); root.activate(true) } }
                                        Key { visible: nowRow.index === 0 && root.dayer !== ""; label: "CHANGE THE DAY"; onPressed: root.plan() }
                                    }
                                }
                                RowLayout {
                                    readonly property bool closed: !!root.viewData && root.viewData.closed === true
                                    visible: !root.crashed && !root.problems && root.viewData && root.viewData.state === "empty"
                                    Glow { Layout.fillWidth: true; text: parent.closed ? "That's it for today" : "Nothing scheduled today"; font.family: root.face(text); font.pixelSize: root.px(text, 30); color: root.p.hi }
                                    Key { visible: !parent.closed && !!root.viewData && root.viewData.loose.rows.some(r => root.fit === 0 || (r.estimate !== null && r.estimate <= root.fit)); label: "START A LOOSE END"; onPressed: { let row = root.viewData.loose.rows.find(r => root.fit === 0 || (r.estimate !== null && r.estimate <= root.fit)); root.action("start", row) } }
                                    Key { visible: !parent.closed; label: "PLAN"; onPressed: root.plan() }
                                }
                            }
                        }
                        Loader { active: root.placeBelow; visible: active; Layout.fillWidth: true; sourceComponent: Component { PlaceCard { quiet: true } } }
                        RowLayout {
                            visible: root.placeSay !== ""; Layout.fillWidth: true
                            Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: root.placeSay; font.family: root.face(text); font.pixelSize: root.px(text, 22); color: root.p.hi }
                            Key { visible: root.placeUndo; label: "UNDO"; onPressed: root.setPlace(["undo-place"], null, "Undone.", false) }
                        }
                        // What START should open: asked once after a stop, or changed by hand (change 0024).
                        Loader {
                            id: choiceBox
                            active: root.shown && root.learning !== null; visible: active; Layout.fillWidth: true
                            onLoaded: root.reveal(choiceBox)  // it may have been asked for from a row further down
                            sourceComponent: Component {
                                Rectangle {
                                    implicitHeight: asked.implicitHeight + 28; radius: 2; color: "transparent"; border.color: root.p.line
                                    ColumnLayout {
                                        id: asked; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 14; leftMargin: 23 } spacing: 9
                                        Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: root.learnTitle; font.family: root.face(text); font.pixelSize: root.px(text, 26); color: root.p.hi }
                                        Opens { Layout.fillWidth: true; onLeave: keys.forceActiveFocus() }
                                    }
                                }
                            }
                        }
                        RowLayout {
                            visible: root.kept !== ""; Layout.fillWidth: true
                            ColumnLayout {
                                Layout.fillWidth: true; spacing: 4
                                Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: root.kept; font.family: root.face(text); font.pixelSize: root.px(text, 22); color: root.p.hi }
                                Line { visible: root.keptLine !== ""; text: root.keptLine }
                            }
                            Key { visible: root.keptNext; label: root.evening && root.evening.after_midnight ? "PLAN " + root.dayName(root.evening.next).toUpperCase() : "PLAN TOMORROW"; onPressed: root.planNext() }
                            Key { visible: root.keptUndo; label: "UNDO"; onPressed: root.undoDay() }
                        }
                        RowLayout {
                            visible: root.isEvening && root.kept === ""; Layout.fillWidth: true
                            Glow { Layout.fillWidth: true; text: "How did the day go?"; font.family: root.face(text); font.pixelSize: root.px(text, 22) }
                            Key { label: "CLOSE THE DAY"; onPressed: root.openClose() }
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
                                    color: root.isSelected("today", modelData.id) || todayHover.hovered ? root.p.selected : "transparent"
                                    HoverHandler { id: todayHover; enabled: todayRow.modelData.status !== "done" }
                                    MouseArea { anchors.fill: parent; enabled: todayRow.modelData.status !== "done"; onClicked: { root.selectToday(todayRow.index); root.activate(false) } }
                                    RowLayout { x: 10; width: parent.width - 20; height: 32; spacing: 10
                                        Small { Layout.preferredWidth: 46; text: todayRow.modelData.time; font.pixelSize: 13; color: todayRow.over ? root.p.muted : root.p.read }
                                        Flag { n: todayRow.index + 1; mine: true; opacity: todayRow.over ? 0.4 : 1 }
                                        Glow { Layout.fillWidth: true; text: todayRow.modelData.title; elide: Text.ElideRight; font.family: root.face(text); font.pixelSize: root.px(text, 23); font.strikeout: todayRow.modelData.status === "done"; color: todayRow.over ? root.p.faint : todayRow.modelData.status === "current" ? root.p.hi : root.p.text; glowing: !todayRow.over }
                                        Key { visible: todayHover.hovered && todayRow.modelData.action === "start"; label: "NOTE"; onPressed: { root.selectToday(todayRow.index); root.activate(true) } }
                                        Key { visible: todayHover.hovered && todayRow.modelData.action === "start"; label: "OPENS…"; onPressed: root.editOpens(todayRow.modelData) }
                                        Small { text: todayRow.modelData.status === "done" ? "done" : todayRow.modelData.finished ? "finished" : todayRow.modelData.estimate ? root.lengthOf(todayRow.modelData.estimate) : "" }
                                    }
                                    Small { visible: todayRow.line !== ""; x: 96; y: 29; width: parent.width - 106; elide: Text.ElideRight; text: "↳ " + todayRow.line; color: root.p.read }
                                }
                            }
                            Small { visible: root.viewData && root.viewData.today.more > 0; Layout.leftMargin: 10; text: root.viewData ? root.viewData.today.more + " more in TaskNotes" : "" }
                        }
                        ColumnLayout {
                            visible: root.catcher !== ""; Layout.fillWidth: true; spacing: 4
                            Kicker {
                                readonly property int ready: root.caught ? root.caught.rows.filter(r => r.state === "ready").length : 0
                                readonly property int waiting: root.caught ? root.caught.rows.filter(r => r.state === "waiting").length : 0
                                readonly property int plans: root.caught ? root.caught.rows.filter(r => r.state === "plan").length : 0
                                label: "CAUGHT"
                                side: [plans ? plans + (plans === 1 ? " plan to check" : " plans to check") : "", ready ? ready + (ready === 1 ? " answer ready" : " answers ready") : "", waiting ? waiting + " on the way" : ""].filter(x => x).join(" · ")
                            }
                            RowLayout {
                                Layout.fillWidth: true; Layout.topMargin: 4; Layout.bottomMargin: 2; spacing: 8
                                Rectangle {
                                    Layout.fillWidth: true; implicitHeight: 32; radius: 2; color: root.p.surface; border.color: field.activeFocus ? root.p.hi : root.p.line
                                    TextInput {
                                        id: field
                                        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 11; rightMargin: 11 }
                                        clip: true; color: root.p.read; selectionColor: root.p.line; selectedTextColor: root.p.hi; font.family: root.mono; font.pixelSize: 13; maximumLength: 8000
                                        Keys.onPressed: event => {
                                            // Handled here because TextInput passes Enter on, which would also open the selected row.
                                            if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) root.addCaught(text);
                                            // Esc or Down leaves the field and keeps the text; Esc again closes the panel.
                                            else if (event.key === Qt.Key_Escape || event.key === Qt.Key_Down) keys.forceActiveFocus();
                                            else return;
                                            event.accepted = true;
                                        }
                                        Small { visible: field.text === ""; anchors.verticalCenter: parent.verticalCenter; text: "What crossed your mind?"; font.pixelSize: 13 }
                                    }
                                    MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onPressed: event => { field.forceActiveFocus(); event.accepted = false } }
                                }
                                Item {
                                    implicitWidth: privateRow.implicitWidth; implicitHeight: 32
                                    Row {
                                        id: privateRow; anchors.verticalCenter: parent.verticalCenter; spacing: 7
                                        Rectangle { width: 13; height: 13; anchors.verticalCenter: parent.verticalCenter; color: "transparent"; border.color: root.p.control; Rectangle { visible: root.keepPrivate; anchors.fill: parent; anchors.margins: 3; color: root.p.hi } }
                                        Small { text: "private"; color: root.keepPrivate ? root.p.hi : root.p.muted }
                                    }
                                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.keepPrivate = !root.keepPrivate }
                                }
                                Key { implicitHeight: 32; label: "CATCH"; onPressed: root.addCaught(field.text) }
                            }
                            Small { visible: !!root.caught && !!root.caught.problem; text: root.caught && root.caught.problem ? root.caught.problem : ""; color: root.p.read; Layout.leftMargin: 10 }
                            Repeater {
                                model: root.caughtRows
                                Rectangle {
                                    id: thought; required property var modelData; required property int index
                                    readonly property bool picked: !!root.isSelected("caught", modelData.id)
                                    onPickedChanged: if (picked) root.reveal(thought)
                                    readonly property bool open: root.caughtOpen === modelData.id
                                    readonly property bool fresh: modelData.state === "ready" || modelData.state === "plan"
                                    readonly property bool choosing: root.choosing(modelData)
                                    readonly property bool planned: modelData.state === "adding" || modelData.state === "added"
                                    Layout.fillWidth: true; implicitHeight: thoughtColumn.implicitHeight
                                    color: open || thoughtHover.hovered || root.isSelected("caught", modelData.id) ? root.p.selected : "transparent"
                                    HoverHandler { id: thoughtHover }
                                    Column {
                                        id: thoughtColumn; width: parent.width
                                        Item {
                                            width: parent.width; height: thought.open ? Math.max(34, title.implicitHeight + 10) : 34
                                            Rectangle { id: dot; x: 10; y: 13; width: 9; height: 9; color: thought.fresh ? root.p.hi : "transparent"; border.color: thought.fresh ? root.p.hi : root.p.control }
                                            Glow {
                                                id: title; anchors { left: dot.right; leftMargin: 12; right: status.left; rightMargin: 14; top: parent.top; topMargin: 5 }
                                                text: thought.open ? thought.modelData.text : thought.modelData.text.replace(/\s+/g, " ")
                                                wrapMode: thought.open ? Text.Wrap : Text.NoWrap; elide: thought.open ? Text.ElideNone : Text.ElideRight
                                                font.family: root.face(text); font.pixelSize: root.px(text, 22); color: thought.fresh ? root.p.hi : root.p.text; glowing: thought.fresh
                                            }
                                            Small {
                                                id: status; anchors { right: parent.right; rightMargin: 10; top: parent.top; topMargin: 10 }
                                                text: ({plan: "a plan? · " + (thought.modelData.plan ? root.shortWhen(thought.modelData.plan.day) : ""), adding: "being added to your plan", added: "in your plan · " + (thought.modelData.task ? root.shortWhen(thought.modelData.task.scheduled) : ""), ready: thought.modelData.from + " · " + thought.modelData.when, waiting: "the Council is looking into it", failed: "no answer came", read: thought.modelData.when, private: thought.modelData.when + " · private, never sent"})[thought.modelData.state]
                                            }
                                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { keys.forceActiveFocus(); root.openCaught(thought.modelData) } }
                                        }
                                        Column {
                                            visible: thought.open; x: 31; width: parent.width - 45; spacing: 8; bottomPadding: 14
                                            Loader { active: thought.open && thought.choosing; visible: active; width: parent.width; sourceComponent: Component { PlanCard { row: thought.modelData } } }
                                            Glow { visible: !!thought.modelData.task; text: thought.modelData.task ? root.longWhen(thought.modelData.task.scheduled) : ""; font.family: root.face(text); font.pixelSize: root.px(text, 26); color: root.p.hi }
                                            Glow { visible: thought.modelData.lead !== "" && !thought.choosing && !thought.planned; width: parent.width; wrapMode: Text.Wrap; text: thought.modelData.lead; font.family: root.face(text); font.pixelSize: root.px(text, 26); color: root.p.hi }
                                            Text {
                                                width: Math.min(parent.width, 640); wrapMode: Text.Wrap; textFormat: Text.PlainText; font.family: root.mono; font.pixelSize: 13; lineHeight: 1.35; color: root.p.read; visible: text !== "" && !thought.choosing
                                                text: ({waiting: "Not answered yet.", failed: "The Council couldn't answer this one. Your thought is safe.", private: "Private. No model has seen this.", adding: "Being added to your plan.", added: thought.modelData.task ? "Task: " + thought.modelData.task.title : ""})[thought.modelData.state] || thought.modelData.why
                                            }
                                            Row {
                                                spacing: 8; topPadding: 4
                                                Key { visible: ["ready", "read", "added"].includes(thought.modelData.state) && !thought.choosing; label: "GOT IT"; onPressed: root.openCaught(thought.modelData) }
                                                Key { visible: !!thought.modelData.plan && ["ready", "read"].includes(thought.modelData.state) && !thought.choosing; label: "ADD TO PLAN"; onPressed: { root.draftPlan(thought.modelData); root.planFor = thought.modelData.id } }
                                                Key { visible: !!thought.modelData.task && thought.modelData.task.uri !== ""; label: "OPEN TASK"; onPressed: { Qt.openUrlExternally(thought.modelData.task.uri); root.hidePanel() } }
                                                Key { visible: thought.choosing; filled: true; label: thought.modelData.clash ? "ADD WITH ITS DATE" : "ADD TO PLAN"; onPressed: root.addPlan(thought.modelData) }
                                                Key { visible: thought.choosing; label: "JUST A THOUGHT"; onPressed: { root.planFor = ""; root.catchAction(["thought", thought.modelData.id]) } }
                                                Key { visible: thought.modelData.state === "failed"; label: "TRY AGAIN"; onPressed: root.catchAction(["retry", thought.modelData.id]) }
                                                Key { label: root.deleting === thought.modelData.id ? "DELETE ON BOTH?" : "DELETE"; onPressed: root.deleteCaught(thought.modelData) }
                                            }
                                        }
                                    }
                                }
                            }
                            Small {
                                readonly property int folded: !root.caught ? 0 : root.caught.earlier_total - (root.earlierShown ? 0 : root.caught.earlier.filter(r => r.id === root.caughtOpen).length)
                                visible: folded > 0; Layout.leftMargin: 10; Layout.topMargin: 2
                                text: root.earlierShown ? "hide earlier ▴" : folded + " earlier ▸"
                                MouseArea { anchors.fill: parent; anchors.margins: -5; cursorShape: Qt.PointingHandCursor; onClicked: { root.earlierShown = !root.earlierShown; keys.forceActiveFocus() } }
                            }
                        }
                        RowLayout {
                            visible: root.moments.length > 0; Layout.fillWidth: true; spacing: 8
                            Small { text: "LISTEN" }
                            Repeater { model: root.moments; Key { required property var modelData; label: modelData.label; filled: root.listening === modelData.id; onPressed: root.listen(modelData.id) } }
                        }
                        RowLayout { visible: root.toast !== ""; Layout.fillWidth: true; Glow { Layout.fillWidth: true; text: root.toast; font.family: root.face(text); font.pixelSize: root.px(text, 22); color: root.p.hi } Key { visible: root.undoRow !== null; label: "UNDO"; onPressed: root.action("undo-let-go", root.undoRow) } }
                        ColumnLayout {
                            Layout.fillWidth: true; spacing: 6; opacity: root.reading || (root.viewData && root.viewData.state === "incomplete") ? 0.5 : 1
                            RowLayout { Layout.fillWidth: true; Glow { text: "LOOSE ENDS"; font.family: root.face(text); font.pixelSize: root.px(text, 22); font.letterSpacing: 2; color: root.p.hi } Item { Layout.fillWidth: true } Repeater { model: [5,15,45,0]; Key { required property int modelData; label: modelData ? modelData + "m" : "ANY"; filled: root.fit === modelData; onPressed: root.fit = modelData } } }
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
                                    Rectangle { anchors.fill: parent; color: hover.hovered || root.isSelected("loose", loose.modelData.id) ? root.p.selected : "transparent" }
                                    HoverHandler { id: hover }
                                    MouseArea { anchors.fill: parent; onClicked: { root.select("loose", loose.index); root.activate(false) } }
                                    Rectangle { id: chip; x: 4; anchors.verticalCenter: parent.verticalCenter; width: 40; height: 20; color: "transparent"; border.color: root.p.control; Small { anchors.centerIn: parent; text: loose.modelData.estimate === null ? "?" : loose.modelData.estimate + "m" } }
                                    Column { anchors.left: chip.right; anchors.leftMargin: 10; anchors.right: looseActions.left; anchors.verticalCenter: parent.verticalCenter
                                        Glow { width: parent.width; text: loose.modelData.title; elide: Text.ElideRight; font.family: root.face(text); font.pixelSize: root.px(text, 22) }
                                        Small { text: [loose.modelData.project, loose.modelData.carried_from ? "from " + loose.modelData.carried_from : null].filter(x => x).join(" · "); visible: text !== ""; color: root.p.muted }
                                        Small { visible: loose.line !== ""; width: parent.width; elide: Text.ElideRight; text: "↳ " + loose.line; color: root.p.read }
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
                        Kicker { label: "GOALS"; side: "glow = recent progress · track = your milestones" }
                        RowLayout { visible: root.viewData && !root.viewData.goals.note; Glow { text: "No goals yet"; font.family: root.face(text); font.pixelSize: root.px(text, 25) } Key { label: "PLAN"; onPressed: root.askPlanner() } }
                        ColumnLayout {
                            visible: root.noGoals; Layout.fillWidth: true; spacing: 8
                            Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Your goals note has no goals the panel can read."; font.family: root.face(text); font.pixelSize: root.px(text, 25) }
                            Small { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Give each goal its own ## heading, with - [ ] milestones under it. Put everything else below a second # heading." }
                            Row { spacing: 8; Key { label: "OPEN GOALS"; onPressed: root.action("open-goals", null) } Key { label: "ASK THE PLANNER"; onPressed: root.askPlanner() } }
                        }
                        Repeater {
                            model: root.viewData ? root.viewData.goals.rows : []
                            ColumnLayout {
                                id: goalRow; required property var modelData; Layout.fillWidth: true; spacing: 0
                                Item {
                                    id: goal; readonly property var modelData: goalRow.modelData; Layout.fillWidth: true
                                    implicitHeight: Math.max(58, nameColumn.implicitHeight, trackColumn.implicitHeight, nextColumn.implicitHeight) + 12
                                    opacity: root.reading || (root.viewData && root.viewData.state === "incomplete") ? 0.5 : 1
                                    readonly property int nextIndex: modelData.milestones.findIndex(m => !m.done)
                                    Column { id: nameColumn; width: 175; anchors.verticalCenter: parent.verticalCenter
                                        Glow { width: parent.width; elide: Text.ElideRight; text: goal.modelData.name; font.family: root.face(text); font.pixelSize: root.px(text, 28); color: ["lit","warm"].includes(goal.modelData.recency) ? root.p.hi : goal.modelData.recency === "cooling" ? root.p.text : goal.modelData.recency === "dim" ? root.p.muted : root.p.faint; glow: goal.modelData.recency === "lit" ? 1 : goal.modelData.recency === "warm" ? 0.7 : goal.modelData.recency === "cooling" ? 0.3 : 0.1; glowing: !["cold","none"].includes(goal.modelData.recency) }
                                        Small { text: goal.modelData.label; color: root.p.muted }
                                        Small {
                                            visible: root.dayer !== ""; width: parent.width; elide: Text.ElideRight
                                            text: (root.goalOpen === goal.modelData.name ? "▾ " : "▸ ") + (goal.modelData.projects.join(", ") || "choose a project")
                                            color: projectMouse.containsMouse || root.goalOpen === goal.modelData.name ? root.p.hi : root.p.muted
                                            MouseArea { id: projectMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { keys.forceActiveFocus(); root.goalOpen = root.goalOpen === goal.modelData.name ? "" : goal.modelData.name } }
                                        }
                                    }
                                    Column { id: trackColumn; x: 190; width: 315; anchors.verticalCenter: parent.verticalCenter; spacing: 3
                                        Item { width: parent.width; height: 38; visible: goal.modelData.milestones.length > 0
                                            Rectangle { x: 5; y: 8; width: parent.width - 10; height: 1; color: root.p.line }
                                            Repeater { model: goal.modelData.milestones
                                                Item { id: stone; required property var modelData; required property int index; x: index * (parent.width - 12) / Math.max(1, goal.modelData.milestones.length - 1); width: 12; height: 18
                                                    Rectangle { width: 12; height: 12; y: 2; color: stone.modelData.done ? root.p.hi : root.p.bg; border.color: stone.index === goal.nextIndex ? root.p.hi : root.p.line; border.width: stone.index === goal.nextIndex ? 2 : 1; property real pulse: 1; opacity: stone.index === goal.nextIndex ? pulse : 1
                                                        SequentialAnimation on pulse { running: stone.index === goal.nextIndex && !root.reducedMotion; loops: Animation.Infinite; NumberAnimation { to: 0.4; duration: 450 } NumberAnimation { to: 1; duration: 450 } }
                                                    }
                                                    HoverHandler { id: stoneHover }
                                                    Rectangle { visible: stoneHover.hovered; z: 5; y: -25; width: tip.implicitWidth + 12; height: 22; color: root.p.selected; border.color: root.p.line; Small { id: tip; anchors.centerIn: parent; text: stone.modelData.text; color: root.p.hi } }
                                                }
                                            }
                                            Small { y: 22; text: goal.nextIndex >= 0 ? goal.modelData.milestones[goal.nextIndex].text : ""; color: root.p.hi }
                                        }
                                        Key { visible: goal.modelData.milestones.length === 0; label: "+ ADD MILESTONES"; onPressed: root.action("open-goals", {id:goal.modelData.name}) }
                                        Small { visible: !goal.modelData.matched && goal.modelData.projects.length > 0; width: parent.width; elide: Text.ElideRight; text: "no tasks in this project yet" }
                                    }
                                    Column { id: nextColumn; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; width: Math.max(100, parent.width - 535); spacing: 4
                                        Small { text: "NEXT STEP" }
                                        Glow { visible: goal.modelData.next !== null; width: parent.width; text: goal.modelData.next ? goal.modelData.next.title + (goal.modelData.next.when ? " · " + goal.modelData.next.when : "") : ""; elide: Text.ElideRight; font.family: root.face(text); font.pixelSize: root.px(text, 22) }
                                        Row { visible: goal.modelData.next === null; spacing: 8; Small { text: "no next step"; anchors.verticalCenter: parent.verticalCenter } Key { label: "PLAN"; onPressed: root.plan() } }
                                    }
                                }
                                Flow {
                                    visible: root.goalOpen === goalRow.modelData.name; Layout.fillWidth: true; Layout.bottomMargin: 12; spacing: 6
                                    Small { height: 26; verticalAlignment: Text.AlignVCenter; color: root.p.read; text: "Finished tasks count from" }
                                    Repeater { model: root.viewData ? root.viewData.goals.projects : []; Key { required property string modelData; label: modelData; picked: goalRow.modelData.projects.includes(modelData); onPressed: root.toggleProject(goalRow.modelData, modelData) } }
                                    Key { label: "NOT A GOAL"; onPressed: root.linkGoal(goalRow.modelData.name, null) }
                                }
                            }
                        }
                        Flow {
                            visible: root.dayer !== "" && !!root.viewData && root.viewData.goals.not_goals.length > 0; Layout.fillWidth: true; spacing: 6
                            Small { height: 26; verticalAlignment: Text.AlignVCenter; text: "Not goals. Press one to bring it back:" }
                            Repeater { model: root.viewData ? root.viewData.goals.not_goals : []; Key { required property string modelData; label: modelData; onPressed: { root.goalOpen = modelData; root.linkGoal(modelData, []) } } }
                        }
                    }
                }
                Rectangle { x: 34; y: -5; width: title.implicitWidth + 16; height: 30; color: root.p.bg; Glow { id: title; anchors.centerIn: parent; text: "PERSEVERANCE"; font.family: root.face(text); font.pixelSize: root.px(text, 28); font.letterSpacing: 3; color: root.p.hi; glow: 0.7 } }
                Rectangle { anchors.right: parent.right; anchors.rightMargin: 34; y: 0; width: dateText.implicitWidth + 16; height: 20; color: root.p.bg; Small { id: dateText; anchors.centerIn: parent; text: root.viewData ? root.viewData.date + " · " + root.viewData.clock : "" } }
                Rectangle { x: 34; y: parent.height - 20; width: hints.implicitWidth + 16; height: 20; color: root.p.bg; Small { id: hints; anchors.centerIn: parent; text: root.planning ? "↑↓ select   ← → move   x leave out   + add   w words   k keep this day   esc back" : root.closing ? "↑↓ select   d done   t tomorrow   w its line   l let go   + something else   k close the day   esc back" : root.asking !== "" ? "⏎ save   esc back" : (root.onTask ? "s stop here   n back to it   " : root.placeTask ? "n continue   " : "") + (root.catcher !== "" ? "c catch   " : "") + "↑↓ select   ⏎ start   o note   l let go   " + (root.onTask || root.placeTask ? "" : "u undo   1–3 fit · 0 any   ") + "p plan   " + (root.dayer !== "" ? "e evening   " : "") + "g goals   esc close" } }
            }
        }
    }
}
