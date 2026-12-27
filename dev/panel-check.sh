#!/usr/bin/env bash
set -euo pipefail
if [[ ${PANEL_CHECK_IN_NIX:-} != 1 ]]; then
  export PANEL_CHECK_IN_NIX=1
  exec nix shell nixpkgs#sway nixpkgs#grim nixpkgs#quickshell nixpkgs#wtype nixpkgs#wlrctl nixpkgs#bubblewrap -c bash "$0" "$@"
fi
root=$(cd "$(dirname "$0")/.." && pwd)
out=$(mkdir -p "${1:?usage: panel-check.sh OUTPUT_DIR}" && cd "$1" && pwd)
tmp=$(mktemp -d)
chmod 700 "$tmp"
cleanup() { kill "${qs_pid:-}" "${sway_pid:-}" 2>/dev/null || true; wait 2>/dev/null || true; rm -rf "$tmp"; }
trap cleanup EXIT
trap 'echo "FAIL: panel check (line $LINENO)" >&2' ERR
export XDG_RUNTIME_DIR="$tmp" WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 WLR_RENDERER=pixman QT_QPA_PLATFORM=wayland
unset HYPRLAND_INSTANCE_SIGNATURE
printf 'output HEADLESS-1 resolution 1920x1080 scale 1\nseat * hide_cursor 0\n' > "$tmp/sway.conf"
sway -c "$tmp/sway.conf" >"$tmp/sway.log" 2>&1 & sway_pid=$!
for ((i=0;i<100;i++)); do socket=$(find "$tmp" -maxdepth 1 -name 'wayland-*' -type s -print -quit); [[ -n "$socket" ]] && break; sleep .1; done
export WAYLAND_DISPLAY="${socket##*/}"
export PERSEVERANCE_HOME_CMD="$root/tests/panel/fake-home" PERSEVERANCE_PLAN_CMD=/bin/true
vt323=$(nix build --no-link --print-out-paths --inputs-from "$root" nixpkgs#vt323)  # the font the panel package ships
export PERSEVERANCE_VT323="$vt323/share/fonts/truetype/VT323-Regular.ttf"
export FAKE_STATE_FILE="$tmp/fake-state"
export PERSEVERANCE_REDUCED_MOTION=1 FAKE_LOG="$out/argv.log"
: > "$FAKE_LOG"
for state in now choose today empty incomplete crash; do
  export FAKE_STATE=$state
  quickshell -p "$root/quickshell/home" >"$out/$state.log" 2>&1 & qs_pid=$!
  : > "$FAKE_LOG"
  for ((i=0;i<100;i++)); do
    if quickshell ipc -p "$root/quickshell/home" show >"$tmp/ipc.log" 2>&1 && grep -q 'target perseverance' "$tmp/ipc.log"; then break; fi
    if ! kill -0 "$qs_pid" 2>/dev/null; then cat "$out/$state.log"; exit 1; fi
    sleep .1
  done
  quickshell ipc -p "$root/quickshell/home" call perseverance toggleOn HEADLESS-1 5
  for ((i=0;i<50;i++)); do [[ -s "$FAKE_LOG" ]] && break; sleep .1; done
  if [[ ! -s "$FAKE_LOG" ]]; then cat "$tmp/ipc.log" "$out/$state.log"; exit 1; fi
  sleep 1
  grim "$out/$state.png"
  kill "$qs_pid"; wait "$qs_pid" 2>/dev/null || true; qs_pid=
done
export FAKE_STATE=today PERSEVERANCE_PLAN_CMD="$root/tests/panel/fake-plan"
: > "$FAKE_LOG"
quickshell -p "$root/quickshell/home" >"$out/walk.log" 2>&1 & qs_pid=$!
for ((i=0;i<100;i++)); do
  if quickshell ipc -p "$root/quickshell/home" show >"$tmp/ipc.log" 2>&1 && grep -q 'target perseverance' "$tmp/ipc.log"; then break; fi
  sleep .1
done
quickshell ipc -p "$root/quickshell/home" call perseverance toggle
sleep 1
grim "$out/hover-full.png"
grim -g '1250,563 150x50' "$out/hover-before.png"
# Rest the pointer on the first loose end's LET GO. Virtual-pointer motion can arrive late in the
# headless compositor, so nudge it until the row reacts (at most ten tries), then require stability.
wlrctl pointer move -5000 -5000
wlrctl pointer move 1360 583
hovered=0
for ((i=0;i<10;i++)); do
  sleep .4
  grim -g '1250,563 150x50' "$out/hover-1.png"
  if ! cmp -s "$out/hover-before.png" "$out/hover-1.png"; then hovered=1; break; fi
  wlrctl pointer move $(( i % 2 ? -1 : 1 )) 0
done
grim -c "$out/hover-after.png"
if (( ! hovered )); then echo 'FAIL: hover buttons did not appear'; exit 1; fi
for n in 2 3; do sleep .3; grim -g '1250,563 150x50' "$out/hover-$n.png"; done
cmp "$out/hover-1.png" "$out/hover-2.png"
cmp "$out/hover-2.png" "$out/hover-3.png"
wlrctl pointer move -5000 -5000
(
  for needle in '["start","task:kit"]' '["start","task:plain"]' '["open","task:kit"]' '["plan"]' '["open-goals"]'; do
    for ((i=0;i<150;i++)); do grep -Fxq "$needle" "$FAKE_LOG" && break; sleep .1; done
    sleep .3
    quickshell ipc -p "$root/quickshell/home" call perseverance toggle
  done
) & reopen_pid=$!
wtype -k F13 -s 2000 -k Return -s 2000 -k Down -k Down -k Return -s 2000 -k o -s 2000 \
  -k Down -k Down -k Down -k l -s 1000 -k u -s 1000 \
  -k 1 -k 2 -k 3 -k 0 -k p -s 2000 -k g -s 2000 -k Escape
wait "$reopen_pid"
sleep .5
cat >"$tmp/expected" <<'EOF'
["view"]
["view"]
["start","task:kit"]
["view"]
["view"]
["start","task:plain"]
["view"]
["view"]
["open","task:kit"]
["view"]
["let-go","task:loose1"]
["view"]
["undo-let-go","task:loose1"]
["view"]
["plan"]
["view"]
["open-goals"]
["view"]
EOF
if ! diff -u "$tmp/expected" "$FAKE_LOG"; then echo 'FAIL: keyboard argv mismatch'; exit 1; fi
stale=$(FAKE_LOG="$tmp/stale.log" "$root/tests/panel/fake-home" open task:stale)
if [[ $stale != '{"ok":false,"error":"Unknown or stale row"}' ]]; then echo 'FAIL: stale row accepted'; exit 1; fi
kill "$qs_pid"; wait "$qs_pid" 2>/dev/null || true; qs_pid=

# Listen row (change 0015). Everything above ran without PERSEVERANCE_LISTEN_CMD, so without the row.
export PERSEVERANCE_LISTEN_CMD="$root/tests/panel/fake-listen" LISTEN_LOG="$out/listen-argv.log"
: > "$LISTEN_LOG"
exec {clicks}> >(exec python3 "$root/tests/panel/pointer.py")  # exits when this script does
quickshell -p "$root/quickshell/home" >"$out/listen.log" 2>&1 & qs_pid=$!
for ((i=0;i<100;i++)); do
  if quickshell ipc -p "$root/quickshell/home" show >"$tmp/ipc.log" 2>&1 && grep -q 'target perseverance' "$tmp/ipc.log"; then break; fi
  sleep .1
done
press() { echo "$1 $listen_y" >&"$clicks"; sleep 1.5; }
listen_y=522 starting=611 coming=708 stuck=882
quickshell ipc -p "$root/quickshell/home" call perseverance toggle
sleep 1.5
grim "$out/listen.png"
press $starting                    # play
grim "$out/listen-playing.png"
press $starting                    # stop
press $starting                    # play the next one
press $coming                      # switch
quickshell ipc -p "$root/quickshell/home" call perseverance toggle  # hiding stops it
sleep 1
quickshell ipc -p "$root/quickshell/home" call perseverance toggle
sleep 1
press $stuck                       # fails
grim "$out/listen-failed.png"
cat >"$tmp/expected-listen" <<'EOF'
moments
play starting --after 0
stopped starting
play starting --after 7
stopped starting
play coming back --after 0
stopped coming back
moments
play stuck --after 0
EOF
if ! diff -u "$tmp/expected-listen" "$LISTEN_LOG"; then echo 'FAIL: listen calls mismatch'; exit 1; fi
kill "$qs_pid"; wait "$qs_pid" 2>/dev/null || true; qs_pid=

# Caught section (change 0018): the real engine on a scratch vault, driven by keys.
export PERSEVERANCE_CATCH_CMD="$root/tests/panel/fake-catch" CATCH_LOG="$out/catch-argv.log" CATCH_VAULT="$tmp/vault"
export XDG_STATE_HOME="$tmp/state" FAKE_STATE=empty
: > "$CATCH_LOG"
python3 "$root/tests/panel/catch-vault.py" "$CATCH_VAULT"
quickshell -p "$root/quickshell/home" >"$out/catch.log" 2>&1 & qs_pid=$!
for ((i=0;i<100;i++)); do
  if quickshell ipc -p "$root/quickshell/home" show >"$tmp/ipc.log" 2>&1 && grep -q 'target perseverance' "$tmp/ipc.log"; then break; fi
  sleep .1
done
quickshell ipc -p "$root/quickshell/home" call perseverance toggle
sleep 1.5
grim "$out/catch.png"
wtype -k F13 -s 300 -k Down -k Down -k Down -s 300 -k Return -s 1200  # after today's two: the first thought with an answer
grim "$out/catch-open.png"
wtype -k F13 -s 300 -k Return -s 1200                 # and fold it away
wtype -k F13 -s 300 -k Down -s 200 -k c -s 300 'Why is glass clear? cgl' -s 300 -k Escape -s 300 -k c -s 300 -k Return -s 1500
grim "$out/catch-added.png"

# Plan card (change 0019): open it, move a day on, pick the first time, type another one, add it.
quickshell ipc -p "$root/quickshell/home" call perseverance toggle
sleep .5
quickshell ipc -p "$root/quickshell/home" call perseverance toggle
sleep 1.5
wtype -k F13 -s 300 -k Down -k Down -k Down -k Down -k Down -s 300 -k Return -s 1200
grim "$out/plan-open.png"
wtype -k F13 -s 300 -k Right -s 200 -k t -s 500
grim "$out/plan-picked.png"
echo "905 834" >&"$clicks"; sleep .5
wtype -k F13 -s 300 '10:45' -s 300 -k Return -s 300
grim "$out/plan-typed.png"
wtype -k F13 -s 300 -k a -s 1500
grim "$out/plan-added.png"
church=00000004-0000-4000-8000-000000000000 day=$(date -d '2 days' +%F)
printf 'read 00000001-0000-4000-8000-000000000000\nadd\nread %s\nplan %s %sT1045\n' $church $church "$day" >"$tmp/expected-catch"
if ! diff -u "$tmp/expected-catch" "$CATCH_LOG"; then echo 'FAIL: catch calls mismatch'; exit 1; fi
if ! grep -rqF '"text": "Why is glass clear? cgl"' "$CATCH_VAULT/Perseverance/Catch/thoughts"; then echo 'FAIL: typed thought not saved'; exit 1; fi
if ! grep -qF "scheduled: \"${day}T10:45\"" "$CATCH_VAULT/TaskNotes/Tasks/Go to the Chinese church.md"; then echo 'FAIL: planned task not created'; exit 1; fi
kill "$qs_pid"; wait "$qs_pid" 2>/dev/null || true; qs_pid=

# Plan view (change 0020): the real day engine on a scratch vault, with a scripted model.
mtn=$(nix build --no-link --print-out-paths "$root#mtn" 2>/dev/null)
export PATH="$mtn/bin:$PATH" PERSEVERANCE_DAY_CMD="$root/tests/panel/fake-day" DAY_LOG="$out/day-argv.log" DAY_VAULT="$tmp/day-vault" FAKE_STATE=today
: > "$DAY_LOG"
python3 "$root/tests/panel/day-vault.py" "$DAY_VAULT"
notes() { (cd "$DAY_VAULT" && find Tasks Perseverance -type f -exec sha256sum {} + | sort); }
notes >"$tmp/notes-before"
fresh_view() {  # NAME VIEW: a fresh panel, opened at that view the way the reminders do
  quickshell -p "$root/quickshell/home" >"$out/$1.log" 2>&1 & qs_pid=$!
  for ((i=0;i<100;i++)); do
    if quickshell ipc -p "$root/quickshell/home" show >"$tmp/ipc.log" 2>&1 && grep -q 'target perseverance' "$tmp/ipc.log"; then break; fi
    sleep .1
  done
  # The home view comes first: its clock decides between today and tomorrow.
  quickshell ipc -p "$root/quickshell/home" call perseverance toggle; sleep 1.5
  quickshell ipc -p "$root/quickshell/home" call perseverance "$2" HEADLESS-1 5
  sleep 5
}
fresh_view day planOn
grim "$out/day-draft.png"
notes | cmp - "$tmp/notes-before"
wtype -k F13 -s 300 -k Down -s 200 -k Right -s 400
grim "$out/day-moved.png"
echo "1090 377 1187 377" >&"$clicks"; sleep 1.5                    # drag the second flag to 19:00
grim "$out/day-dragged.png"
wtype -k F13 -s 300 -k w -s 200 'only the evening' -s 200 -k Return -s 2500 -k Escape -s 200 '+' -s 500
grim "$out/day-adding.png"
notes | cmp - "$tmp/notes-before"
wtype -k F13 -s 300 '+' -s 300 -k k -s 2500
grim "$out/day-kept.png"
printf '["draft", ""]\n["draft", "only the evening"]\n["keep", "10:30 Go to the Chinese church", "18:30 Describe your weekend aloud"]\n' >"$tmp/expected-day"
if ! diff -u "$tmp/expected-day" "$DAY_LOG"; then echo 'FAIL: day calls mismatch'; exit 1; fi
if ! grep -qF 'planned: "2026-12-15T18:30"' "$DAY_VAULT/Tasks/Describe your weekend aloud.md"; then echo 'FAIL: the day was not kept'; exit 1; fi
if [[ $(notes | comm -13 "$tmp/notes-before" - | wc -l) != 1 ]]; then echo 'FAIL: more than one note changed'; exit 1; fi
kill "$qs_pid"; wait "$qs_pid" 2>/dev/null || true; qs_pid=
"$PERSEVERANCE_DAY_CMD" undo >/dev/null
notes | cmp - "$tmp/notes-before"
export FAKE_OFFLINE=1
fresh_view day-offline planOn
grim "$out/day-offline.png"
kill "$qs_pid"; wait "$qs_pid" 2>/dev/null || true; qs_pid=
unset FAKE_OFFLINE

# Closing the day (change 0021): one task finished, one loose end that was finished too, then undo.
export FAKE_HOUR=19
: > "$DAY_LOG"
fresh_view evening closeOn
grim "$out/evening.png"
echo "1270 600" >&"$clicks"; sleep 1                                 # TOMORROW
grim "$out/evening-tomorrow.png"
wtype -k F13 -s 300 -k d -s 300 '+' -s 600
grim "$out/evening-adding.png"
notes | cmp - "$tmp/notes-before"
echo "670 623" >&"$clicks"; sleep 1                                  # the first loose end
grim "$out/evening-added.png"
notes | cmp - "$tmp/notes-before"
wtype -k F13 -s 300 -k k -s 2500
grim "$out/evening-closed.png"
printf '["close", "done: Go to the Chinese church", "done: Describe your weekend aloud"]\n' >"$tmp/expected-day"
if ! diff -u "$tmp/expected-day" "$DAY_LOG"; then echo 'FAIL: closing calls mismatch'; exit 1; fi
if [[ $(grep -lF 'completedDate: "2026-12-15"' "$DAY_VAULT"/Tasks/*.md | wc -l) != 2 ]]; then echo 'FAIL: the tasks were not marked done'; exit 1; fi
if [[ $(notes | comm -13 "$tmp/notes-before" - | wc -l) != 2 ]]; then echo 'FAIL: other notes changed'; exit 1; fi
echo "1370 397" >&"$clicks"; sleep 3                                 # UNDO
grim "$out/evening-undone.png"
notes | cmp - "$tmp/notes-before"
wtype -k F13 -s 300 -k e -s 3000 -k k -s 2500                        # closing with nothing marked writes nothing
notes | cmp - "$tmp/notes-before"
echo "1282 397" >&"$clicks"; sleep 5                                 # PLAN TOMORROW
grim "$out/evening-next.png"
printf '["undo"]\n["close"]\n["draft", ""]\n' >>"$tmp/expected-day"
if ! diff -u "$tmp/expected-day" "$DAY_LOG"; then echo 'FAIL: calls after closing mismatch'; exit 1; fi
kill "$qs_pid"; wait "$qs_pid" 2>/dev/null || true; qs_pid=
export FAKE_HOUR=0
fresh_view evening-late closeOn
grim "$out/evening-late.png"
kill "$qs_pid"; wait "$qs_pid" 2>/dev/null || true; qs_pid=

# Goals (change 0022): the real home engine; choose a project, take a heading out of the goals and bring it back.
export PERSEVERANCE_HOME_CMD="$root/tests/panel/real-home" FAKE_HOUR=8
unset PERSEVERANCE_CATCH_CMD PERSEVERANCE_LISTEN_CMD
links="$XDG_STATE_HOME/perseverance-ai/home/goal-links.json"
linked() { python3 -c 'import json,sys; sys.exit(json.load(open(sys.argv[1])) != json.loads(sys.argv[2]))' "$links" "$1" || { echo "FAIL: goal links are not $1"; exit 1; }; }
printf '# Goals\n## Speak French at work\n## Constraints\n# Around the goals\n## Open questions\n' >"$DAY_VAULT/Perseverance/Goals.md"
notes >"$tmp/notes-before"
fresh_view goals toggleOn                                            # opened and hidden again: only home is needed
quickshell ipc -p "$root/quickshell/home" call perseverance toggle; sleep 3
grim "$out/goals.png"
echo "560 801" >&"$clicks"; sleep 1.5                                # the first goal's projects
echo "727 808" >&"$clicks"; sleep 2.5                                # French on
grim "$out/goals-linked.png"
linked '{"Speak French at work": ["French"]}'
echo "727 808" >&"$clicks"; sleep 2.5                                # and off
linked '{"Speak French at work": []}'
echo "560 905" >&"$clicks"; sleep 1.5                                # the second one
echo "812 893" >&"$clicks"; sleep 2.5                                # NOT A GOAL
grim "$out/goals-hidden.png"
linked '{"Speak French at work": [], "Constraints": null}'
echo "830 865" >&"$clicks"; sleep 2.5                                # bring it back
grim "$out/goals-back.png"
linked '{"Speak French at work": [], "Constraints": []}'
notes | cmp - "$tmp/notes-before"
kill "$qs_pid"; wait "$qs_pid" 2>/dev/null || true; qs_pid=

# Resume (change 0023): start, stop with a line, undo, go back, continue, close the day and return the next morning.
export XDG_STATE_HOME="$tmp/resume-state" HOME_LOG="$out/home-calls.log"  # the sections above closed this day
place="$XDG_STATE_HOME/perseverance-ai/home/resume.json"
: >"$HOME_LOG"
printf '# Goals\n## Speak French at work\n' >"$DAY_VAULT/Perseverance/Goals.md"
notes >"$tmp/notes-before"
left() { python3 -c '
import json, sys
state = json.load(open(sys.argv[1]))
found = [state["on"] and state["on"]["id"].split("/")[1], {k.split("/")[1]: v["line"] for k, v in state["places"].items()}]
sys.exit(found != json.loads(sys.argv[2]))' "$place" "$1" || { echo "FAIL: the place is not $1"; exit 1; }; }
church='Go to the Chinese church.md'
over() { kill "$qs_pid"; wait "$qs_pid" 2>/dev/null || true; qs_pid=; }
export FAKE_NOW=2026-12-15T10:32
fresh_view resume-start toggleOn; quickshell ipc -p "$root/quickshell/home" call perseverance toggle; sleep 3
wtype -k F13 -s 300 -k Return -s 2500; over                          # START: a fresh workspace, and no note is opened
left "[\"$church\", {}]"
export FAKE_NOW=2026-12-15T10:50
# The packaged panel and launcher script, as Super+N uses them.
panel=$(nix build --no-link --print-out-paths "$root#panel" 2>/dev/null)
quickshell -p "$panel/share/perseverance/home" >"$out/resume-packaged.log" 2>&1 & qs_pid=$!
sleep 3; "$panel/bin/perseverance-panel-toggle" card; sleep 1        # the started task's card, so home is not needed
grim "$out/resume-card.png"
"$panel/bin/perseverance-panel-toggle" HEADLESS-1 5 resume; sleep 4
wtype -k F13 -s 300 'from the package' -s 200 -k Return -s 2500; over
left "[null, {\"$church\": \"from the package\"}]"
"$PERSEVERANCE_HOME_CMD" undo-place >/dev/null
if "$panel/bin/perseverance-panel-toggle" card; then echo 'FAIL: a card without a panel'; exit 1; fi
fresh_view resume-stop resumeOn                                      # its own shortcut asks at once
grim "$out/resume-asked.png"
wtype -k F13 -s 300 'snc: ask about the choir' -s 200 -k Return -s 2500   # letters that are shortcuts stay text
grim "$out/resume-saved.png"
left "[null, {\"$church\": \"snc: ask about the choir\"}]"
echo "1369 491" >&"$clicks"; sleep 2.5                               # UNDO
left "[\"$church\", {}]"
wtype -k F13 -s 300 -k n -s 2500                                     # back to it
quickshell ipc -p "$root/quickshell/home" call perseverance toggle; sleep 3
wtype -k F13 -s 300 -k s -s 500 'Ask about the choir' -s 200 -k Return -s 2500; over
left "[null, {\"$church\": \"Ask about the choir\"}]"
export FAKE_NOW=2026-12-15T13:00
fresh_view resume-place resumeOn
grim "$out/resume-place.png"
wtype -k F13 -s 300 -k Return -s 2500; over                          # Enter continues the place that comes first
printf 'enter_empty_workspace\nclasses_on 7\nclasses_on 7\ngo_to 7\nclasses_on 7\nenter_empty_workspace\n' | diff -u - "$HOME_LOG" || { echo 'FAIL: desktop calls mismatch'; exit 1; }
notes | cmp - "$tmp/notes-before"
export FAKE_NOW=2026-12-15T21:30 FAKE_HOUR=21
fresh_view resume-close closeOn
wtype -k F13 -s 300 -k t -s 600 -k w -s 300 'Bring the k songbook' -s 200 -k Return -s 300
grim "$out/resume-close.png"
wtype -k F13 -s 300 -k k -s 3000
grim "$out/resume-closed.png"; over
left "[null, {\"$church\": \"Bring the k songbook\"}]"
if grep -rqF 'songbook' "$DAY_VAULT"; then echo 'FAIL: a line reached the vault'; exit 1; fi
if ! grep -qF "planned: '2026-12-16T10:30'" "$DAY_VAULT/Tasks/$church"; then echo 'FAIL: the task was not moved'; exit 1; fi
export FAKE_NOW=2026-12-16T08:00
fresh_view resume-morning resumeOn
grim "$out/resume-morning.png"; over
export FAKE_NOW=2026-12-15T21:30
"$PERSEVERANCE_DAY_CMD" undo >/dev/null
notes | cmp - "$tmp/notes-before"
left "[\"$church\", {\"$church\": \"Ask about the choir\"}]"
# What START opens, and the Coach card (change 0024): learn two applications, change them on home, continue, get stuck, finish.
export XDG_STATE_HOME="$tmp/coach-state" HOME_LOG="$out/coach-calls.log" FAKE_NOW=2026-12-15T10:32 FAKE_HOUR=10
place="$XDG_STATE_HOME/perseverance-ai/home/resume.json" weekend='Describe your weekend aloud.md'
: >"$HOME_LOG"; : >"$DAY_LOG"
card() { [[ $(quickshell ipc -p "$root/quickshell/home" call perseverance card) == "$1" ]] || { echo "FAIL: the card is not $1"; exit 1; }; sleep 1.5; }
opens() { python3 -c '
import json, sys
found = [[k["projects"], [s["target"] for s in k["steps"]], k.get("workspace", 0)] for k in json.load(open(sys.argv[1]))["kits"]]
sys.exit(found != json.loads(sys.argv[2]))' "$XDG_STATE_HOME/perseverance-ai/today/kits.json" "$1" || { echo "FAIL: START does not open $1"; exit 1; }; }
fresh_view coach toggleOn
card false                                                           # nothing was started: the shortcut shows home
quickshell ipc -p "$root/quickshell/home" call perseverance toggle; sleep 3
wtype -k F13 -s 300 -k Down -s 200 -k Down -s 200 -k Return -s 3000
grim "$out/coach-full.png"
card true                                                            # the same shortcut again asks where to stop
grim "$out/coach-stop.png"
wtype -k F13 -s 300 'Start with Saturday' -s 200 -k Return -s 2500
grim "$out/coach-learn.png"
left "[null, {\"$weekend\": \"Start with Saturday\"}]"
wtype -k F13 -s 300 -k Return -s 2500                                # YES, NEXT TIME
grim "$out/coach-done.png"
opens '[[["French"], ["anki.desktop", "zen.desktop"], 0]]'
quickshell ipc -p "$root/quickshell/home" call perseverance toggle; sleep 3
grim "$out/coach-home.png"
echo "643 571" >&"$clicks"; sleep 1.5  # what CONTINUE opens
echo "749 623" >&"$clicks"; sleep 1.5                                  # + AN APP OR PAGE
wtype -k F13 -s 300 'kiw' -s 300
grim "$out/coach-adding.png"
wtype -k F13 -s 300 -k Return -s 500
echo "827 623" >&"$clicks"; sleep 1.5
wtype -k F13 -s 300 'www.lemonde.fr/langue' -s 200 -k Return -s 500
echo "842 693" >&"$clicks"; sleep 1                                     # on workspace 4
grim "$out/coach-edited.png"
wtype -k F13 -s 300 -k Return -s 2500                                # SAVE
opens '[[["French"], ["anki.desktop", "zen.desktop", "kiwix.desktop", "https://www.lemonde.fr/langue"], 4]]'
wtype -k F13 -s 300 -k n -s 3500                                     # CONTINUE; the page opens the browser by itself
grim "$out/coach-again.png"
echo "1752 1023" >&"$clicks"; sleep 1.5                              # I'M STUCK
wtype -k F13 -s 300 'I forgot the words' -s 200 -k Return -s 3000
grim "$out/coach-step.png"
echo "1575 1035" >&"$clicks"; sleep 3                                # I'LL DO THAT
left "[\"$weekend\", {\"$weekend\": \"Say one sentence: where were you on Saturday at ten?\"}]"
echo "1654 1023" >&"$clicks"; sleep 3                                # FINISHED, and nothing is asked: the answer is known
grim "$out/coach-finished.png"
left '[null, {}]'
quickshell ipc -p "$root/quickshell/home" call perseverance toggle; sleep 3
wtype -k F13 -s 300 -k Down -s 200 -k Down -s 500                    # a loose end can be set up before it is ever started
grim "$out/coach-row.png"
echo "1292 695" >&"$clicks"; sleep 1.5                                  # OPENS…
grim "$out/coach-row-open.png"
echo "764 589" >&"$clicks"; sleep 1                                  # on workspace 2
echo "573 624" >&"$clicks"; sleep 2.5; over                          # SAVE
opens '[[["French"], ["anki.desktop", "zen.desktop", "kiwix.desktop", "https://www.lemonde.fr/langue"], 4], [[], [], 2]]'
printf '["smaller", {"title": "Describe your weekend aloud", "words": "I forgot the words", "before": []}]\n' | diff -u - "$DAY_LOG" || { echo 'FAIL: more than the name and the words was sent'; exit 1; }
printf '%s\n' enter_empty_workspace 'classes_on 7' 'go_to 4' 'launch_app anki.desktop' 'launch_app kiwix.desktop' 'open_uri https://www.lemonde.fr/langue None' \
  | diff -u - <(grep -v '^windows\|^handler_for' "$HOME_LOG") || { echo 'FAIL: desktop calls mismatch'; exit 1; }
notes | cmp - "$tmp/notes-before"
if grep -hE ' WARN| ERROR' "$out"/{now,choose,today,empty,incomplete,crash,walk,listen,catch,day,day-offline,evening,evening-late,goals,resume-*,coach}.log | grep -vE 'portal|textinput|keyboard.leave'; then echo 'FAIL: Quickshell warnings'; exit 1; fi
echo "PASS: six states, keyboard actions, stable hover, listen row, caught section, plan card, Plan view, closing the day, goals, resume and the Coach card ($out)"
