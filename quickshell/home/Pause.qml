import Quickshell
import Quickshell.Wayland
import Quickshell.Services.Mpris
import QtQuick
import QtQuick.Layouts

// The pause before a site (ADR 0021): a sunset of six seconds while something is planned, then the site is there again.
// Of the window in front only this is looked at: whether a browser title is that of a site he chose.
Scope {
    id: pause
    required property var panel  // shell.qml
    readonly property int length: panel.checked ? 20000 : 6000  // a busy computer needs longer to look at it
    readonly property int visit: 300000  // away for less than this, it is still the same visit
    readonly property var front: ToplevelManager.activeToplevel
    readonly property string site: front && panel.viewData ? siteOf(front.appId, front.title) : ""
    readonly property alias window: window
    property string was: ""       // the site in front until now
    property double away: 0       // for how long it had not been in front
    property var seen: ({})       // site -> when it was last in front
    property var asked: ({})      // site -> what was planned when the pause last came up: once for each thing and visit
    property var quiet: ({})      // site -> until when he said he is intentional
    property string asking: ""    // the site the pause stands before; "" = no pause
    property var rows: []         // what is planned for now
    property double began: 0
    property real gone: 0         // 0 to 1
    function siteOf(app, title) {
        if (!/zen|firefox|chrom|brave/i.test(app)) return "";
        let page = (title || "").replace(/\s[—–-]\s[^—–-]*(Zen|Firefox|Chromium|Chrome|Brave)[^—–-]*$/, "");
        return Object.keys(panel.viewData.pause_sites).find(name => new RegExp(panel.viewData.pause_sites[name]).test(page)) || "";
    }
    onSiteChanged: {
        if (was !== "") seen = Object.assign({}, seen, {[was]:Date.now()});
        if (asking !== "" && site !== asking) finish("left");
        was = site; begins.stop();
        if (site !== "") { away = Date.now() - (seen[site] || 0); arrived.restart() }
    }
    Timer { id: arrived; interval: 250; onTriggered: pause.look() }  // a title comes in pieces
    Timer { id: begins; onTriggered: { pause.away = 0; pause.look() } }  // the next planned thing begins while the site is in front
    function look() {
        let here = site;
        if (here === "" || asking !== "") return;
        panel.callHome(["pause", here], null, "", r => {
            if (!r.ok || site !== here || asking !== "") return;
            if (r.next > 0) { begins.interval = r.next * 1000 + 500; begins.restart() }
            let things = r.now.map(row => row.id + row.until).join();
            if (things === "" || panel.shown || Date.now() < (quiet[here] || 0) || (things === asked[here] && away < visit)) return;
            asked = Object.assign({}, asked, {[here]:things});
            rows = r.now; asking = here; began = Date.now(); gone = 0;
        });
    }
    Timer {
        interval: 100; repeat: true; running: pause.asking !== ""
        onTriggered: { pause.gone = Math.min(1, (Date.now() - pause.began) / pause.length); if (pause.gone === 1) pause.finish("waited") }
    }
    function finish(choice) {
        let here = asking;
        if (choice === "intentional") quiet = Object.assign({}, quiet, {[here]:Date.now() + 1000 * Math.max(...rows.map(r => r.seconds))});
        seen = Object.assign({}, seen, {[here]:Date.now()});
        asking = "";
        panel.callHome(["paused", here, choice], null, "", () => {});
    }
    function begin(row) {
        for (let p of Mpris.players.values) if (p.isPlaying && p.canPause && /zen|firefox|chrom|brave/i.test(p.identity + p.dbusName)) p.pause();
        finish("started"); panel.action(row.verb, row.verb === "back" ? null : row);
    }
    function paint(k) {
        const W = 240, H = 135, sunX = W / 2, sunY = 36 + k * 62;
        let lines = [];
        for (let y = 0; y < H; y++) lines.push(new Array(W));
        for (let x = 0; x < W; x++) {
            const far = 86 + Math.round(8 * Math.sin(x / 13 + 1) + 5 * Math.sin(x / 5.5 + 2)), near = 108 + Math.round(6 * Math.sin(x / 23) + 3 * Math.sin(x / 7 + 1));
            for (let y = 0; y < H; y++) {
                const d = Math.hypot(x - sunX, y - sunY);
                lines[y][x] = y >= near ? Pixels.shade(.4, x, y) : y >= far ? Pixels.shade(1.9 + (y === far ? 1.4 : 0) - (y - far) / 18, x, y)
                    : d < 11 ? 8 : Pixels.shade(Math.max(.4, (6.6 - k * 2.8) * Math.exp(-(d - 11) / 38) + y / H * 1.8), x, y);
            }
        }
        return Pixels.picture(lines);
    }
    PanelWindow {
        id: window
        visible: pause.asking !== ""
        screen: pause.front && pause.front.screens.length ? pause.front.screens[0] : pause.panel.screenForFocus("")
        anchors { top: true; bottom: true; left: true; right: true }
        exclusionMode: ExclusionMode.Ignore; color: Theme.p.bg
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
        Image { anchors.fill: parent; smooth: false; cache: false; fillMode: Image.PreserveAspectCrop; source: window.visible ? pause.paint(Theme.reducedMotion ? .5 : pause.gone) : "" }
        ColumnLayout {
            anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: parent.height * .1 } spacing: 4
            Glow { Layout.alignment: Qt.AlignHCenter; text: pause.asking; size: 42; color: Theme.p.hi }
            Glow { Layout.alignment: Qt.AlignHCenter; text: "opens by itself in " + Math.max(1, Math.ceil((1 - pause.gone) * pause.length / 1000)); size: 24; color: Theme.p.read }
        }
        ColumnLayout {
            anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: parent.height * .07 } spacing: 10
            Repeater {
                model: pause.rows
                ColumnLayout {
                    id: row; required property var modelData
                    Layout.alignment: Qt.AlignHCenter; spacing: 6
                    Small { Layout.alignment: Qt.AlignHCenter; color: Theme.p.read; text: "NOW, UNTIL " + row.modelData.until + (row.modelData.opens ? " · OPENS " + row.modelData.opens.toUpperCase() : "") }
                    Key { Layout.alignment: Qt.AlignHCenter; Layout.minimumWidth: 420; big: true; filled: true; label: (row.modelData.verb === "back" ? "BACK TO " : "") + pause.panel.shorter(row.modelData.title, 44); onPressed: pause.begin(row.modelData) }
                }
            }
            Rectangle {
                Layout.alignment: Qt.AlignHCenter; Layout.topMargin: 4; implicitWidth: meant.implicitWidth; implicitHeight: meant.implicitHeight; color: Theme.p.bg
                Key { id: meant; big: true; label: "I'M INTENTIONAL"; onPressed: pause.finish("intentional") }
            }
            Rectangle {
                Layout.alignment: Qt.AlignHCenter; implicitWidth: enough.implicitWidth; implicitHeight: enough.implicitHeight; color: Theme.p.bg
                Key { id: enough; label: "NOT TODAY ANY MORE"; onPressed: pause.finish("off") }
            }
        }
    }
}
