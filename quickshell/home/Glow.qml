import QtQuick
import QtQuick.Effects

Text {
    id: t
    property real glow: 0.4
    property bool glowing: true
    property int size: 20  // as VT323 shows it; see Theme.face
    font.family: Theme.face(text); font.pixelSize: Theme.px(text, size)
    color: Theme.p.text; textFormat: Text.PlainText; renderType: Text.NativeRendering
    layer.enabled: glowing
    layer.effect: MultiEffect { shadowEnabled: true; shadowColor: Theme.p.glow; shadowOpacity: 0.55; shadowBlur: t.glow; blurMax: 20; autoPaddingEnabled: true }
    Behavior on color { enabled: !Theme.reducedMotion; ColorAnimation { duration: 260 } }
}
