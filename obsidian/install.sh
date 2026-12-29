#!/usr/bin/env bash
# Puts the house and the signs of the rooms into the vault, and a copy for the phone, whose `.obsidian` does not sync.
#   install.sh [VAULT]      Obsidian must be closed: it writes its own settings when it stops.
# To take it out: switch the plugin off in Obsidian and delete its folder.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd) vault=${1:-$HOME/Sync/Perseverance.Gu}
own=$vault/.obsidian phone="$vault/Workshop/Phone setup/Obsidian"
[[ -d $own ]] || { echo "There is no vault in $vault" >&2; exit 1; }
if [[ -z ${1:-} ]] && pgrep -u "$USER" -f 'obsidian.*app\.asar|/obsidian-[^/]*/' >/dev/null; then echo "Close Obsidian first." >&2; exit 1; fi
for to in "$own" "$phone"; do
  mkdir -p "$to/plugins/perseverance-house" "$to/snippets"
  cp "$here"/house/{manifest.json,main.js,styles.css} "$to/plugins/perseverance-house/"
  cp "$here/signs.css" "$to/snippets/perseverance-signs.css"
done
python3 - "$own" "$phone" <<'E'
import json, pathlib, sys
own, phone = map(pathlib.Path, sys.argv[1:])
def add(file, change):
    path = own / file
    data = json.loads(path.read_text()) if path.exists() else ([] if file == "community-plugins.json" else {})
    if change(data):
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
add("community-plugins.json", lambda d: "perseverance-house" not in d and not d.append("perseverance-house"))
def snippet(d):
    on = d.setdefault("enabledCssSnippets", [])
    return "perseverance-signs" not in on and not on.append("perseverance-signs")
add("appearance.json", snippet)
read = lambda name: json.loads((own / name).read_text()) if (own / name).exists() else {}
app = read("app.json")
(phone / "folders.json").write_text(json.dumps({
    "app": {k: app[k] for k in ("newFileLocation", "newFileFolderPath", "attachmentFolderPath", "alwaysUpdateLinks", "trashOption") if k in app},
    "daily-notes": read("daily-notes.json"), "templates": read("templates.json")}, ensure_ascii=False, indent=2) + "\n")
E
cat >"$phone/On the phone.md" <<'E'
# The house on the phone

Once, after this folder has arrived:

1. In a file manager that shows hidden files, open this folder. Copy `plugins` and `snippets` into the folder `.obsidian` at the top of the vault. Let them join the folders there.
2. In Obsidian: *Settings → Community plugins*. Allow them if asked, refresh the list, and switch **Perseverance House** on.
3. In its settings press **Use them** beside *Use the folders of the laptop*. New notes, daily notes and pictures then go to the same rooms.
4. *Settings → Appearance → CSS snippets*: switch **perseverance-signs** on for the signs in the file list.

When a newer house arrives from the laptop, the phone says so. One press in its settings takes it.
E
echo "Installed in $vault"
