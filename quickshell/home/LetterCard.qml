import QtQuick
import QtQuick.Layouts

// A letter whose day has come (docs/features/letters.md), under the one task of NOW. It asks once how it turned out.
Loader {
    id: card
    required property var row    // as the engine gives it: {id, text, made, size, sure, between}
    property int others: 0       // more letters that wait to be opened
    property bool open: false
    signal broken()              // OPEN IT was pressed
    signal turned(string end)
    Layout.fillWidth: true
    sourceComponent: open ? letter : envelope
    Component {
        id: envelope
        RowLayout {
            spacing: 18
            Image { Layout.preferredWidth: 126; Layout.preferredHeight: 90; smooth: false; source: LetterArt.sealed(40, 28, card.row.size) }
            ColumnLayout {
                spacing: 8
                Glow { text: "A letter from you, " + Days.dayMonth(card.row.made); size: 26; color: Theme.p.hi }
                RowLayout { spacing: 14; Key { label: "OPEN IT"; letter: "i"; onPressed: card.broken() } Small { visible: card.others > 0; text: card.others + (card.others === 1 ? " more waits" : " more wait") } }
            }
            Item { Layout.fillWidth: true }
        }
    }
    Component {
        id: letter
        Rectangle {
            implicitHeight: words.implicitHeight + 32; radius: 2; color: Theme.p.surface; border.color: Theme.p.control
            RowLayout {
                id: words; x: 18; y: 16; width: parent.width - 36; spacing: 20
                Image { Layout.alignment: Qt.AlignTop; Layout.preferredWidth: 108; Layout.preferredHeight: 102; smooth: false; source: LetterArt.open }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 6
                    Small { text: (Days.dayMonth(card.row.made) + " · " + card.row.sure).toUpperCase() }
                    Glow { text: "I expect that…"; size: 20; color: Theme.p.hi }
                    Glow { Layout.fillWidth: true; wrapMode: Text.Wrap; text: card.row.text; size: 30; color: Theme.p.hi }
                    Told { visible: !!card.row.between; text: "What could come between: " + card.row.between }
                    Glow { Layout.topMargin: 6; text: "How did it turn out?"; size: 20; color: Theme.p.hi }
                    RowLayout {
                        spacing: 8
                        Key { label: "IT HAPPENED"; letter: "y"; onPressed: card.turned("yes") }
                        Key { label: "IT DIDN’T"; letter: "n"; onPressed: card.turned("no") }
                        Quiet { Layout.leftMargin: 8; label: "too early"; onPressed: card.turned("early") }
                        Quiet { Layout.leftMargin: 8; label: "never mind"; onPressed: card.turned("never") }
                    }
                }
            }
        }
    }
}
