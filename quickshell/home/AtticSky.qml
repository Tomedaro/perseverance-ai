import QtQuick

// Outside: every thought as a star, the oldest on the left, now on the right. What has been ruled out is only faint.
Item {
    id: sky
    required property var attic  // AtticRoom.qml
    readonly property var rows: attic.view.rows
    readonly property int unit: AtticArt.unit
    readonly property real now: Date.now() / 1000
    readonly property real first: Math.min(now - 30 * 86400, rows.length ? rows[rows.length - 1].at : now)  // a month at least
    readonly property var lit: attic.alive
    readonly property var named: lit.length <= 7 ? lit : []
    function place(r) { return [Math.round(10 + (r.at - first) / (now - first) * 268), Math.round(22 + AtticArt.seed(r.id) * 104)] }
    // Names stand beside their stars, on the nearest free line.
    readonly property var names: {
        let used = [];
        return named.slice().sort((a, b) => place(a)[1] - place(b)[1]).map(r => {
            let p = place(r), left = p[0] > 180, x = p[0] * unit + (left ? -300 : 14), y = p[1] * unit - 14;
            while (used.some(u => Math.abs(u[1] - y) < 42 && Math.abs(u[0] - x) < 296)) y += 14;
            used.push([x, y]); return {row:r, x:Math.max(4, x), y:y, left:left};
        });
    }
    readonly property var months: {
        let found = [], d = new Date(first * 1000); d = new Date(d.getFullYear(), d.getMonth(), 1);
        for (; d.getTime() / 1000 < now; d = new Date(d.getFullYear(), d.getMonth() + 1, 1)) found.push(d);
        return found.filter((_, i) => i % Math.ceil(found.length / 14) === 0);
    }
    Image {
        anchors.fill: parent; smooth: false; cache: false; retainWhileLoading: true
        source: { let on = sky.lit; return AtticArt.sky(sky.rows.map(r => sky.place(r).concat([on.includes(r), r.lead !== ""]))) }
    }
    MouseArea {  // the nearest lit star
        anchors.fill: parent; cursorShape: Qt.PointingHandCursor
        onClicked: event => {
            let near = null, best = 20;
            for (let r of sky.lit) { let p = sky.place(r), d = Math.hypot(p[0] * sky.unit + 3 - event.x, p[1] * sky.unit + 3 - event.y); if (d < best) { best = d; near = r } }
            if (near) sky.attic.open(near);
        }
    }
    Repeater {
        model: sky.names
        Rectangle {
            id: tag; required property var modelData
            x: modelData.x; y: modelData.y; width: Math.min(290, name.implicitWidth + 18); height: 40; color: "#e60c0a04"; border.color: tagArea.containsMouse ? Theme.p.hi : Theme.p.line
            Glow { id: name; x: 9; y: 3; width: Math.min(implicitWidth, 272); elide: Text.ElideRight; size: 19; color: Theme.p.hi; text: sky.attic.called(tag.modelData.row) }
            Small { x: 9; anchors.bottom: parent.bottom; anchors.bottomMargin: 3; font.pixelSize: 10; text: tag.modelData.row.when + " · " + tag.modelData.row.from }
            MouseArea { id: tagArea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: sky.attic.open(tag.modelData.row) }
        }
    }
    Repeater {
        model: sky.months
        Item {
            id: month; required property var modelData
            readonly property string key: Qt.formatDate(modelData, "yyyy-MM")
            readonly property bool any: sky.rows.some(r => Qt.formatDate(Clues.date(r), "yyyy-MM") === key)
            x: Math.max(4, sky.unit * (10 + (modelData.getTime() / 1000 - sky.first) / (sky.now - sky.first) * 268)); y: 500; width: monthName.implicitWidth + 8; height: 24
            Glow { id: monthName; anchors.centerIn: parent; size: 18; text: month.modelData.toLocaleDateString(Qt.locale("en_GB"), "MMM").toUpperCase(); glowing: sky.attic.month === month.key; color: sky.attic.month === month.key ? Theme.p.hi : month.any ? Theme.p.muted : Theme.p.faint }
            MouseArea { anchors.fill: parent; enabled: month.any; cursorShape: Qt.PointingHandCursor; onClicked: sky.attic.month = sky.attic.month === month.key ? "" : month.key }
        }
    }
    Row {
        x: 12; y: 10; spacing: 16
        Quiet { letter: "⏎"; label: "back inside"; onPressed: sky.attic.outside = false }
        Small { anchors.verticalCenter: parent.verticalCenter; font.pixelSize: 12; text: sky.lit.length === sky.rows.length ? sky.rows.length + " thoughts" : sky.lit.length + " of " + sky.rows.length + " still shine" }
    }
}
