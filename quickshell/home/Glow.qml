import QtQuick
import QtQuick.Effects

Text {
    id: t
    property real glow: 0.4
    property bool glowing: true
    color: Theme.p.text; textFormat: Text.PlainText; renderType: Text.NativeRendering
    layer.enabled: glowing
    layer.effect: MultiEffect { shadowEnabled: true; shadowColor: Theme.p.glow; shadowOpacity: 0.55; shadowBlur: t.glow; blurMax: 20; autoPaddingEnabled: true }
    Behavior on color { enabled: !Theme.reducedMotion; ColorAnimation { duration: 260 } }
}
