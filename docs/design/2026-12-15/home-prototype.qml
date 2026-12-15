// Perseverance - interactive visual prototype. Sample data in memory; nothing is read or saved.
import Quickshell
import QtQuick
import QtQuick.Layouts
import QtQuick.Effects

ShellRoot {
    id: root

    // ---- theme -------------------------------------------------------------
    property string palName: Quickshell.env("PV_PALETTE") || "cathode"
    readonly property var cathode: ({
            name: "AMBER CATHODE", bg: "#0c0a04", surface: "#110e06", raised: "#1a1508", selected: "#221a08",
            border: "#2a2208", line: "#5a4410", text: "#e07828", hi: "#ffb000", muted: "#a06028",
            faint: "#6a4e14", accent: "#ffb000", onAccent: "#0c0a04", success: "#a8b84a", glow: "#ffc844", desk: "#050401"
        })
    readonly property var instrument: ({
            name: "INSTRUMENT", bg: "#0d0c0a", surface: "#17140f", raised: "#242018", selected: "#342819",
            border: "#3c352b", line: "#80705a", text: "#e9deca", hi: "#efb75b", muted: "#b2a58f",
            faint: "#7d725f", accent: "#efb75b", onAccent: "#0d0c0a", success: "#b8c791", glow: "#ffe0a3", desk: "#080706"
        })
    readonly property var p: palName === "instrument" ? instrument : cathode
    readonly property string mono: "JetBrainsMono Nerd Font"
    FontLoader {
        id: vt
        source: "file://" + Quickshell.env("PV_VT323")
    }
    readonly property string crt: vt.status === FontLoader.Ready ? vt.name : mono

    // ---- prototype state ---------------------------------------------------
    property string view: "home"
    property bool running: false
    property int elapsed: 0
    property int fit: 0 // minutes; 0 = any
    property string ask: "" // milestone question after Done
    property int askGoal: -1
    property string toast: ""
    property var undo: null
    property int focusCard: 0
    property bool thinking: false
    property int editing: -1

    ListModel {
        id: todayModel
        ListElement { time: "09:30"; title: "Pay rent"; goal: ""; est: 5; state: "done" }
        ListElement { time: "19:00"; title: "Describe your current job aloud"; goal: "French"; est: 5; state: "todo" }
        ListElement { time: "21:00"; title: "Outline the chapter 2 intro"; goal: "Thesis"; est: 25; state: "todo" }
        ListElement { time: "—"; title: "Call RDV Doctor"; goal: ""; est: 5; state: "todo" }
    }
    ListModel {
        id: looseModel
        ListElement { title: "Facilitate Anki Learn now"; goal: "French"; est: 10; age: 1 }
        ListElement { title: "Check LA bonne boite"; goal: "Job search"; est: 15; age: 4 }
        ListElement { title: "Photograph things to sell"; goal: ""; est: 15; age: 6 }
        ListElement { title: "Buy a towel"; goal: ""; est: 5; age: 9 }
        ListElement { title: "M4A2 calibration task"; goal: "Thesis"; est: 45; age: 2 }
    }
    ListModel {
        id: goalsModel
        ListElement { name: "French"; days: 1; stones: "Introduce myself|Describe my job|Say why this company|Handle salary talk|Mock interview"; reached: 1; next: "Describe your current job aloud" }
        ListElement { name: "Thesis"; days: 5; stones: "Plan|Chapter 1 draft|Chapter 2 outline|Chapter 2 draft|Submit"; reached: 2; next: "Outline the chapter 2 intro · 21:00" }
        ListElement { name: "Job search"; days: 12; stones: "CV updated|5 applications|First interview|Offer"; reached: 1; next: "" }
    }
    ListModel {
        id: chatModel
        ListElement { role: "user"; text: "What should I do tonight? I have about 40 minutes." }
        ListElement { role: "assistant"; text: "You already have French at 19:00 and the thesis at 21:00: 30 of your 40 minutes. One more short French step fits; the thesis bullets can wait for tomorrow." }
    }
    ListModel {
        id: cardsModel
        ListElement { title: "Review 20 Anki cards"; goal: "French"; when: "TODAY 19:10"; est: 10; why: "Keeps yesterday's new words from fading."; state: "pending"; today: true }
        ListElement { title: "Write three bullets for chapter 2"; goal: "Thesis"; when: "TOMORROW"; est: 15; why: "Three bullets are enough to restart the chapter."; state: "pending"; today: false }
    }

    readonly property int nowIndex: {
        revision;
        for (let i = 0; i < todayModel.count; i++)
            if (todayModel.get(i).state === "todo")
                return i;
        return -1;
    }
    readonly property var nowTask: (revision, nowIndex >= 0 ? todayModel.get(nowIndex) : null)
    property int revision: 0 // bumps bindings that read models imperatively

    function goalIndex(name) {
        for (let i = 0; i < goalsModel.count; i++)
            if (goalsModel.get(i).name === name)
                return i;
        return -1;
    }
    function clock(s) {
        return String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0");
    }
    function say(text, undoFn) {
        toast = text;
        undo = undoFn || null;
        toastTimer.restart();
    }
    function start() {
        if (nowIndex < 0 || running)
            return;
        running = true;
        elapsed = 0;
        ask = "";
        say("Opened Anki · ChatGPT · LearnHarness on workspace 7 (prototype: nothing opened)");
    }
    function done() {
        if (nowIndex < 0)
            return;
        const t = todayModel.get(nowIndex);
        const gi = goalIndex(t.goal);
        todayModel.setProperty(nowIndex, "state", "done");
        running = false;
        if (gi >= 0) {
            goalsModel.setProperty(gi, "days", 0);
            const g = goalsModel.get(gi);
            const stones = g.stones.split("|");
            if (g.reached < stones.length) {
                askGoal = gi;
                ask = "Did that move " + g.name + "? Mark “" + stones[g.reached] + "” as reached?";
            }
        }
        revision++;
    }
    function answer(yes) {
        if (yes && askGoal >= 0)
            goalsModel.setProperty(askGoal, "reached", goalsModel.get(askGoal).reached + 1);
        ask = "";
        askGoal = -1;
    }
    function pull(i) {
        const t = looseModel.get(i);
        const copy = { title: t.title, goal: t.goal, est: t.est, age: t.age };
        todayModel.append({ time: "—", title: t.title, goal: t.goal, est: t.est, state: "todo" });
        looseModel.remove(i);
        revision++;
        say("Pulled into today: " + copy.title, () => {
            todayModel.remove(todayModel.count - 1);
            looseModel.insert(i, copy);
            revision++;
        });
    }
    function letGo(i) {
        const t = looseModel.get(i);
        const copy = { title: t.title, goal: t.goal, est: t.est, age: t.age };
        looseModel.remove(i);
        say("Let go: " + copy.title + ". It stays in your vault, just off this list.", () => looseModel.insert(i, copy));
    }
    function capture(text) {
        if (text.trim() === "")
            return;
        looseModel.insert(0, { title: text.trim(), goal: "", est: 5, age: 0 });
        say("Captured to Inbox: " + text.trim());
    }
    function acceptCard(i) {
        if (i < 0 || i >= cardsModel.count || cardsModel.get(i).state !== "pending")
            return;
        const c = cardsModel.get(i);
        cardsModel.setProperty(i, "state", "accepted");
        if (c.today)
            todayModel.append({ time: c.when.replace("TODAY ", "").replace("TODAY", "—"), title: c.title, goal: c.goal, est: c.est, state: "todo" });
        const gi = goalIndex(c.goal);
        if (gi >= 0 && goalsModel.get(gi).next === "")
            goalsModel.setProperty(gi, "next", c.title);
        revision++;
        nextCard();
    }
    function skipCard(i) {
        if (i >= 0 && i < cardsModel.count && cardsModel.get(i).state === "pending")
            cardsModel.setProperty(i, "state", "skipped");
        revision++;
        nextCard();
    }
    function nextCard() {
        for (let k = 1; k <= cardsModel.count; k++) {
            const j = (focusCard + k) % cardsModel.count;
            if (cardsModel.get(j).state === "pending") {
                focusCard = j;
                return;
            }
        }
    }
    function send(text) {
        if (text.trim() === "")
            return;
        chatModel.append({ role: "user", text: text.trim() });
        thinking = true;
        replyTimer.restart();
    }
    function budgetUsed() {
        revision;
        let used = 0;
        for (let i = 0; i < todayModel.count; i++) {
            const t = todayModel.get(i);
            if (t.state === "todo" && t.time !== "—" && t.time >= "18")
                used += t.est;
        }
        return used;
    }
    function budgetProposed() {
        let n = 0;
        for (let i = 0; i < cardsModel.count; i++) {
            const c = cardsModel.get(i);
            if (c.state === "pending" && c.today)
                n += c.est;
        }
        return n;
    }

    Timer {
        interval: 1000
        repeat: true
        running: root.running
        onTriggered: root.elapsed++
    }
    Timer {
        id: toastTimer
        interval: 6000
        onTriggered: {
            root.toast = "";
            root.undo = null;
        }
    }
    Timer {
        id: replyTimer
        interval: 1400
        onTriggered: {
            root.thinking = false;
            chatModel.append({ role: "assistant", text: "One small one for the job search. LA bonne boite shows two listings since Friday that match your search." });
            cardsModel.append({ title: "Read the two new LA bonne boite offers", goal: "Job search", when: "TODAY 19:25", est: 10, why: "Job search has no next step; this one gives it one.", state: "pending", today: true });
            root.focusCard = cardsModel.count - 1;
        }
    }

    // ---- building blocks ----------------------------------------------------
    component Glow: Text {
        id: glowText
        property real glow: 0.55
        property bool glowing: true
        color: root.p.text
        textFormat: Text.PlainText
        renderType: Text.NativeRendering
        Behavior on color {
            ColorAnimation {
                duration: 260
            }
        }
        layer.enabled: glowing
        layer.effect: MultiEffect {
            shadowEnabled: true
            shadowColor: root.p.glow
            shadowOpacity: 0.55
            shadowBlur: glowText.glow
            shadowHorizontalOffset: 0
            shadowVerticalOffset: 0
            blurMax: 20
            autoPaddingEnabled: true
        }
    }

    component Small: Text {
        color: root.p.muted
        font.family: root.mono
        font.pixelSize: 12
        font.letterSpacing: 0.6
        textFormat: Text.PlainText
        Behavior on color {
            ColorAnimation {
                duration: 260
            }
        }
    }

    component Box: Rectangle {
        color: root.p.surface
        border.color: root.p.border
        radius: 2
        Behavior on color {
            ColorAnimation {
                duration: 260
            }
        }
    }

    component Kicker: RowLayout {
        property string label
        property string side: ""
        default property alias extra: tail.data
        spacing: 10
        Layout.fillWidth: true
        Glow {
            text: parent.label
            font.family: root.crt
            font.pixelSize: 22
            font.letterSpacing: 2
            color: root.p.hi
            glow: 0.35
        }
        Rectangle {
            Layout.fillWidth: true
            height: 1
            color: root.p.border
        }
        Small {
            visible: parent.side !== ""
            text: parent.side
            color: root.p.faint
        }
        Row {
            id: tail
            spacing: 6
        }
    }

    component Key: Rectangle {
        id: key
        property string label
        property bool filled: false
        property bool big: false
        property bool quiet: false
        signal pressed
        implicitWidth: keyText.implicitWidth + (big ? 36 : 18)
        implicitHeight: big ? 54 : 26
        radius: 2
        color: filled ? (ma.containsMouse ? root.p.glow : root.p.accent) : (ma.containsMouse ? root.p.selected : "transparent")
        border.color: filled || ma.containsMouse ? root.p.accent : quiet ? root.p.border : root.p.line
        border.width: 1
        Glow {
            id: keyText
            anchors.centerIn: parent
            text: key.label
            font.family: key.big ? root.crt : root.mono
            font.pixelSize: key.big ? 30 : 11
            font.letterSpacing: key.big ? 2 : 1
            font.weight: Font.DemiBold
            color: key.filled ? root.p.onAccent : key.quiet && !ma.containsMouse ? root.p.muted : root.p.hi
            glowing: !key.filled
            glow: 0.3
        }
        MouseArea {
            id: ma
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: {
                key.pressed();
                keyScope.forceActiveFocus();
            }
        }
    }

    // Box with the title and key hints inside the border line, like a terminal frame.
    component Panel: Item {
        id: panel
        property string title
        property string side
        property string hints
        default property alias content: body.data
        implicitWidth: 960
        implicitHeight: body.implicitHeight + 76
        Rectangle {
            id: frame
            anchors.fill: parent
            anchors.margins: 10
            color: root.p.bg
            border.color: root.p.line
            radius: 4
            Behavior on color {
                ColorAnimation {
                    duration: 260
                }
            }
            Repeater {
                model: Math.floor(frame.height / 3)
                Rectangle {
                    required property int index
                    x: 1
                    y: index * 3
                    width: frame.width - 2
                    height: 1
                    color: "#000000"
                    opacity: 0.16
                }
            }
        }
        Rectangle {
            x: 34
            y: 10 - height / 2
            width: titleText.implicitWidth + 16
            height: 30
            color: root.p.bg
            Glow {
                id: titleText
                anchors.centerIn: parent
                text: panel.title
                font.family: root.crt
                font.pixelSize: 28
                font.letterSpacing: 3
                color: root.p.hi
                glow: 0.7
            }
        }
        Rectangle {
            anchors.right: parent.right
            anchors.rightMargin: 34
            y: 10 - height / 2
            width: sideText.implicitWidth + 16
            height: 20
            color: root.p.bg
            Small {
                id: sideText
                anchors.centerIn: parent
                text: panel.side
            }
        }
        Rectangle {
            x: 34
            y: parent.height - 10 - height / 2
            width: hintText.implicitWidth + 16
            height: 20
            color: root.p.bg
            Small {
                id: hintText
                anchors.centerIn: parent
                text: panel.hints
                color: root.p.faint
            }
        }
        ColumnLayout {
            id: body
            x: 44
            y: 42
            width: parent.width - 88
            spacing: 18
        }
    }

    // Phosphor: a goal's name glows while recently worked on and fades over days without blame.
    component Phosphor: Glow {
        property int days: 0
        font.family: root.crt
        font.pixelSize: 28
        color: days <= 1 ? root.p.hi : days <= 4 ? root.p.text : days <= 8 ? root.p.muted : root.p.faint
        glow: days === 0 ? 1.0 : days <= 1 ? 0.7 : days <= 4 ? 0.3 : 0.1
        glowing: days <= 8
    }

    // Milestone track: where this goal is on its own ladder, and the next rung.
    component Track: Item {
        id: track
        property var stones: []
        property int reached: 0
        implicitHeight: 34
        readonly property real step: stones.length > 1 ? width / (stones.length - 1) : width
        Rectangle {
            y: 8
            width: parent.width
            height: 1
            color: root.p.border
        }
        Rectangle {
            y: 7
            width: Math.max(0, Math.min(track.reached, track.stones.length - 1)) * track.step
            height: 3
            color: root.p.accent
            Behavior on width {
                NumberAnimation {
                    duration: 500
                    easing.type: Easing.OutCubic
                }
            }
        }
        Repeater {
            model: track.stones
            Item {
                id: stone
                required property int index
                required property string modelData
                readonly property bool isDone: index < track.reached
                readonly property bool isNext: index === track.reached
                x: index * track.step - 6
                width: 12
                height: 18
                Rectangle {
                    y: 2
                    width: 12
                    height: 12
                    radius: 1
                    color: parent.isDone ? root.p.accent : root.p.bg
                    border.color: parent.isDone || parent.isNext ? root.p.accent : root.p.border
                    border.width: parent.isNext ? 2 : 1
                    property real pulse: 1
                    opacity: stone.isNext ? pulse : 1
                    SequentialAnimation on pulse {
                        running: stone.isNext
                        loops: Animation.Infinite
                        NumberAnimation {
                            to: 0.35
                            duration: 900
                        }
                        NumberAnimation {
                            to: 1
                            duration: 900
                        }
                    }
                }
                MouseArea {
                    id: stoneMouse
                    anchors.fill: parent
                    anchors.margins: -6
                    hoverEnabled: true
                }
                Rectangle {
                    visible: stoneMouse.containsMouse
                    z: 10
                    y: -28
                    x: -tipText.implicitWidth / 2 + 6
                    width: tipText.implicitWidth + 12
                    height: 22
                    color: root.p.raised
                    border.color: root.p.line
                    Small {
                        id: tipText
                        anchors.centerIn: parent
                        text: (stone.isDone ? "✓ " : stone.isNext ? "next  " : "") + stone.modelData
                        color: root.p.hi
                    }
                }
            }
        }
        Small {
            y: 20
            x: Math.min(Math.max(0, track.reached * track.step - implicitWidth / 2), track.width - implicitWidth)
            visible: track.reached < track.stones.length
            text: track.stones[track.reached] || ""
            color: root.p.hi
            font.pixelSize: 11
        }
    }

    component BarItem: RowLayout {
        spacing: 10
        readonly property string mode: root.running ? "running" : root.nowIndex >= 0 ? "next" : "empty"
        Glow {
            text: parent.mode === "running" ? "◆" : "◇"
            font.pixelSize: 15
            color: parent.mode === "empty" ? root.p.faint : root.p.hi
            glow: 0.8
        }
        Small {
            visible: parent.mode !== "empty"
            text: (root.revision, parent.mode === "running" ? (root.nowTask ? root.nowTask.goal.toUpperCase() : "") : root.nowTask ? "NEXT " + root.nowTask.time : "")
        }
        Glow {
            text: (root.revision, root.nowTask ? root.nowTask.title : "nothing planned")
            font.family: root.crt
            font.pixelSize: 23
            color: parent.mode === "empty" ? root.p.faint : root.p.text
            glow: 0.4
        }
        Rectangle {
            visible: parent.mode === "running"
            Layout.preferredWidth: 90
            height: 4
            color: root.p.border
            Rectangle {
                width: parent.width * Math.min(1, root.elapsed / Math.max(60, (root.nowTask ? root.nowTask.est : 5) * 60))
                height: parent.height
                color: root.p.accent
            }
        }
        Small {
            visible: parent.mode === "running"
            text: root.clock(root.elapsed) + " / " + root.clock((root.nowTask ? root.nowTask.est : 5) * 60)
            color: root.p.hi
        }
        Key {
            label: parent.mode === "running" ? "✓ DONE" : parent.mode === "empty" ? "⌁ PLAN" : "▶ START"
            onPressed: parent.mode === "running" ? root.done() : parent.mode === "empty" ? root.view = "plan" : root.start()
        }
    }

    // ---- window -------------------------------------------------------------
    FloatingWindow {
        id: win
        title: "Perseverance - prototype"
        implicitWidth: 1320
        implicitHeight: 1000
        color: root.p.desk
        onClosed: Qt.quit()

        Item { // plain Item, not FocusScope: refocusing it must not hand focus back to a text box
        // (a FocusScope forwards forceActiveFocus to its last focused child)
            id: keyScope
            anchors.fill: parent
            focus: true
            Keys.onPressed: e => {
                if (e.key === Qt.Key_Q) {
                    Qt.quit();
                } else if (e.text === "t") {
                    root.palName = root.palName === "cathode" ? "instrument" : "cathode";
                } else if (e.text === "h" || (e.key === Qt.Key_Escape && root.view === "plan")) {
                    root.view = "home";
                } else if (e.text === "p") {
                    root.view = "plan";
                } else if (root.view === "home") {
                    if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter)
                        root.running ? root.done() : root.start();
                    else if (e.text === "c")
                        captureInput.forceActiveFocus();
                    else if (e.text === "u" && root.undo) {
                        root.undo();
                        root.say("Undone");
                    } else if (e.text !== "" && "0123".includes(e.text)) {
                        root.fit = [0, 5, 15, 45][Number(e.text)];
                    } else
                        return;
                } else {
                    if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter)
                        root.acceptCard(root.focusCard);
                    else if (e.text === "s")
                        root.skipCard(root.focusCard);
                    else if (e.key === Qt.Key_Tab || e.key === Qt.Key_Down)
                        root.nextCard();
                    else if (e.text === "e")
                        root.editing = root.focusCard;
                    else if (e.text === "i" || e.text === "/")
                        planInput.forceActiveFocus();
                    else
                        return;
                }
                e.accepted = true;
            }

            // Mock Quickshell bar so the whole desktop can be judged in each theme.
            Rectangle {
                id: bar
                width: parent.width
                height: 44
                color: root.p.bg
                Behavior on color {
                    ColorAnimation {
                        duration: 260
                    }
                }
                Rectangle {
                    anchors.bottom: parent.bottom
                    width: parent.width
                    height: 1
                    color: root.p.border
                }
                Row {
                    anchors.left: parent.left
                    anchors.leftMargin: 14
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 4
                    Repeater {
                        model: ["1", "2", "3", "4", "5", "6"]
                        Rectangle {
                            required property string modelData
                            width: 30
                            height: 26
                            radius: 2
                            color: modelData === "3" ? root.p.selected : "transparent"
                            border.color: modelData === "3" ? root.p.accent : "transparent"
                            Small {
                                anchors.centerIn: parent
                                text: parent.modelData
                                color: parent.modelData === "3" ? root.p.hi : root.p.faint
                            }
                        }
                    }
                }
                BarItem {
                    anchors.centerIn: parent
                }
                Small {
                    anchors.right: parent.right
                    anchors.rightMargin: 18
                    anchors.verticalCenter: parent.verticalCenter
                    text: "󰕾 40   󰖩   TUE 15 DEC  19:02"
                }
            }

            // Prototype controls.
            RowLayout {
                id: protoStrip
                y: 54
                x: 20
                width: parent.width - 40
                spacing: 10
                Small {
                    text: "PROTOTYPE · sample data · nothing is read or saved"
                    color: root.p.faint
                }
                Item {
                    Layout.fillWidth: true
                }
                Small {
                    text: "THEME"
                    color: root.p.faint
                }
                Key {
                    label: "AMBER CATHODE"
                    filled: root.palName === "cathode"
                    onPressed: root.palName = "cathode"
                }
                Key {
                    label: "INSTRUMENT"
                    filled: root.palName === "instrument"
                    onPressed: root.palName = "instrument"
                }
                Item {
                    width: 14
                }
                Key {
                    label: "HOME"
                    quiet: root.view !== "home"
                    onPressed: root.view = "home"
                }
                Key {
                    label: "PLAN"
                    quiet: root.view !== "plan"
                    onPressed: root.view = "plan"
                }
                Small {
                    text: "   t theme · h home · p plan · q quit"
                    color: root.p.faint
                }
            }

            Flickable {
                anchors.fill: parent
                anchors.topMargin: 90
                contentHeight: Math.max(height, stage.implicitHeight + 40)
                boundsBehavior: Flickable.StopAtBounds
                contentWidth: width
                clip: true
                MouseArea {
                    anchors.fill: parent
                    onClicked: keyScope.forceActiveFocus()
                }
                Item {
                    id: stage
                    width: parent.width
                    implicitHeight: root.view === "home" ? home.implicitHeight : plan.implicitHeight

                    // ===================== HOME =====================
                    Panel {
                        id: home
                        visible: root.view === "home"
                        anchors.horizontalCenter: parent.horizontalCenter
                        title: "PERSEVERANCE"
                        side: "TUE 15 DEC · 19:02"
                        hints: "⏎ start/done   c capture   1-3 fit · 0 any   u undo   p plan   t theme"

                        Kicker {
                            label: root.running ? "IN PROGRESS" : "NOW"
                            side: (root.revision, root.nowTask ? root.nowTask.time + " · " + root.nowTask.est + " MIN" : "")
                        }
                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: nowCol.implicitHeight + 32
                            color: root.p.selected
                            border.color: root.running ? root.p.accent : root.p.line
                            radius: 2
                            Rectangle {
                                width: 3
                                height: parent.height
                                color: root.p.accent
                            }
                            ColumnLayout {
                                id: nowCol
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.top: parent.top
                                anchors.margins: 16
                                anchors.leftMargin: 24
                                spacing: 12
                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 20
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 6
                                        Glow {
                                            Layout.fillWidth: true
                                            elide: Text.ElideRight
                                            text: (root.revision, root.nowTask ? root.nowTask.title : "Nothing left on today's list")
                                            font.family: root.crt
                                            font.pixelSize: 38
                                            color: root.nowTask ? root.p.hi : root.p.muted
                                            glow: 0.8
                                        }
                                        Small {
                                            text: (root.revision, !root.nowTask ? "Pick a loose end that fits the time you have, or plan the evening." : root.nowTask.goal === "French" ? "FRENCH  ·  « Pouvez-vous me parler de votre travail actuel ? »" : (root.nowTask.goal || "ERRAND").toUpperCase())
                                        }
                                        Small {
                                            visible: (root.revision, root.nowTask && root.nowTask.goal === "French")
                                            text: root.running ? "Anki · ChatGPT · LearnHarness are on workspace 7 · Super+C dictates" : "START OPENS  Anki · ChatGPT · LearnHarness on a fresh workspace"
                                            color: root.p.faint
                                        }
                                    }
                                    Glow {
                                        visible: root.running
                                        text: root.clock(root.elapsed)
                                        font.family: root.crt
                                        font.pixelSize: 54
                                        color: root.p.hi
                                        glow: 1
                                    }
                                    Key {
                                        visible: root.nowTask !== null
                                        big: true
                                        filled: true
                                        label: root.running ? "✓ DONE" : "▶ START"
                                        onPressed: root.running ? root.done() : root.start()
                                    }
                                }
                                RowLayout {
                                    visible: root.ask !== ""
                                    Layout.fillWidth: true
                                    spacing: 10
                                    Glow {
                                        Layout.fillWidth: true
                                        text: root.ask
                                        font.family: root.crt
                                        font.pixelSize: 23
                                        font.italic: true
                                        color: root.p.text
                                        glow: 0.3
                                    }
                                    Key {
                                        label: "YES, IT MOVED"
                                        filled: true
                                        onPressed: root.answer(true)
                                    }
                                    Key {
                                        label: "NOT YET"
                                        onPressed: root.answer(false)
                                    }
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 36
                            // ---- today
                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.preferredWidth: 1
                                Layout.alignment: Qt.AlignTop
                                spacing: 8
                                Kicker {
                                    label: "TODAY"
                                }
                                Repeater {
                                    model: todayModel
                                    RowLayout {
                                        id: todayRow
                                        required property int index
                                        required property string time
                                        required property string title
                                        required property string state
                                        readonly property bool isNow: index === root.nowIndex
                                        spacing: 12
                                        Small {
                                            Layout.preferredWidth: 58
                                            text: todayRow.time + "  " + (todayRow.state === "done" ? "✓" : todayRow.isNow ? "▸" : " ")
                                            color: todayRow.isNow ? root.p.hi : root.p.faint
                                        }
                                        Glow {
                                            Layout.fillWidth: true
                                            elide: Text.ElideRight
                                            text: todayRow.title
                                            font.family: root.crt
                                            font.pixelSize: 24
                                            font.strikeout: todayRow.state === "done"
                                            color: todayRow.state === "done" ? root.p.faint : todayRow.isNow ? root.p.hi : root.p.text
                                            glowing: todayRow.state !== "done"
                                            glow: 0.35
                                        }
                                    }
                                }
                            }
                            // ---- loose ends
                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.preferredWidth: 1.25
                                Layout.alignment: Qt.AlignTop
                                spacing: 8
                                Kicker {
                                    label: "LOOSE ENDS"
                                    Small {
                                        text: "GOT"
                                        color: root.p.faint
                                        anchors.verticalCenter: parent.verticalCenter
                                    }
                                    Repeater {
                                        model: [5, 15, 45, 0]
                                        Key {
                                            required property int modelData
                                            label: modelData ? modelData + "m" : "ANY"
                                            filled: root.fit === modelData
                                            quiet: true
                                            onPressed: root.fit = modelData
                                        }
                                    }
                                }
                                Small {
                                    text: root.fit ? "These fit in " + root.fit + " minutes. Unfinished, unscheduled, yours to pick up." : "Unfinished and unscheduled. Say how much time you have."
                                    color: root.p.faint
                                    font.pixelSize: 11
                                }
                                Repeater {
                                    model: looseModel
                                    Item {
                                        id: loose
                                        required property int index
                                        required property string title
                                        required property string goal
                                        required property int est
                                        required property int age
                                        readonly property bool fits: root.fit === 0 || est <= root.fit
                                        Layout.fillWidth: true
                                        implicitHeight: 34
                                        opacity: fits ? 1 : 0.3
                                        Behavior on opacity {
                                            NumberAnimation {
                                                duration: 200
                                            }
                                        }
                                        Rectangle {
                                            anchors.fill: parent
                                            color: looseHover.hovered ? root.p.surface : "transparent"
                                            radius: 2
                                        }
                                        // HoverHandler, not a hover MouseArea: it stays hovered while the
                                        // pointer is over the child buttons, so they don't flicker.
                                        HoverHandler {
                                            id: looseHover
                                        }
                                        Rectangle {
                                            id: chip
                                            anchors.verticalCenter: parent.verticalCenter
                                            x: 4
                                            width: 40
                                            height: 20
                                            color: loose.fits && root.fit ? root.p.accent : "transparent"
                                            border.color: root.p.line
                                            radius: 2
                                            Small {
                                                anchors.centerIn: parent
                                                text: loose.est + "m"
                                                font.pixelSize: 11
                                                color: loose.fits && root.fit ? root.p.onAccent : root.p.muted
                                            }
                                        }
                                        Glow {
                                            anchors.left: chip.right
                                            anchors.leftMargin: 12
                                            anchors.right: looseActions.left
                                            anchors.rightMargin: 8
                                            anchors.verticalCenter: parent.verticalCenter
                                            elide: Text.ElideRight
                                            text: loose.title
                                            font.family: root.crt
                                            font.pixelSize: 24
                                            glow: 0.3
                                        }
                                        Row {
                                            id: looseActions
                                            anchors.right: parent.right
                                            anchors.rightMargin: 4
                                            anchors.verticalCenter: parent.verticalCenter
                                            spacing: 6
                                            Small {
                                                visible: !looseHover.hovered
                                                anchors.verticalCenter: parent.verticalCenter
                                                text: (loose.goal ? loose.goal + " · " : "") + (loose.age === 0 ? "now" : loose.age + "d")
                                                color: root.p.faint
                                                font.pixelSize: 11
                                            }
                                            Key {
                                                visible: looseHover.hovered
                                                label: "→ TODAY"
                                                onPressed: root.pull(loose.index)
                                            }
                                            Key {
                                                visible: looseHover.hovered
                                                label: "LET GO"
                                                quiet: true
                                                onPressed: root.letGo(loose.index)
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        Kicker {
                            label: "GOALS"
                            side: "glow = how recently you worked on it · track = your own milestones"
                        }
                        Repeater {
                            model: goalsModel
                            Item {
                                id: goalRow
                                required property int index
                                required property string name
                                required property int days
                                required property string stones
                                required property int reached
                                required property string next
                                Layout.fillWidth: true
                                implicitHeight: 58
                                Column {
                                    anchors.verticalCenter: parent.verticalCenter
                                    spacing: 0
                                    Phosphor {
                                        text: goalRow.name
                                        days: goalRow.days
                                    }
                                    Small {
                                        text: goalRow.days === 0 ? "lit · today" : goalRow.days === 1 ? "warm · yesterday" : goalRow.days <= 4 ? "cooling · " + goalRow.days + " days" : goalRow.days <= 8 ? "dim · " + goalRow.days + " days" : "cold · " + goalRow.days + " days"
                                        color: root.p.faint
                                        font.pixelSize: 11
                                    }
                                }
                                Track {
                                    x: 190
                                    width: 300
                                    anchors.verticalCenter: parent.verticalCenter
                                    anchors.verticalCenterOffset: 4
                                    stones: goalRow.stones.split("|")
                                    reached: goalRow.reached
                                }
                                Column {
                                    anchors.right: parent.right
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: parent.width - 540
                                    spacing: 4
                                    Small {
                                        text: "NEXT STEP"
                                        color: root.p.faint
                                        font.pixelSize: 10
                                    }
                                    Glow {
                                        visible: goalRow.next !== ""
                                        width: parent.width
                                        elide: Text.ElideRight
                                        text: goalRow.next
                                        font.family: root.crt
                                        font.pixelSize: 22
                                        color: root.p.text
                                        glow: 0.3
                                    }
                                    Key {
                                        visible: goalRow.next === ""
                                        label: "⌁ FIND ONE WITH THE PLANNER"
                                        onPressed: {
                                            root.view = "plan";
                                            planInput.text = "Give me one small step for the job search";
                                            planInput.forceActiveFocus();
                                        }
                                    }
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: 46
                            color: root.p.surface
                            border.color: captureInput.activeFocus ? root.p.accent : root.p.border
                            radius: 2
                            Glow {
                                id: capPrompt
                                x: 16
                                anchors.verticalCenter: parent.verticalCenter
                                text: "❯"
                                font.pixelSize: 18
                                color: root.p.hi
                                glow: 0.8
                            }
                            TextInput {
                                id: captureInput
                                anchors.left: capPrompt.right
                                anchors.leftMargin: 12
                                anchors.right: parent.right
                                anchors.rightMargin: 90
                                anchors.verticalCenter: parent.verticalCenter
                                font.family: root.crt
                                font.pixelSize: 24
                                color: root.p.text
                                selectionColor: root.p.selected
                                cursorDelegate: Rectangle {
                                    width: 11
                                    color: root.p.accent
                                    visible: captureInput.activeFocus
                                }
                                Keys.onReturnPressed: {
                                    root.capture(text);
                                    text = "";
                                }
                                Keys.onEscapePressed: keyScope.forceActiveFocus()
                                Glow {
                                    visible: captureInput.text === "" && !captureInput.activeFocus
                                    text: "capture a task or a thought  (c)"
                                    font.family: root.crt
                                    font.pixelSize: 24
                                    color: root.p.faint
                                    glowing: false
                                }
                            }
                            Small {
                                anchors.right: parent.right
                                anchors.rightMargin: 16
                                anchors.verticalCenter: parent.verticalCenter
                                text: "→ INBOX"
                                color: root.p.faint
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 26
                            opacity: root.toast !== "" ? 1 : 0
                            Behavior on opacity {
                                NumberAnimation {
                                    duration: 200
                                }
                            }
                            Small {
                                Layout.fillWidth: true
                                text: root.toast
                                color: root.p.hi
                            }
                            Key {
                                visible: root.undo !== null
                                label: "UNDO (u)"
                                onPressed: {
                                    root.undo();
                                    root.say("Undone");
                                }
                            }
                        }
                    }

                    // ===================== PLAN =====================
                    Panel {
                        id: plan
                        visible: root.view === "plan"
                        anchors.horizontalCenter: parent.horizontalCenter
                        title: "PERSEVERANCE · PLAN"
                        side: "CLAUDE OPUS · /model"
                        hints: "⏎ accept   e edit   s skip   tab next   i type   esc home"

                        Repeater {
                            model: chatModel
                            RowLayout {
                                id: msg
                                required property string role
                                required property string text
                                Layout.fillWidth: true
                                spacing: 12
                                Glow {
                                    visible: msg.role === "user"
                                    Layout.alignment: Qt.AlignTop
                                    text: "❯"
                                    font.pixelSize: 18
                                    color: root.p.hi
                                }
                                Glow {
                                    Layout.fillWidth: true
                                    wrapMode: Text.WordWrap
                                    text: msg.text
                                    font.family: root.crt
                                    font.pixelSize: msg.role === "user" ? 26 : 25
                                    font.italic: msg.role !== "user"
                                    color: msg.role === "user" ? root.p.hi : root.p.text
                                    glow: msg.role === "user" ? 0.4 : 0.3
                                }
                            }
                        }
                        Glow {
                            visible: root.thinking
                            text: "thinking ▌"
                            font.family: root.crt
                            font.pixelSize: 25
                            font.italic: true
                            color: root.p.muted
                            SequentialAnimation on opacity {
                                running: root.thinking
                                loops: Animation.Infinite
                                NumberAnimation {
                                    to: 0.3
                                    duration: 500
                                }
                                NumberAnimation {
                                    to: 1
                                    duration: 500
                                }
                            }
                        }

                        Repeater {
                            model: cardsModel
                            Rectangle {
                                id: card
                                required property int index
                                required property string title
                                required property string goal
                                required property string when
                                required property int est
                                required property string why
                                required property string state
                                readonly property bool focused: index === root.focusCard && state === "pending"
                                Layout.fillWidth: true
                                implicitHeight: cardRow.implicitHeight + 28
                                color: focused ? root.p.selected : root.p.surface
                                border.color: focused ? root.p.accent : state === "accepted" ? root.p.success : root.p.border
                                border.width: focused ? 2 : 1
                                radius: 2
                                opacity: state === "skipped" ? 0.35 : state === "accepted" ? 0.85 : 1
                                Behavior on opacity {
                                    NumberAnimation {
                                        duration: 200
                                    }
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    onClicked: {
                                        if (card.state === "pending")
                                            root.focusCard = card.index;
                                        keyScope.forceActiveFocus();
                                    }
                                }
                                RowLayout {
                                    id: cardRow
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.top: parent.top
                                    anchors.margins: 14
                                    anchors.leftMargin: 20
                                    spacing: 18
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 4
                                        Glow {
                                            visible: root.editing !== card.index
                                            Layout.fillWidth: true
                                            elide: Text.ElideRight
                                            text: card.title
                                            font.family: root.crt
                                            font.pixelSize: 30
                                            font.strikeout: card.state === "skipped"
                                            color: card.focused ? root.p.hi : root.p.text
                                            glow: 0.5
                                        }
                                        TextInput {
                                            id: editInput
                                            visible: root.editing === card.index
                                            Layout.fillWidth: true
                                            text: card.title
                                            font.family: root.crt
                                            font.pixelSize: 30
                                            color: root.p.hi
                                            cursorDelegate: Rectangle {
                                                width: 12
                                                color: root.p.accent
                                            }
                                            onVisibleChanged: if (visible) {
                                                text = card.title;
                                                forceActiveFocus();
                                                cursorPosition = text.length;
                                            }
                                            Keys.onReturnPressed: {
                                                cardsModel.setProperty(card.index, "title", text);
                                                root.editing = -1;
                                                keyScope.forceActiveFocus();
                                            }
                                            Keys.onEscapePressed: {
                                                root.editing = -1;
                                                keyScope.forceActiveFocus();
                                            }
                                        }
                                        Small {
                                            text: card.goal.toUpperCase() + "  ·  " + card.when + "  ·  " + card.est + " MIN" + (root.editing === card.index ? "    ⏎ save · esc cancel" : "")
                                        }
                                        Small {
                                            Layout.fillWidth: true
                                            wrapMode: Text.WordWrap
                                            text: "why  " + card.why
                                            color: root.p.faint
                                        }
                                    }
                                    Small {
                                        visible: card.state !== "pending"
                                        text: card.state === "accepted" ? (card.when.startsWith("TODAY") ? "✓ ADDED TO TODAY" : "✓ ADDED · " + card.when) : "SKIPPED"
                                        color: card.state === "accepted" ? root.p.success : root.p.faint
                                        font.letterSpacing: 1
                                    }
                                    Row {
                                        visible: card.state === "pending"
                                        spacing: 8
                                        Key {
                                            label: "ACCEPT"
                                            filled: card.focused
                                            onPressed: root.acceptCard(card.index)
                                        }
                                        Key {
                                            label: "EDIT"
                                            onPressed: root.editing = card.index
                                        }
                                        Key {
                                            label: "SKIP"
                                            onPressed: root.skipCard(card.index)
                                        }
                                    }
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 14
                            Small {
                                text: "TONIGHT 40 MIN"
                            }
                            Rectangle {
                                id: budget
                                Layout.fillWidth: true
                                height: 6
                                color: root.p.border
                                readonly property int used: (root.revision, root.budgetUsed())
                                readonly property int proposed: (root.revision, cardsModel.count, root.focusCard, root.budgetProposed())
                                Rectangle {
                                    width: parent.width * Math.min(budget.used, 40) / 40
                                    height: 6
                                    color: root.p.accent
                                    Behavior on width {
                                        NumberAnimation {
                                            duration: 300
                                        }
                                    }
                                }
                                Rectangle {
                                    x: parent.width * Math.min(budget.used, 40) / 40
                                    width: parent.width * Math.max(0, Math.min(budget.proposed, 40 - budget.used)) / 40
                                    height: 6
                                    color: root.p.line
                                }
                            }
                            Small {
                                text: budget.used + " PLANNED · " + budget.proposed + " PROPOSED · " + (budget.used + budget.proposed > 40 ? (budget.used + budget.proposed - 40) + " OVER" : (40 - budget.used - budget.proposed) + " FREE")
                                color: budget.used + budget.proposed > 40 ? root.p.hi : root.p.faint
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: 46
                            color: root.p.surface
                            border.color: planInput.activeFocus ? root.p.accent : root.p.line
                            radius: 2
                            Glow {
                                id: planPrompt
                                x: 16
                                anchors.verticalCenter: parent.verticalCenter
                                text: "❯"
                                font.pixelSize: 18
                                color: root.p.hi
                            }
                            TextInput {
                                id: planInput
                                anchors.left: planPrompt.right
                                anchors.leftMargin: 12
                                anchors.right: parent.right
                                anchors.rightMargin: 90
                                anchors.verticalCenter: parent.verticalCenter
                                font.family: root.crt
                                font.pixelSize: 24
                                color: root.p.text
                                cursorDelegate: Rectangle {
                                    width: 11
                                    color: root.p.accent
                                    visible: planInput.activeFocus
                                }
                                Keys.onReturnPressed: {
                                    root.send(text);
                                    text = "";
                                    keyScope.forceActiveFocus();
                                }
                                Keys.onEscapePressed: keyScope.forceActiveFocus()
                                Glow {
                                    visible: planInput.text === "" && !planInput.activeFocus
                                    text: "ask for more, or say what changed  (i)"
                                    font.family: root.crt
                                    font.pixelSize: 24
                                    color: root.p.faint
                                    glowing: false
                                }
                            }
                            Small {
                                anchors.right: parent.right
                                anchors.rightMargin: 16
                                anchors.verticalCenter: parent.verticalCenter
                                text: "SEND ⏎"
                                color: root.p.hi
                            }
                        }
                    }
                }
            }
        }
    }
}
