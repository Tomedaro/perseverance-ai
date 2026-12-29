# The house

His vault as a house at night, in Obsidian on the laptop and the phone: a small plugin of our own, `obsidian/house/`. It opens when Obsidian starts. It is for arriving and tidying; for lists and reading there is Notebook Navigator, which it opens at the right folder. The folders of the Workshop open in Obsidian's own file list, because Navigator hides them and says nothing.

|Room|Folder|What it shows|
|---|---|---|
|Desk|`Desk`|A paper for each note, browner the longer it has not been changed|
|Library, under the roof|`Library`|A shelf for each folder, a book for each note. Bright ones were changed in the last 45 days|
|Me, Workshop|the same names|Their notes, or folders|
|The fire|`Perseverance/Goals.md`|A flame for each goal. High when a task of the project with the goal's name was finished lately; a project chosen in the panel is not known here|
|The sky|the daily notes, where Obsidian keeps them|The last two weeks, and the moon of tonight|

- **Dragging a paper to a shelf moves the note.** So does a press on the paper and on a shelf's name, and dropping a note from a list of Obsidian on a shelf. Obsidian moves it, so links follow.
- **LET GO** puts a paper into Obsidian's trash. **UNDO** takes back the last move or LET GO, with the same bytes and dates.
- **Typing** lights up the room and the book. Enter opens the first one, or starts a note on the Desk when nothing has that name.
- **The cat** brings one note a day that has not been changed for 90 days, from the Library or the Desk, and not one of the last 90 it brought. After an answer it sleeps by the fire until tomorrow. It can be switched off.
- Nothing is sent, no model is asked, and nothing changes without a press. Its settings and what the cat brought are in the plugin's own `data.json`, on each device.

Decided in [ADR 0022](../adr/0022-the-house.md).

## The rooms

`obsidian/signs.css` draws the signs in the file lists. Greek letters as pictures: Desk is praxis, Library theoria, Workshop techne, Days chronos, Me psyche, Perseverance karteria. The names stay plain, because `Perseverance` is a path the phone and the panel rely on.

## Changing it

- `bash dev/house-check.sh /tmp/house` tries it in the installed Obsidian, hidden, on a made-up vault: mouse, finger, undo, thirty shelves, a phone's width. The gate cannot, because it has no Obsidian. Run it after every change.
- `bash obsidian/install.sh` puts it into the vault. Raise `version` in `manifest.json` first: the phone compares it.
- `.obsidian` does not sync. The installer therefore leaves a copy and the names of the folders in `Workshop/Phone setup/Obsidian`. The phone gets both with its [updates](../../phone-catch/README.md#updates), so run `phone-catch/publish.py` too. Until that has been seen to work there, the older way stays: the plugin on the phone offers to take them.

On trial until 19 January 2027. It has failed if the Desk holds more papers then than on 29 December, when there were thirteen, or if he closes the house without using it.
