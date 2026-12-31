import QtQuick

// Two wheels, a saddle and a handlebar; the rest he draws. `real`: a real one over it. Points are in a field of 820 by 300.
Canvas {
    id: paper
    property bool real: false
    property var strokes: []  // his lines, each a list of points
    property var current: []  // the one being drawn
    readonly property real scale1: height / 300
    readonly property real aside: (width - 820 * scale1) / 2
    function less() { strokes = strokes.slice(0, -1) }
    function line(p, points, color, wide) {
        p.strokeStyle = color; p.lineWidth = wide; p.beginPath(); p.moveTo(points[0][0], points[0][1]);
        for (const q of points.length > 1 ? points.slice(1) : [[points[0][0] + .5, points[0][1]]]) p.lineTo(q[0], q[1]);
        p.stroke();
    }
    function ring(p, x, y, r, color, wide) { p.strokeStyle = color; p.lineWidth = wide; p.beginPath(); p.arc(x, y, r, 0, 2 * Math.PI); p.stroke() }
    onStrokesChanged: requestPaint()
    onRealChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onPaint: {
        const p = getContext("2d");
        p.reset(); p.fillStyle = Theme.p.surface; p.fillRect(0, 0, width, height);
        p.translate(aside, 0); p.scale(scale1, scale1); p.lineCap = "round"; p.lineJoin = "round";
        for (const x of [255, 565]) { ring(p, x, 205, 76, Theme.p.line, 5); ring(p, x, 205, 4, Theme.p.control, 4) }
        line(p, [[318, 62], [368, 62]], Theme.p.control, 9); line(p, [[500, 48], [538, 48], [552, 60]], Theme.p.control, 6);
        for (const points of strokes.concat(current.length ? [current] : [])) line(p, points, real ? Theme.p.muted : Theme.p.hi, 4);
        if (!real) return;
        for (const l of [[[565, 205], [522, 74], [516, 50]], [[526, 88], [352, 88]], [[342, 62], [352, 88], [385, 205]], [[530, 102], [385, 205]], [[255, 205], [385, 205]], [[255, 205], [352, 88]], [[372, 232], [398, 178]]]) line(p, l, "#ffdc8a", 4);
        for (const l of [[[385, 185], [255, 195]], [[385, 225], [255, 215]]]) line(p, l, "#ffdc8a", 2);
        for (const l of [[[362, 234], [382, 234]], [[388, 176], [408, 176]]]) line(p, l, "#ffdc8a", 5);
        ring(p, 385, 205, 20, "#ffdc8a", 3); ring(p, 255, 205, 10, "#ffdc8a", 3);
    }
    Rectangle { anchors.fill: parent; color: "transparent"; border.color: Theme.p.line }
    MouseArea {
        anchors.fill: parent; enabled: !paper.real; preventStealing: true; cursorShape: Qt.CrossCursor
        function at(mouse) { return [(mouse.x - paper.aside) / paper.scale1, mouse.y / paper.scale1] }
        onPressed: mouse => { paper.current = [at(mouse)]; paper.requestPaint() }
        onPositionChanged: mouse => { if (paper.current.length) { paper.current.push(at(mouse)); paper.requestPaint() } }
        onReleased: { if (paper.current.length) { const drawn = paper.current; paper.current = []; paper.strokes = paper.strokes.concat([drawn]) } }
        onCanceled: { paper.current = []; paper.requestPaint() }
    }
}
