#!/usr/bin/env bash
# Walks the home panel on private headless displays (docs/features/home.md).
#   panel-check.sh OUTPUT_DIR            every section, side by side
#   panel-check.sh OUTPUT_DIR SECTION…   only these
# Pictures and logs land in OUTPUT_DIR. Nothing sleeps for a guess: `settled` waits until the panel has nothing under
# way, and `click` finds a button by its label. Fixed waits are only for what the panel cannot know about.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
sections=(states walk between return tasks times suggest everywhere tired listen catch field attic goals talk direction past resume coach prepare aloud pause phone letters lab)
if [[ ${PANEL_CHECK_IN_NIX:-} != 1 ]]; then
  export PANEL_CHECK_IN_NIX=1
  # From this repository's pinned nixpkgs, so that the panel runs in the Quickshell and Qt it is installed with.
  exec nix shell --inputs-from "$root" nixpkgs#sway nixpkgs#grim nixpkgs#quickshell nixpkgs#wtype nixpkgs#bubblewrap nixpkgs#foot -c bash "$0" "$@"
fi
out=$(mkdir -p "${1:?usage: panel-check.sh OUTPUT_DIR [SECTION…]}" && cd "$1" && pwd)

if [[ -z ${PANEL_SECTION:-} ]]; then  # --- the whole check: build once, then one process for each section
  shift; chosen=("$@"); (( $# )) || chosen=("${sections[@]}")
  for name in "${chosen[@]}"; do [[ " ${sections[*]} " == *" $name "* ]] || { echo "no section $name; there are: ${sections[*]}"; exit 2; }; done
  vt323=$(nix build --no-link --print-out-paths --inputs-from "$root" nixpkgs#vt323)  # the font the panel package ships
  export PERSEVERANCE_VT323="$vt323/share/fonts/truetype/VT323-Regular.ttf"
  mtn=$(nix build --no-link --print-out-paths "$root#mtn" 2>/dev/null)
  export PATH="$mtn/bin:$PATH"
  if [[ " ${chosen[*]} " == *" resume "* ]]; then PANEL_PACKAGE=$(nix build --no-link --print-out-paths "$root#panel" 2>/dev/null); export PANEL_PACKAGE; fi
  declare -A running
  for name in "${chosen[@]}"; do { PANEL_SECTION=$name bash "$0" "$out" >"$out/$name.txt" 2>&1 && echo $SECONDS >"$out/$name.seconds"; } & running[$name]=$!; done
  failed=()
  for name in "${chosen[@]}"; do
    if wait "${running[$name]}"; then echo "pass $(<"$out/$name.seconds")s $name"; else failed+=("$name"); echo "FAIL $name"; tail -15 "$out/$name.txt" | sed 's/^/  /'; fi
  done
  (( ${#failed[@]} == 0 )) || { echo "FAIL: ${failed[*]} (pictures and logs in $out)"; exit 1; }
  echo "PASS: ${chosen[*]} ($out)"
  exit
fi

# --- one section, on its own display -----------------------------------------------------------------------------------
tmp=$(mktemp -d)
chmod 700 "$tmp"
qs_pid= ; sway_pid=
cleanup() { kill ${qs_pid:-} ${pointer_PID:-} ${keyboard_pid:-} ${sway_pid:-} 2>/dev/null || true; wait 2>/dev/null || true; rm -r -- "$tmp"; }
trap cleanup EXIT
trap 'echo "failed at line $LINENO: $BASH_COMMAND" >&2; grim "$out/$PANEL_SECTION-failed.png" 2>/dev/null || true' ERR
export XDG_RUNTIME_DIR="$tmp" WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 WLR_RENDERER=pixman QT_QPA_PLATFORM=wayland
export XDG_STATE_HOME="$tmp/state" PERSEVERANCE_REDUCED_MOTION=1 PERSEVERANCE_CHECK=1
export PERSEVERANCE_HOME_CMD="$root/tests/panel/fake-home" FAKE_STATE=today FAKE_STATE_FILE="$tmp/fake-state" FAKE_LOG="$out/$PANEL_SECTION-argv.log"
# As installed: all three helpers are there. Nothing is caught yet; the sections put in what they need.
export PERSEVERANCE_LISTEN_CMD="$root/tests/panel/fake-listen" LISTEN_LOG="$out/$PANEL_SECTION-listen.log"
export PERSEVERANCE_CATCH_CMD="$root/tests/panel/fake-catch" CATCH_LOG="$out/$PANEL_SECTION-catch.log" CATCH_VAULT="$tmp/vault"
export PERSEVERANCE_DAY_CMD="$root/tests/panel/fake-day" DAY_LOG="$out/$PANEL_SECTION-day.log" DAY_VAULT="$tmp/day-vault"
unset HYPRLAND_INSTANCE_SIGNATURE
mkdir "$CATCH_VAULT"; : >"$LISTEN_LOG"; : >"$CATCH_LOG"; : >"$DAY_LOG"; : >"$DAY_LOG.prompts"
: >"$FAKE_LOG"
printf 'output HEADLESS-1 resolution 1920x1080 scale 1\nseat * hide_cursor 0\n' >"$tmp/sway.conf"
sway -c "$tmp/sway.conf" >"$tmp/sway.log" 2>&1 & sway_pid=$!
for ((i=0;i<200;i++)); do socket=$(find "$tmp" -maxdepth 1 -name 'wayland-*' -type s -print -quit); [[ -n "$socket" ]] && break; sleep .05; done
export WAYLAND_DISPLAY="${socket##*/}"
coproc pointer { exec python3 "$root/tests/panel/pointer.py"; }
# A keyboard that stays: wtype removes its own after every command, and Qt loses keys while the last one goes and comes.
wtype -k F13 -s 3600000 & keyboard_pid=$!

config=$root/quickshell/home logs=()
fail() { echo "FAIL: $*"; grim "$out/$PANEL_SECTION-failed.png" || true; exit 1; }
call() { quickshell ipc -p "$config" call perseverance "$@"; }
ask() { quickshell ipc -p "$config" call perseverance-check "$@" 2>/dev/null || true; }
settled() {
  local i calm=0
  for ((i=0;i<300;i++)); do
    if [[ $(ask idle) == true ]]; then (( ++calm == 2 )) && { sleep .1; return; }; else calm=0; fi
    sleep .05
  done
  fail "the panel did not come to rest"
}
start_panel() {  # NAME: a fresh panel, hidden, with its first read done
  quickshell -p "$config" >"$out/$1.log" 2>&1 & qs_pid=$!
  logs+=("$out/$1.log")
  settled
}
stop_panel() { kill "$qs_pid"; wait "$qs_pid" 2>/dev/null || true; qs_pid=; }
open_at() { start_panel "$1"; call toggle; settled; [[ -z ${2:-} ]] || { call "$2" HEADLESS-1 5; settled; }; }  # NAME [VIEW], as the reminders do
toggle() { call toggle; settled; }
shot() { grim "$out/$1.png"; }
point() { echo "$*" >&"${pointer[1]}"; read -r _ <&"${pointer[0]}"; }
where() {  # LABEL [NTH]
  local i spot
  for ((i=0;i<60;i++)); do spot=$(ask find "$1" "${2:-1}"); [[ -n $spot ]] && { echo "$spot"; return; }; sleep .05; done
  echo "nothing on the screen is called “$1”" >&2; grim "$out/$PANEL_SECTION-missing.png" || true; return 1
}
click() { local spot; spot=$(where "$@"); point "$spot"; sleep .05; settled; }
keys() { wtype -k F13 -s 40 "$@" -s 40; sleep .05; settled; }  # Qt needs the first key to learn the layout
same() { diff -u "$1" "$2" || fail "$3"; }

# The scratch vault of the day engine, with a scripted model.
day_vault() {
  [[ ! -d $DAY_VAULT ]] || rm -r -- "$DAY_VAULT"
  python3 "$root/tests/panel/day-vault.py" "$DAY_VAULT"
  notes >"$tmp/notes-before"
}
notes() { (cd "$DAY_VAULT" && find Tasks Perseverance -path Perseverance/Phone -prune -o -type f -exec sha256sum {} + | sort); }
unchanged() { notes | cmp - "$tmp/notes-before" || fail "a note changed"; }
# The real home engine on that vault, with a desktop that records its calls. GOALS: the goals note.
real_home() {
  export PERSEVERANCE_HOME_CMD="$root/tests/panel/real-home" HOME_LOG="$out/$PANEL_SECTION-calls.log"
  : >"$HOME_LOG"
  printf "$1" >"$DAY_VAULT/Perseverance/Goals.md"
  notes >"$tmp/notes-before"
}
place="$XDG_STATE_HOME/perseverance-ai/home/resume.json"
left() { python3 -c '
import json, sys
state = json.load(open(sys.argv[1]))
found = [state["on"] and state["on"]["id"].split("/")[1], {k.split("/")[1]: v["line"] for k, v in state["places"].items()}]
sys.exit(found != json.loads(sys.argv[2]))' "$place" "$1" || fail "the place is not $1"; }

section_states() {
  declare -A says=([now]='Describe your current job aloud' [choose]='Two things are scheduled now' [today]='Describe your current job aloud'
    [empty]="Nothing is planned. That's fine." [incomplete]="Couldn't read the full plan." [crash]="Perseverance couldn't start its engine.")
  for state in now choose today empty incomplete crash; do
    export FAKE_STATE=$state
    open_at "$state" toggleOn; toggle  # `toggleOn` hides what the first toggle showed
    shot "$state"; where "${says[$state]}" >/dev/null
    if [[ $state == choose ]]; then keys -k Return; ! grep -v '"view"' "$FAKE_LOG" || fail "Enter chose one of two tasks by itself"; fi
    stop_panel
  done
  export FAKE_STATE=now FAKE_FAIL=1; : >"$FAKE_LOG"
  open_at problems; keys -k Return; shot problems                 # one application did not open: only that one is tried again
  click RETRY
  grep -qxF '["retry","task:kit","1"]' "$FAKE_LOG" || fail "the failed application was not tried again"
  stop_panel; open_at problems-on; keys -k Return; click 'GO ON WITHOUT IT'; [[ -z $(ask find 'STARTED, WITH' 1) ]] || fail "there is no way on"
}

section_walk() {  # through the rooms by their doors, the arrows, letters and numbers; then what NOW offers
  day_vault
  room() { where "$1" >/dev/null || fail "$2 does not lead to $1"; }
  open_at walk; shot walk-now
  for way in 'Left|What crossed your mind' 'Right|What would make' 'Up|glow = recent progress' 'Down|Where you come from'; do
    keys -k "${way%%|*}"; room "${way#*|}" "the arrow ${way%%|*}"; shot "walk-${way%%|*}"
    keys -k Escape; room 'AFTER THAT' Esc
  done
  keys -k Up -k Down; room 'AFTER THAT' 'the way back'
  for door in CAUGHT TASKS GOALS 'LOOK BACK'; do click "$door"; click NOW; room 'AFTER THAT' "the door of $door"; done
  keys c; room 'What crossed your mind' c; keys b; room 'Where you come from' b; keys 4; room 'glow = recent progress' 4; keys 1; room 'AFTER THAT' 1
  toggle; toggle; : >"$FAKE_LOG"
  keys -k Return; toggle                                          # what comes first
  keys x -k Return; toggle                                        # not this one
  keys o; toggle
  click TASKS; click 'Check LA bonne'; keys l; click UNDO; keys -k Escape
  keys -k Up g; click 'OPEN THE NOTE'; toggle
  keys -k Escape
  printf '%s\n' '["start","task:kit"]' '["view"]' '["view"]' '["start","task:plain"]' '["view"]' '["view"]' '["open","task:kit"]' '["view"]' \
    '["change","task:loose2","let-go"]' '["view"]' '["undo-change"]' '["view"]' '["open-goals"]' '["view"]' >"$tmp/expected"
  same "$tmp/expected" "$FAKE_LOG" "keyboard calls"
}

section_between() {  # what one part leaves behind for the next: faults that no check of a single part can see
  day_vault; real_home '# Goals\n## French\n'
  church="$DAY_VAULT/Tasks/Go to the Chinese church.md" weekend="$DAY_VAULT/Tasks/Describe your weekend aloud.md"
  is_done() { grep -q '^status: "\?done' "$1"; }
  export FAKE_NOW=2026-12-15T10:32
  open_at between; keys -k Return; toggle; keys d; is_done "$church" || fail "the started task is not done"
  where 'Done: Go to the Chinese church.' >/dev/null
  keys x; keys d; is_done "$weekend" || fail "the next one is not done"; [[ -z $(ask find UNDO 2) ]] || fail "two UNDOs for one way back"
  click UNDO; where 'Taken back: “Describe your weekend aloud”' >/dev/null; is_done "$church" || fail "UNDO took back another task"
  ! is_done "$weekend" || fail "UNDO did nothing"
  stop_panel; export FAKE_STATE=today FAKE_FAIL=1 PERSEVERANCE_HOME_CMD="$root/tests/panel/fake-home"
  open_at between-failed; keys p; keys -k Return; where 'STARTED, WITH PROBLEMS' >/dev/null || fail "a failed START from TASKS is not told"
  stop_panel; unset FAKE_FAIL; : >"$FAKE_LOG"
  open_at between-fast; keys p; wtype -k F13 -s 40 d -s 60 d -s 60 d; sleep .5; settled  # faster than each is written
  [[ $(grep -c '"change"' "$FAKE_LOG") == 3 ]] || fail "a press was dropped"
}

# What the sections about tasks share: the three of the scratch vault, and what became of one.
task_vault() {  # [keep]: the vault is there already
  [[ ${1:-} == keep ]] || day_vault
  photos="$DAY_VAULT/Tasks/Sort the photos.md" weekend="$DAY_VAULT/Tasks/Describe your weekend aloud.md" church="$DAY_VAULT/Tasks/Go to the Chinese church.md"
  real_home '# Goals\n## French\n'
}
finished() { grep -q '^status: "\?done' "$1" && grep -qF 'completedDate: "2026-12-15"' "$1" || fail "$2 is not done"; }
planned() { grep -q "^planned: ['\"]$2['\"]" "$1" || fail "$1 is not on $2: $(grep planned "$1" || echo 'no day')"; }
back() { keys u; where 'Taken back' >/dev/null; unchanged; }
section_tasks() {  # one list: what is folded, a tick for the day, done, another day; each taken back
  day_vault
  extra() { printf -- "---\nmdbase_type: task\nid: %s\ntitle: %s\nstatus: open\n%smodified: '2026-11-%02dT10:00:00Z'\ndateCreated: '2026-11-01T09:00:00Z'\n---\n" "$1" "$1" "$2" "$3" >"$DAY_VAULT/Tasks/$1.md"; }
  for n in {1..15}; do extra "Errand $n" '' "$n"; done; extra 'Pay the rent' $'planned: \'2026-12-20\'\n' 20
  task_vault keep
  open_at tasks planOn; shot tasks; [[ -z $(ask find 'Errand 2' 1) ]] || fail "nothing is folded"; [[ ! -s $DAY_LOG ]] || fail "a model was asked by itself"
  click '2 more ▸'; where 'Errand 2' >/dev/null; [[ -z $(ask find 'Pay the rent' 1) ]] || fail "a later task is loose"
  click '▸ 1 planned for later'; where 'Pay the rent' >/dev/null; shot tasks-all
  click 'Sort the photos'; click DONE; where 'Done: Sort the photos.' >/dev/null; finished "$photos" 'what was picked'; where '✓ done today: Sort the photos' >/dev/null; shot tasks-done
  back; [[ -z $(ask find '✓ done today' 1) ]] || fail "it is still told as done"
  click 'Sort the photos'; keys -k space; planned "$photos" 2026-12-15T09:00; shot tasks-ticked; keys -k space; ! grep -q planned "$photos" || fail "the tick stays"
  keys m; shot tasks-more; click TOMORROW; planned "$photos" 2026-12-16; keys u; settled
}
section_times() {  # its time by keys, by hand and by choice, its length; and late in the evening, when the day is tomorrow
  task_vault; open_at times planOn
  click 'Go to the Chinese church'; keys -M shift -k Right -m shift; where 10:45 >/dev/null; sleep .8; settled; planned "$church" 2026-12-15T10:45; keys u; settled; planned "$church" 2026-12-15T10:30
  stop_panel; open_at times-drag planOn
  read -r x y <<<"$(where 10)"; read -r x2 _ <<<"$(where 12)"; hour=$(((x2 - x) / 2))     # its flag, from 10:30 to 12:30
  point "$((x + hour / 2 + 9)) $((y - 78)) $((x + hour * 5 / 2 + 9)) $((y - 78))"; settled; planned "$church" 2026-12-15T12:30; shot times-dragged; keys u; settled; planned "$church" 2026-12-15T10:30
  click 'Go to the Chinese church'; keys m; click EVENING; planned "$church" 2026-12-15T19:00; click 'NO TIME'; planned "$church" 2026-12-15; keys u; settled; click 'RIGHT NOW'; planned "$church" 2026-12-15T08:30
  click 15m; grep -qx 'estimate: 15' "$church" || fail "it has no length"
  stop_panel; task_vault
  export FAKE_NOW=2026-12-15T21:10                                # late: the day is tomorrow, and what is left of today goes there with one key
  open_at times-late planOn; where 'What would make tomorrow good' >/dev/null; where 'STILL TODAY' >/dev/null; shot times-late
  click 'Go to the Chinese church'; keys -k space; grep -q "^planned: ['\"]2026-12-16T" "$church" || fail "it did not go to tomorrow"; where TOMORROW >/dev/null; [[ -z $(ask find 'STILL TODAY' 1) ]] || fail "it is still today's"; back
}
section_suggest() {  # what the Council suggests: asked for, taken, refused, and what it was told is done
  task_vault
  open_at suggest planOn; keys s; where 'THE COUNCIL SUGGESTS' >/dev/null; where 17:00 >/dev/null; shot suggest; unchanged
  keys w -s 100 'only the evening' -s 100 -k Return; where 18:30 >/dev/null; unchanged
  keys -k Return; planned "$weekend" 2026-12-15T18:30; grep -qx 'estimate: 5' "$weekend" || fail "it lost its length"; [[ -z $(ask find 'THE COUNCIL SUGGESTS' 1) ]] || fail "it is still offered"; shot suggest-taken; back
  click SUGGEST; where 'THE COUNCIL SUGGESTS' >/dev/null; keys x; [[ -z $(ask find 'THE COUNCIL SUGGESTS' 1) ]] || fail "what he refused is still offered"; unchanged
  keys w -s 100 'the photos are sorted' -s 100 -k Return; shot suggest-told; unchanged
  click DONE 2; finished "$photos" 'what he told the Council'; back
  printf '["draft", ""]\n["draft", "only the evening"]\n["draft", ""]\n["draft", "the photos are sorted"]\n' >"$tmp/expected"; same "$tmp/expected" "$DAY_LOG" "questions to the Council"
}
section_everywhere() {  # the same keys for a task in every other room
  task_vault
  open_at everywhere; keys c; keys c -s 100 'Buy a lamp: 3 € / m' -s 100; click '+ TASK'; [[ $(notes | wc -l) == $(($(wc -l <"$tmp/notes-before") + 1)) ]] || fail "no task was made"
  grep -rlqF 'Buy a lamp: 3 € / m' "$DAY_VAULT/Tasks" || fail "its words are lost"; back
  keys -k Escape; keys d; where 'Done: Go to the Chinese church.' >/dev/null; finished "$church" 'what NOW shows'; back
  keys m; shot everywhere-now; click 'NO DAY'; back
  keys g; click '▸ 1 open task'; point "$(where 'Describe your weekend aloud' 2) move"; shot everywhere-goal; click DONE
  where 'Done: Describe your weekend aloud. French moved forward' >/dev/null; back
}

section_tired() {  # nothing planned: one small thing, or rest; both are good answers
  day_vault; real_home '# Goals\n## French\n'
  sed -i '/^planned:/d' "$DAY_VAULT/Tasks/Go to the Chinese church.md"; notes >"$tmp/notes-before"
  export FAKE_NOW=2026-12-15T19:40
  open_at tired; where "Nothing is planned. That's fine." >/dev/null; where 'RESTING TONIGHT' >/dev/null; shot tired
  keys -k Return; where 'ONE SMALL THING' >/dev/null; where 'Describe your weekend aloud' >/dev/null; shot tired-small   # what serves a goal comes first
  [[ -z $(ask find 'Shall I have something ready' 1) ]] || fail "someone tired is asked for a decision"
  where 'Five minutes of it are enough' >/dev/null; keys x; [[ -z $(ask find 'Describe your weekend aloud' 1) ]] || fail "x offers the same"
  keys -k Escape; toggle; keys r; where 'Resting.' >/dev/null; shot tired-resting; [[ -z $(ask find 'ONE SMALL THING' 1) ]] || fail "rest still offers something"
  stop_panel; open_at tired-again; where 'Resting.' >/dev/null       # it outlives the panel
  keys -k Return; where "Nothing is planned. That's fine." >/dev/null; keys r; keys p; where 'Sort the photos' >/dev/null   # the list is there all the same
  keys -k Return; stop_panel; open_at tired-started; [[ -z $(ask find 'Resting.' 1) ]] || fail "he started something and still rests"; unchanged
}

section_listen() {
  heard() { local i; for ((i=0;i<60;i++)); do [[ $(tail -1 "$LISTEN_LOG") == "$1" ]] && return; sleep .05; done; fail "not “$1” but “$(tail -1 "$LISTEN_LOG")”"; }
  open_at listen; shot listen
  click STARTING; heard 'play starting --after 0'; sleep .2; shot listen-playing
  click STARTING; heard 'stopped starting'; sleep .1
  click STARTING; heard 'play starting --after 7'; sleep .2
  click 'COMING BACK'; heard 'play coming back --after 0'; sleep .2
  toggle; heard 'stopped coming back'  # hiding stops it
  toggle; click STUCK; heard 'play stuck --after 0'; sleep .2; shot listen-failed
  printf '%s\n' moments 'play starting --after 0' 'stopped starting' 'play starting --after 7' 'stopped starting' 'play coming back --after 0' \
    'stopped coming back' moments 'play stuck --after 0' >"$tmp/expected"
  same "$tmp/expected" "$LISTEN_LOG" "listen calls"
}

section_catch() {  # the real engine on a scratch vault; then the plan card
  export FAKE_STATE=empty
  python3 "$root/tests/panel/catch-vault.py" "$CATCH_VAULT"
  open_at catch; keys -k Left; shot catch
  keys -k Down -s 100 -k Return; where 'Your answer is here' >/dev/null; [[ -z $(ask find 'Say «' 1) ]] || fail "the answer is there before he guessed"; shot catch-asks
  keys 'It means drunk' -k Return; where 'YOU THOUGHT' >/dev/null; where 'Say « j’ai bien mangé »' >/dev/null; click PARTLY; shot catch-open
  keys -k Return                                                  # and fold it away
  click 'How does a heat pump'; click 'JUST SHOW ME'; where 'Cold air still holds heat.' >/dev/null; [[ -z $(ask find 'YOU THOUGHT' 1) ]] || fail "a guess he never made"; click 'GOT IT'
  keys -k Up -k Up -k Up -k Up -k Up -k Up
  keys -k Down -k c -s 100 'Why is glass clear? cgl' -s 100 -k Escape -s 100 -k c -s 100 -k Return; shot catch-added
  toggle; toggle; keys -k Left
  keys -k Down -k Down -s 100 -k Return; shot plan-open
  keys -k Right -k t; shot plan-picked
  click '10:30…'; keys '10:45' -k Return; shot plan-typed
  keys -k a; shot plan-added
  click 'https://example.invalid'; where 'Kept as you wrote it' >/dev/null; where 'OPEN THE PAGE' >/dev/null; shot link-open
  click 'ASK CHATGPT ABOUT IT'; where 'Not answered yet' >/dev/null    # nothing is sent before this
  keys -k Return; held=$(ls "$CATCH_VAULT/TaskNotes/Tasks"); click 'https://example.invalid'; click 'MAKE IT A TASK'; where UNDO >/dev/null; shot catch-task
  [[ $(ls "$CATCH_VAULT/TaskNotes/Tasks") != "$held" ]] || fail "no task was made of it"
  click UNDO; [[ $(ls "$CATCH_VAULT/TaskNotes/Tasks") == "$held" ]] || fail "the task is still there"
  church=00000004-0000-4000-8000-000000000000 day=$(date -d '2 days' +%F)
  printf 'guess 00000001-0000-4000-8000-000000000000\nturned 00000001-0000-4000-8000-000000000000 partly\nread 00000002-0000-4000-8000-000000000000\nadd\nread %s\nplan %s %sT1045\nask 00000005-0000-4000-8000-000000000000\ndecide\nundecide\n' $church $church "$day" >"$tmp/expected"
  same "$tmp/expected" "$CATCH_LOG" "catch calls"
  grep -rqF '"text": "Why is glass clear? cgl"' "$CATCH_VAULT/Perseverance/Catch/thoughts" || fail "typed thought not saved"
  grep -qF "scheduled: \"${day}T10:45\"" "$CATCH_VAULT/TaskNotes/Tasks/Go to the Chinese church.md" || fail "planned task not created"
}

# From NOW or GOALS into the conversation; the letter is the same twice.
talk() { keys g; [[ -n $(ask find 'WHAT WOULD CHANGE' 1) ]] || keys g; }

section_talk() {  # the conversation about goals: accept, undo, refuse, no connection; then a goal that has been quiet
  day_vault; real_home '# Goals\n\n## Speak French at work\nAround B1.\n\n## Clean up\n'
  note="$DAY_VAULT/Perseverance/Goals.md"
  open_at talk; talk; shot talk-open
  keys 'French only twice a week' -s 100 -k Return; shot talk-changes; unchanged
  click ACCEPT; shot talk-written
  grep -qxF 'Speaking twice a week, Tuesday and Thursday evening, 15 minutes.' "$note" || fail "the goals note was not changed"
  click UNDO; unchanged
  keys 'drop the photos, and Thursdays are impossible' -s 100 -k Return; shot talk-more
  where 'One change didn' >/dev/null
  click NO 2                                                      # the move is refused
  click 'ACCEPT ALL 3'; shot talk-all
  grep -qxF -- '- Thursdays are impossible.' "$note" || fail "nothing was remembered"
  [[ $(notes | comm -13 "$tmp/notes-before" - | wc -l) == 2 ]] || fail "not exactly two notes changed"
  keys -k Escape -s 100 -k Escape; shot talk-home; grep -q archived "$DAY_VAULT/Tasks/Sort the photos.md" || fail "what was let go is not archived"
  talk; keys 'What belongs to clean up' -s 100 -k Return; shot talk-tasks; click ACCEPT
  [[ $(grep -lF '"Clean up"' "$DAY_VAULT"/Tasks/*.md | wc -l) -ge 2 ]] || fail "no tasks were put under the goal"
  keys -k Escape -s 100 -k Escape; click '▸ 2 open tasks'; where '▾ 2 open tasks' >/dev/null; shot talk-listed
  talk; click 'START OVER'; keys -k Escape -s 100 o; grep -q '^open_uri .*Goals' "$HOME_LOG" || fail "the note was not opened"
  stop_panel; export FAKE_OFFLINE=1
  open_at talk-offline; talk; keys 'hello' -s 100 -k Return; shot talk-offline
  where 'No connection to ChatGPT' >/dev/null; where hello >/dev/null  # what was typed is still there
  click Claude; where 'Claude is logged out' >/dev/null; where 'Claude gets with each message' >/dev/null; shot talk-claude
  mkdir -p "$XDG_STATE_HOME/claude"; echo '{}' >"$XDG_STATE_HOME/claude/.credentials.json"
  keys -k Return; where 'THE COUNCIL · CLAUDE' >/dev/null; shot talk-claude-answered
  stop_panel; unset FAKE_OFFLINE
  open_at talk-again; talk; where 'Claude gets' >/dev/null            # the choice outlives the panel
  keys -k Escape -s 100 m; where 'ChatGPT gets' >/dev/null; stop_panel
  echo '{"Speak French at work": {"since": "2026-11-20", "reached": []}, "Clean up": {"since": "2026-11-20", "reached": []}}' >"$XDG_STATE_HOME/perseverance-ai/home/goal-asked.json"
  open_at talk-quiet; keys -k Up; shot talk-quiet
  click YES; where 'Nothing finished here' >/dev/null                      # answered for the first goal; now the second
  click 'TALK ABOUT IT'; where '“Clean up” has been quiet' >/dev/null; shot talk-about
  keys -k Escape -s 100 -k Escape; ! where 'Nothing finished here' 2>/dev/null || fail "it asks again"
  printf '%s\n' '["talk", "chatgpt", "French only twice a week"]' '["accept", "+ Speaking twice a week, Tuesday and Thursday evening, 15 minutes."]' '["take-back"]' \
    '["talk", "chatgpt", "drop the photos, and Thursdays are impossible"]' \
    '["accept", "+ Speaking twice a week, Tuesday and Thursday evening, 15 minutes.", "let go", "+ Thursdays are impossible."]' '["talk", "chatgpt", "What belongs to clean up"]' '["accept", ""]' '["talk", "chatgpt", "hello"]' '["talk", "claude", "hello"]' >"$tmp/expected"
  same "$tmp/expected" "$DAY_LOG" "calls"
}
section_direction() {  # from "where am I going" to whole goals, then a milestone that is reached
  day_vault; real_home '# Goals\n\n## Speak French at work\nAround B1.\n'
  note="$DAY_VAULT/Perseverance/Goals.md"
  open_at direction; talk; click "Help me see where I'm going"; where 'Then let' >/dev/null
  keys 'Fixing the neighbour bike' -s 100 -k Return; shot direction-understood
  keys 'One evening, not two' -s 100 -k Return; where 'I can give one evening' >/dev/null
  ! where 'I can give two evenings' 2>/dev/null || fail "the corrected card is there twice"
  click ACCEPT; grep -qxF -- '- I can give one evening a week.' "$note" || fail "what was understood was not kept"
  keys 'Yes, that is it' -s 100 -k Return; shot direction-goals
  click ACCEPT; click ACCEPT; shot direction-written
  printf '%s\n' '# Goals' '' '## Speak French at work' 'Around B1.' '' 'There when: I get through an interview without English.' '' '- [ ] Describe my job for two minutes' \
    '- [ ] A practice interview' '' '## Work with my hands' 'I forget the time when I repair something.' '' 'There when: Someone pays me to repair things.' '' \
    '- [ ] Repair one thing for a neighbour' '- [ ] A day in a workshop' '- [ ] Know which training I need' '' '# Around the goals' '' '## Where I am going' \
    '- I want work where I repair and build things.' '- I am tired after eight hours on my feet.' '- I can give one evening a week.' >"$tmp/expected"
  same "$tmp/expected" "$note" "the goals note"
  grep -rlqF '2026-12-17T19:30' "$DAY_VAULT" || fail "the first step is no task"
  keys -k Escape -s 100 -k Escape; shot direction-home
  click 'Repair one thing for a neighbour'; click 'NOT YET'
  click 'Repair one thing for a neighbour'; click REACHED; shot direction-reached
  grep -qxF -- '- [x] Repair one thing for a neighbour' "$note" || fail "the milestone was not marked"
  click UNDO; same "$tmp/expected" "$note" "the goals note after undo"; ! where 'You reached' 2>/dev/null || fail "it still asks"
  click 'Repair one thing for a neighbour'; click REACHED; click 'TALK ABOUT IT'; where 'You reached “Repair one' >/dev/null; shot direction-next
  where 'Two directions, and one evening' >/dev/null              # what was said is still there
  keys -k Escape -s 100 -k Escape; ! where 'You reached' 2>/dev/null || fail "it asks again"
}
section_return() {  # to a note and back: the room, what was picked and what was being asked are still there
  day_vault; python3 "$root/tests/panel/catch-vault.py" "$DAY_VAULT"
  export CATCH_VAULT="$DAY_VAULT" FAKE_NOW; FAKE_NOW=$(date +%FT10:32)
  printf -- "---\nmdbase_type: task\nid: page\ntitle: Read a page aloud\nstatus: done\ncompletedDate: '%s'\n---\n" "$(date -d yesterday +%F)" >"$DAY_VAULT/Tasks/Read a page aloud.md"
  real_home '# Goals\n## Speak French at work\nGood enough to get hired.\n- [ ] A first interview\n'
  local own="$XDG_STATE_HOME/perseverance-ai/home"; mkdir -p "$own"
  echo '{"Speak French at work": ["French"]}' >"$own/goal-links.json"; echo '{"Speak French at work": {"since": "2026-11-20", "reached": []}}' >"$own/goal-asked.json"
  opened() { tail -1 "$HOME_LOG" | grep -q "^open_uri .*$1" || fail "$1 was not opened"; [[ -z $(ask find PERSEVERANCE 1) ]] || fail "the panel is in the way of $1"; }
  open_at return; keys p; click 'Sort the photos'; keys o; opened 'Sort%20the%20photos'
  toggle; where 'What would make' >/dev/null || fail "TASKS is gone"; shot return-tasks; keys d; where 'Done: Sort the photos.' >/dev/null || fail "another task is picked"; keys u
  toggle; toggle; [[ -z $(ask find 'What would make' 1) ]] || fail "closed by himself, the panel does not open at NOW"
  keys g; where 'Good enough to get hired' >/dev/null || fail "the goal he is asked about is not shown"; shot return-goals
  click 'Describe your weekend aloud'; where 'What would make' >/dev/null; keys d; where 'Done: Describe your weekend aloud' >/dev/null || fail "the next step is not picked"; keys u
  keys b; click '✦ Can I say'; where 'j’ai bien mangé' >/dev/null || where 'Say « j’ai bien' >/dev/null || fail "the thought is not shown in full"; shot return-thought
  keys -k Escape; keys b; click '3 more ▸'; where '✦ https' >/dev/null; shot return-past
  click '✦ Вещи'; where 'IT IS SETTLED' >/dev/null || fail "a private one is locked away from him"; keys -k Escape; keys b
  keys -k Left; click '✓ Read a page aloud'; opened 'Read%20a%20page%20aloud'; toggle; where '✓ Read a page aloud' >/dev/null || fail "the day is gone"
  keys c; click 'Go to the Chinese church tomorrow'; click 'ADD TO PLAN'; where 'You already have a task called' >/dev/null; shot return-clash
  click 'OPEN THAT ONE'; opened 'Chinese%20church'; toggle; where 'ADD WITH ITS DATE' >/dev/null || fail "the question is gone"
}
section_goals() {  # choose a project, take a heading out of the goals and bring it back
  day_vault; real_home '# Goals\n## Speak French at work\n## Constraints\n# Around the goals\n## Open questions\n'
  linked() { python3 -c 'import json,sys; sys.exit(json.load(open(sys.argv[1])) != json.loads(sys.argv[2]))' \
    "$XDG_STATE_HOME/perseverance-ai/home/goal-links.json" "$1" || fail "goal links are not $1"; }
  open_at goals; keys -k Up; shot goals
  click '▸ choose a project'; click French; shot goals-linked
  linked '{"Speak French at work": ["French"]}'
  click French; linked '{"Speak French at work": []}'
  click '▸ choose a project'; click 'NOT A GOAL'; shot goals-hidden
  linked '{"Speak French at work": [], "Constraints": null}'
  click Constraints; shot goals-back
  linked '{"Speak French at work": [], "Constraints": []}'
  click '+ ADD MILESTONES'; where '“Speak French at work” has no milestones' >/dev/null; keys -k Escape -s 100 -k Escape
  click 'FIND ONE'; where '“Speak French at work” has no next step' >/dev/null; shot goals-lacking; unchanged
}

section_field() {  # one line over a window: catch, a task, private, nothing; and the keyboard goes back
  day_vault; real_home '# Goals\n## French\n'; python3 "$root/tests/panel/catch-vault.py" "$CATCH_VAULT"
  local thoughts="$CATCH_VAULT/Perseverance/Catch/thoughts"
  foot --app-id typing sh -c "cat >'$tmp/typed'" >/dev/null 2>&1 & page=$!; sleep 1
  line() { call catchHere; settled; where 'keep it private' >/dev/null; }
  start_panel field; line; shot field; keys 'Is pcum a word' -k Return; where 'Caught.' >/dev/null; grep -rqF '"text": "Is pcum a word"' "$thoughts" || fail "it was not caught"
  call catchHere; settled; keys 'typed underneath' -k Return; sleep .3; grep -q 'typed underneath' "$tmp/typed" || fail "the keyboard did not go back"
  line; keys 'Only for me' -k Tab -s 100; where 'private: no model' >/dev/null; keys -M shift -k Return -m shift; where "A private thought can't" >/dev/null; keys -k Return
  where 'Caught. Only you know.' >/dev/null; [[ $(grep -l 'Only for me' "$thoughts"/* | xargs grep -c '"private": true') == 1 ]] || fail "it is not private"; call catchHere; settled
  line; keys 'Buy a towel' -M shift -k Return -m shift; where '“Buy a towel” is in your list.' >/dev/null; shot field-task; [[ -n $(find "$DAY_VAULT" -name "Buy a towel.md") ]] || fail "no task was made"
  call catchHere; settled; held=$(ls "$thoughts" | wc -l); line; keys -k Return; [[ -z $(ask find 'keep it private' 1) ]] || fail "an empty line stays"
  line; keys 'Never mind' -k Escape; [[ $(ls "$thoughts" | wc -l) == "$held" ]] || fail "Esc caught it"
  kill "$page"; toggle; call catchHere; settled; keys 'From the panel' -k Return; grep -rqF 'From the panel' "$thoughts" || fail "with the panel open its own line is not used"
}

section_attic() {  # the things and the curtain; the detective and the case; the sky; the box; the evening round with undo
  local caught="$CATCH_VAULT/Perseverance/Catch"
  python3 "$root/tests/panel/attic-vault.py" "$CATCH_VAULT"
  held() { (cd "$CATCH_VAULT" && find . -type f -exec sha256sum {} + | sort); }
  held >"$tmp/held"; export SHOW_LOG="$tmp/shown"
  open_at attic; keys a; where 'TAKE THE LAMP: THE EVENING ROUND' >/dev/null; shot attic
  for thing in question link word remark; do keys -k Tab; shot "attic-$thing"; done
  where 'The dentist said' >/dev/null
  keys -k Tab; where '2 things only you know' >/dev/null; ! where 'bicycle lock' 2>/dev/null || fail "the box was open"; shot attic-box
  keys -k Return; where 'bicycle lock' >/dev/null; shot attic-unlocked
  keys -k Tab; keys 'Write it down here' -k Return; where '“Write it down here” is caught' >/dev/null; shot attic-write
  rm "$(grep -rl 'Write it down here' "$caught/thoughts")"; keys -k Escape -k Escape -k Escape; keys a
  keys y; left=; for n in {5..14}; do [[ -z $(ask find "$n of 19" 1) ]] || left=$n; done  # how many depends on the weekday
  [[ -n $left ]] || fail "an answer to the detective does not halve what is left"; shot attic-yes; keys -k BackSpace; keys -k Escape
  keys / 'cafe'; where 'Nothing fits all that' >/dev/null; keys -k Escape -k BackSpace; click 'begin again'
  keys / 'pourquoi' -k BackSpace -k BackSpace -k BackSpace -k BackSpace -k BackSpace -k BackSpace -k BackSpace -k BackSpace 'ПОЧЕМУ'; where 'It was this one' >/dev/null; click 'Почему'; where 'I KNOW IT NOW' >/dev/null; shot attic-found; keys -k Escape -k Escape
  click 'begin again'; keys -k Escape -k Return; where 'back inside' >/dev/null; shot attic-sky; keys -k Escape
  held | cmp - "$tmp/held" || fail "looking around changed something"
  keys r; where 'How does a heat pump' >/dev/null || fail "the round does not begin with an answer"; shot attic-round
  keys 1; keys u; held | cmp - "$tmp/held" || fail "UNDO did not give everything back"
  keys 4; keys 2; shot attic-round-2                              # a question stays open; a letter goes to the Desk
  [[ -f "$CATCH_VAULT/Desk/Tools that work without a connection.md" ]] || fail "the letter is not on the Desk"
  keys 1; keys 1; where 'Something only you know' >/dev/null; keys 2            # known, planned, and what is private stays
  where 'A weaver who lost' >/dev/null || fail "the paper does not show itself"; shot attic-paper
  keys o; where 'THE ROUND WAITS' >/dev/null; shot attic-away; grep -qxF '{"note":"Desk/Silas Marner.md"}' "$SHOW_LOG" || fail "the paper was not opened"; [[ -z $(ask find 'LEAVE THE ROUND' 1) ]] || fail "the room is still in the way"
  toggle; where 'A weaver who lost' >/dev/null || fail "the round did not wait at the paper"; [[ -z $(ask find 'THE ROUND WAITS' 1) ]] || fail "the corner card stayed"
  keys o; click 'TO A SHELF…'; shot attic-away-shelf; click Mind; where 'Electricity' >/dev/null || fail "the lamp did not go on after a choice in the corner"
  [[ -f "$CATCH_VAULT/Library/Mind/Silas Marner.md" ]] || fail "the paper is not on its shelf"
  keys o; mv "$CATCH_VAULT/Desk/Services.md" "$CATCH_VAULT/Library/Concepts/"; click 'back to the round, leave it for now'; where '“Services” is no longer on the Desk' >/dev/null || fail "it does not see what he moved himself"; [[ -z $(ask find UNDO 1) ]] || fail "UNDO would take back the paper before"
  where 'Only a picture' >/dev/null; shot attic-picture; keys 2 -s 100 2; keys 3; where 'The lamp is out' >/dev/null; shot attic-end
  [[ -f "$CATCH_VAULT/.trash/LEVELS.md" ]] || fail "the paper was not put away"
  [[ -f "$CATCH_VAULT/TaskNotes/Tasks/A shelf above the desk would keep the table free for drawing.md" ]] || fail "nothing was planned"
  keys -k Return; keys -k Down; where 'What crossed your mind' >/dev/null || fail "CAUGHT is not below"
}
section_past() {  # step back from now: a week, a month, a year; what a day held; the way back
  day_vault; real_home '# Goals\n## Speak French at work\n- [ ] A first interview\n# Around the goals\n## Where I am going\n- I want to work in French.\n'
  done_on() { printf -- "---\nmdbase_type: task\nid: %s\ntitle: %s\nstatus: done\ncompletedDate: '%s'\nprojects: [%s]\n---\n" "$1" "$1" "$2" "$3" >"$DAY_VAULT/Tasks/$1.md"; }
  done_on 'Read a page aloud' 2026-12-13 'Speak French at work'; done_on 'Call the bank' 2026-12-02 ''; done_on 'Speak with Marie' 2026-07-20 'Speak French at work'
  notes >"$tmp/notes-before"
  open_at past; keys -k Down; shot past-week
  where 'I want to work in French' >/dev/null; where 'ahead: A first interview' >/dev/null
  where 'Sunday 13 December' >/dev/null; where '✓ Read a page aloud' >/dev/null  # the last day that held something
  keys -k Left; where 'Sunday 13 December' >/dev/null || fail "it left the week"
  keys -k Down -k Left; where '✓ Call the bank' >/dev/null; shot past-month
  keys -k Down -k Left; where 'Monday 20 July' >/dev/null; shot past-year
  keys -k Up; ! where 'Monday 20 July' 2>/dev/null || fail "a day out of sight is still open"
  keys -k Up -k Up; where 'AFTER THAT' >/dev/null 2>&1 || where 'Go to the Chinese church' >/dev/null
  rm "$DAY_VAULT/Tasks/Speak with Marie.md"; printf -- '---\ntitle: [broken\n---\n' >"$DAY_VAULT/Tasks/broken.md"
  keys b; where "Couldn't read the full plan" >/dev/null; shot past-broken
}

section_pause() {  # YouTube comes to the front while something is planned
  day_vault; real_home '# Goals\n## Speak French at work\n'
  # A window called TITLE; its class is that of a browser unless named.
  browse() { foot --app-id "${2:-zen-beta}" --title "$1" --override=locked-title=yes sleep 600 >/dev/null 2>&1 & page=$!; for _ in {1..60}; do sleep .05; done; settled; }
  leave() { kill "$page"; wait "$page" 2>/dev/null || true; sleep .2; settled; }
  here() { where 'opens by itself' >/dev/null; }
  gone() { [[ -z $(ask find 'opens by itself' 1) ]] || fail "$1"; }
  counted() { python3 -c 'import json,sys; sys.exit(json.load(open(sys.argv[1]))["days"]["2026-12-15"]["YouTube"] != json.loads(sys.argv[2]))' "$XDG_STATE_HOME/perseverance-ai/home/pause.json" "$1" || fail "not counted as $1"; }
  export FAKE_NOW=2026-12-15T09:00
  start_panel pause-free; browse 'A film - YouTube — Zen Browser'; gone "it came up with nothing planned"; leave; stop_panel
  export FAKE_NOW_FILE="$tmp/now"; echo 2026-12-15T10:29:57 >"$FAKE_NOW_FILE"  # the time comes while he is there
  start_panel pause-begins; browse 'A film - YouTube — Zen Browser'; gone "it came up too early"
  echo 2026-12-15T10:30:01 >"$FAKE_NOW_FILE"; sleep 2; here; click "I'M INTENTIONAL"; leave; stop_panel; unset FAKE_NOW_FILE
  rm "$XDG_STATE_HOME/perseverance-ai/home/pause.json"
  export FAKE_NOW=2026-12-15T10:45                                # the church is planned from 10:30 to 12:00
  start_panel pause
  browse 'How to use YouTube — Zen Browser'; gone "it came up for a page about YouTube"; leave
  browse 'A film - YouTube' foot; gone "it came up for a window that is no browser"; leave
  browse 'Is Asura Scans down? : r/manhwa — Zen Browser'; gone "it came up for a page about AsuraScans"; leave
  browse 'Asura Scans - Read Manga, Manhwa & Manhua Online — Zen Browser'; where AsuraScans >/dev/null; leave
  rm "$XDG_STATE_HOME/perseverance-ai/home/pause.json"
  browse '(3) YouTube — Zen Browser'; here; shot pause; where 'NOW, UNTIL 12:00' >/dev/null
  for _ in {1..300}; do [[ -z $(ask find 'opens by itself' 1) ]] && break; sleep .1; done; settled; gone "it did not open by itself"
  counted '{"waited": 1}'; leave
  browse 'A film - YouTube — Zen Browser'; gone "the same visit was asked about twice"; leave; stop_panel
  start_panel pause-start; browse 'A film - YouTube — Zen Browser'; here
  click 'Go to the Chinese church'; counted '{"waited": 1, "started": 1}'; grep -qx enter_empty_workspace "$HOME_LOG" || fail "the task was not started"
  leave; stop_panel
  start_panel pause-left; browse 'A film - YouTube — Zen Browser'; where 'BACK TO Go to the' >/dev/null; leave; counted '{"waited": 1, "started": 1, "left": 1}'; stop_panel
  start_panel pause-meant; browse 'A film - YouTube — Zen Browser'; click "I'M INTENTIONAL"; gone "it stayed"; leave; stop_panel
  start_panel pause-off; browse 'A film - YouTube — Zen Browser'; click 'NOT TODAY ANY MORE'; leave; stop_panel
  counted '{"waited": 1, "started": 1, "left": 1, "intentional": 1, "off": 1}'
  start_panel pause-quiet; browse 'A film - YouTube — Zen Browser'; gone "it came up after NOT TODAY ANY MORE"; leave; stop_panel
  [[ $(python3 -c 'import json,sys; print([t["title"] for t in json.load(open(sys.argv[1]))["things"]])' "$DAY_VAULT/Perseverance/Phone/day.json") == "['Go to the Chinese church']" ]] || fail "the phone was not told the plan"
  open_at pause-evening; keys b; where 'The pause came up 5 times' >/dev/null; shot pause-evening
  click 'NOT REALLY'; ! where 'The pause came up' 2>/dev/null || fail "it still asks"
  grep -q '"2026-12-15": "no"' "$XDG_STATE_HOME/perseverance-ai/home/pause.json" || fail "the answer was not kept"
  unchanged
}
section_resume() {  # start, stop with a line, undo, go back, continue, close the day and return the next morning
  day_vault; real_home '# Goals\n## Speak French at work\n'
  church='Go to the Chinese church.md'
  export FAKE_NOW=2026-12-15T10:32
  open_at resume-start; keys -k Return; stop_panel                # START: a fresh workspace, and no note is opened
  left "[\"$church\", {}]"
  export FAKE_NOW=2026-12-15T10:50
  # The packaged panel and launcher script, as Super+N uses them.
  config=$PANEL_PACKAGE/share/perseverance/home start_panel resume-packaged
  config=$PANEL_PACKAGE/share/perseverance/home
  "$PANEL_PACKAGE/bin/perseverance-panel-toggle" card; settled; shot resume-card
  "$PANEL_PACKAGE/bin/perseverance-panel-toggle" HEADLESS-1 5 resume; settled
  keys 'from the package' -s 100 -k Return; stop_panel
  config=$root/quickshell/home
  left "[null, {\"$church\": \"from the package\"}]"
  "$PERSEVERANCE_HOME_CMD" undo-place >/dev/null
  ! "$PANEL_PACKAGE/bin/perseverance-panel-toggle" card || fail "a card without a panel"
  open_at resume-stop resumeOn; shot resume-asked                 # its own shortcut asks at once
  keys 'snc: ask about the choir' -s 100 -k Return; shot resume-saved  # letters that are shortcuts stay text
  left "[null, {\"$church\": \"snc: ask about the choir\"}]"
  click UNDO; left "[\"$church\", {}]"
  keys -k n; toggle                                               # back to it
  keys -k s -s 100 'Ask about the choir' -s 100 -k Return; stop_panel
  left "[null, {\"$church\": \"Ask about the choir\"}]"
  export FAKE_NOW=2026-12-15T13:00
  open_at resume-place resumeOn; shot resume-place
  keys -k Return; stop_panel                                      # Enter continues the place that comes first
  printf 'enter_empty_workspace\nclasses_on 7\nclasses_on 7\ngo_to 7\nclasses_on 7\nenter_empty_workspace\n' >"$tmp/expected"
  same "$tmp/expected" "$HOME_LOG" "desktop calls"; unchanged
  export FAKE_NOW=2026-12-15T21:30
  open_at resume-late; keys t; stop_panel                          # what was left goes to tomorrow, and its line with it
  left "[null, {\"$church\": \"Ask about the choir\"}]"
  ! grep -rqF 'choir' "$DAY_VAULT" || fail "a line reached the vault"
  grep -qF "planned: '2026-12-16T10:30'" "$DAY_VAULT/Tasks/$church" || fail "the task was not moved"
  export FAKE_NOW=2026-12-16T08:00
  open_at resume-morning resumeOn; shot resume-morning; where 'Ask about the choir' >/dev/null; stop_panel
  "$PERSEVERANCE_HOME_CMD" undo-change >/dev/null; unchanged
}

section_coach() {  # learn two applications, change them on home, continue, get stuck, finish
  day_vault; real_home '# Goals\n## Speak French at work\n'
  export FAKE_NOW=2026-12-15T10:32 weekend='Describe your weekend aloud.md'
  card() { [[ $(call card) == "$1" ]] || fail "the card is not $1"; settled; }
  opens() { python3 -c '
import json, sys
found = [[k["projects"], [s["target"] for s in k["steps"]], k.get("workspace", 0)] for k in json.load(open(sys.argv[1]))["kits"]]
sys.exit(found != json.loads(sys.argv[2]))' "$XDG_STATE_HOME/perseverance-ai/today/kits.json" "$1" || fail "START does not open $1"; }
  start_panel coach
  card false                                                      # nothing was started: the shortcut shows home
  toggle; keys x -k Return; shot coach-full
  card true; shot coach-stop                                      # the same shortcut again asks where to stop
  keys 'Start with Saturday' -s 100 -k Return; shot coach-learn
  left "[null, {\"$weekend\": \"Start with Saturday\"}]"
  keys -k Return; shot coach-done                                 # YES, NEXT TIME
  opens '[[["French"], ["anki.desktop", "zen.desktop"], 0]]'
  toggle; keys xm; shot coach-home                                # past the church, which is planned for now
  click '▸ CONTINUE OPENS'; click '+ AN APP OR PAGE'
  keys 'kiw'; shot coach-adding; keys -k Return
  click '+ AN APP OR PAGE'; keys 'www.lemonde.fr/langue' -s 100 -k Return
  click 4; shot coach-edited; click SAVE
  opens '[[["French"], ["anki.desktop", "zen.desktop", "kiwix.desktop", "https://www.lemonde.fr/langue"], 4]]'
  keys -k n; shot coach-again                                     # CONTINUE; the page opens the browser by itself
  click "I'M STUCK"; keys 'I forgot the words' -s 100 -k Return; shot coach-step
  click "I'LL DO THAT"
  left "[\"$weekend\", {\"$weekend\": \"Say one sentence: where were you on Saturday at ten?\"}]"
  unchanged; click DONE; shot coach-finished                      # nothing is asked: the answer is known
  left '[null, {}]'; grep -qF 'completedDate: "2026-12-15"' "$DAY_VAULT/Tasks/$weekend" || fail "it is not done"
  click UNDO; unchanged; left "[\"$weekend\", {\"$weekend\": \"Say one sentence: where were you on Saturday at ten?\"}]"
  toggle; keys p; click 'Sort the photos'; shot coach-row; keys m   # a loose end can be set up before it is ever started
  click 'OPENS…'; shot coach-row-open; click 2; click SAVE
  opens '[[["French"], ["anki.desktop", "zen.desktop", "kiwix.desktop", "https://www.lemonde.fr/langue"], 4], [[], [], 2]]'
  printf '["smaller", {"title": "Describe your weekend aloud", "words": "I forgot the words", "before": []}]\n' >"$tmp/expected"
  same "$tmp/expected" "$DAY_LOG" "more than the name and the words was sent"
  printf '%s\n' enter_empty_workspace 'classes_on 7' 'go_to 4' 'launch_app anki.desktop' 'launch_app kiwix.desktop' 'open_uri https://www.lemonde.fr/langue' >"$tmp/expected"
  same "$tmp/expected" <(grep -v '^windows\|^browser' "$HOME_LOG") "desktop calls"; unchanged
}

section_prepare() {  # something to say: asked once, prepared, used on the card, put away, switched off
  day_vault; real_home '# Goals\n## French\nAround B1.\n'
  export FAKE_NOW=2026-12-15T10:32 weekend='task:Tasks/Describe your weekend aloud.md'
  prepared() { python3 -c '
import json, sys
state = json.load(open(sys.argv[1]))
found = [state["allowed"], {k.split("/")[1]: v["question"] for k, v in state["ready"].items()}, state["missing"]]
sys.exit(found != json.loads(sys.argv[2]))' "$XDG_STATE_HOME/perseverance-ai/home/prepared.json" "$1" || fail "what is prepared is not $1"; }
  state="$XDG_STATE_HOME/perseverance-ai/home"
  open_at prepare; keys x; shot prepare-ask
  click 'SHOW ME ONE FIRST'; where 'Racontez un bon moment' >/dev/null  # it starts by itself, with the question on the card
  prepared '[{}, {"Describe your weekend aloud.md": "Racontez un bon moment de votre week-end."}, {}]'
  stop_panel; rm "$state/resume.json" "$state/prepared.json"; : >"$DAY_LOG"
  open_at prepare; keys x
  click 'YES, FOR FRENCH'; shot prepare-ready
  prepared '[{"French": true}, {"Describe your weekend aloud.md": "Racontez un bon moment de votre week-end."}, {}]'
  echo '{"allowed": {"French": true}}' >"$state/prepared.json"      # START before it is ready: it arrives on the card
  keys -k Return; shot prepare-speak
  click 'to unwind'; click 'HOW COULD IT BEGIN?'; shot prepare-help; where 'décompresser' >/dev/null
  click "I'VE SAID IT"; keys 'to refuse' -s 100; shot prepare-said
  click 'SAVE THE WORD'; where '“to refuse” is saved' >/dev/null; shot prepare-after
  prepared '[{"French": true}, {}, {"French": ["to refuse"]}]'
  click 'ONE MORE'; where 'Qui avez-vous vu dimanche' >/dev/null
  click 'NOT THIS'; shot prepare-away
  click 'BRING IT BACK'; click 'NOT THIS'; click 'STOP PREPARING'; shot prepare-off
  prepared '[{"French": false}, {}, {"French": ["to refuse"]}]'
  toggle; keys m; click '▸ OPENS NOTHING YET'; shot prepare-opens; click 'SOMETHING TO SAY'; click BACK  # switched on again
  prepared '[{"French": true}, {"Describe your weekend aloud.md": "Qui avez-vous vu dimanche ?"}, {"French": ["to refuse"]}]'
  shot prepare-on; stop_panel
  grep -qF 'Around B1.' "$DAY_LOG.prompts" || fail "the goal was not sent"
  one="[\"prepare\", \"$weekend\"]"
  printf '%s\n' "$one" "$one" "[\"prepare\", \"$weekend\", \"--another\"]" "$one" >"$tmp/expected"
  same "$tmp/expected" "$DAY_LOG" "calls"; unchanged
}

section_aloud() {  # SPEAK: asked once, recorded, written down here, one correction; not wanted, broken; the month's recording
  day_vault; real_home '# Goals\n## French\nAround B1.\n'
  export FAKE_NOW=2026-12-15T10:32
  state="$XDG_STATE_HOME/perseverance-ai"; mkdir -p "$tmp/bin" "$state/home"
  python3 -c '
import sys, wave
with wave.open(sys.argv[1], "wb") as f: f.setnchannels(1), f.setsampwidth(2), f.setframerate(16000), f.writeframes(b"\x00\x40\x00\xc0" * 160000)' "$tmp/sample.wav"
  printf '#!%s\nimport shutil, signal, sys\nprint("on", file=open("%s", "a"))\nsignal.signal(signal.SIGINT, lambda *_: None)\nsignal.pause()\nshutil.copy("%s", sys.argv[-1])\n' "$(command -v python3)" "$tmp/recorded" "$tmp/sample.wav" >"$tmp/bin/pw-record"  # like the real one it takes an interrupt that its parent ignores
  printf '#!%s\necho "$2" >>"%s"; exec sleep 30\n' "$(command -v bash)" "$tmp/played" >"$tmp/bin/pw-play"; sed -i 's/\$2/$1/' "$tmp/bin/pw-play"
  printf '#!%s\necho "Dimanche je suis mangé dehors parce qu’il faisait beau. $(printf "Et puis je suis rentré chez moi. %%.0s" {1..20})"\n' "$(command -v bash)" >"$tmp/bin/ear"; chmod +x "$tmp"/bin/*
  echo "{\"ear\": [\"$tmp/bin/ear\"]}" >"$tmp/settings.json"; export PERSEVERANCE_SETTINGS="$tmp/settings.json" PATH="$tmp/bin:$PATH"
  echo '{"allowed": {"French": true}}' >"$state/home/prepared.json"
  open_at aloud; keys x -k Return; where '● SPEAK' >/dev/null; shot aloud
  click '● SPEAK'; where 'Your voice becomes text' >/dev/null; shot aloud-asked; [[ ! -e $tmp/recorded ]] || fail "it recorded before he answered"
  click 'YES, ONE CORRECTION'; where 'Speak. 0:' >/dev/null; shot aloud-recording
  click 'NOT THIS ONE'; where '● SPEAK' >/dev/null; sleep .3; [[ -z $(find "$state/aloud" -name '*.wav') ]] || fail "what he did not want is still there"
  click '● SPEAK'; where 'Speak. 0:' >/dev/null; sleep .4; click "THAT'S IT"; where 'Dimanche je suis mangé dehors' >/dev/null; where '« j’ai mangé dehors »' >/dev/null; shot aloud-heard
  where 'This is your recording of December' >/dev/null; [[ $(find "$state/aloud" -name '*.wav') == "$state/aloud/2026-12-French.wav" ]] || fail "not exactly the recording of the month is kept"
  click 'PRACTISE THE BETTER ONE'; click 'SAVE THE WORD'; grep -q 'mangé dehors' "$state/home/prepared.json" || fail "it does not come back"
  click 'ONE MORE'; click '● SPEAK'; where 'Speak. 0:' >/dev/null; toggle; sleep .5; [[ -z $(pgrep -f "$tmp/bin/pw-record" || true) ]] || fail "it goes on recording behind the panel"
  toggle; [[ $(find "$state/aloud" -name '*.wav' | wc -l) == 1 ]] || fail "a recording he left is kept"
  toggle; keys b; click 'FRENCH · DEC 2026'; for _ in {1..100}; do grep -qs 2026-12-French "$tmp/played" && break; sleep .05; done; grep -qs 2026-12-French "$tmp/played" || fail "it is not played"; shot aloud-back
  click delete; click 'really delete it?'; [[ -z $(find "$state/aloud" -name '*.wav') ]] || fail "it is not deleted"; [[ -z $(ask find 'HEAR YOURSELF' 1) ]] || fail "it is still offered"
  [[ $(grep -c '^The spoken language' "$DAY_LOG.prompts") == 1 ]] || fail "more than one text was sent"; ! grep -A3 '^The spoken language' "$DAY_LOG.prompts" | grep -q 'weekend aloud' || fail "the name of the task was sent"
  unchanged
}

section_phone() {  # the phone is told the tasks and a few things to say; what was done there stands here at the next look
  day_vault; real_home '# Goals\n## French\nAround B1.\n'
  export FAKE_NOW=2026-12-15T10:32 FAKE_PHONE=1
  phone="$DAY_VAULT/Perseverance/Phone" state="$XDG_STATE_HOME/perseverance-ai/home"; mkdir -p "$state"
  echo '{"allowed": {"French": true}}' >"$state/prepared.json"
  told() { python3 -c 'import json, sys; plan = json.load(open(sys.argv[1])); sys.exit(not eval(sys.argv[2], {"plan": plan, "len": len}))' "$phone/tasks.json" "$1" 2>/dev/null; }
  until_told() { for _ in {1..200}; do told "$1" && return; sleep .1; done; fail "the phone was not told: $1"; }
  start_panel phone; until_told 'len(plan["sets"]) == 3'; settled
  [[ $(grep -c prepare-for-phone "$DAY_LOG") == 3 ]] || fail "more than it wants was prepared"
  python3 -c '
import json, pathlib, sys
phone = pathlib.Path(sys.argv[1]); row = next(r for r in json.load(open(phone / "tasks.json"))["rows"] if "church" in r["title"])
(phone / "changes").mkdir(); (phone / "changes/1797331800000-00aa.json").write_text(json.dumps({"version": 1, "id": row["id"], "rev": row["rev"], "title": row["title"], "what": "done", "at": "2026-12-15T10:30:00+00:00"}))' "$phone"
  toggle; [[ -z $(ask find 'Go to the Chinese church' 1) ]] || fail "it is still offered"; shot phone
  grep -qF 'completedDate: "2026-12-15"' "$DAY_VAULT/Tasks/Go to the Chinese church.md" || fail "it is not done"
  until_told 'plan["taken"] == ["1797331800000-00aa"] and "church" not in str(plan["rows"])'
}

section_letters() {  # what he expects, sealed until its day; how it turned out, taken back; and one sentence, once there are enough
  day_vault; real_home '# Goals\n## French\n'
  letters="$XDG_STATE_HOME/perseverance-ai/home/letters.json"
  kept() { python3 -c '
import json, sys
found = [[x["text"], x["sure"], x["day"], x["end"]] for x in json.load(open(sys.argv[1]))["letters"]]
sys.exit(f"{found}" if found != json.loads(sys.argv[2]) else 0)' "$letters" "$1" || fail "the letters are not $1"; }
  export FAKE_NOW=2026-12-15T10:32
  open_at letters; keys i; where 'I expect that' >/dev/null; [[ -z $(ask find 'SEAL IT' 1) ]] || fail "an empty letter can be sealed"; shot letters
  keys i -s 100 'It rains on Sunday' -k Return; where 'How sure are you' >/dev/null; keys 3 t; shot letters-written
  keys -k Return; where 'Sealed until 16 December.' >/dev/null; [[ -z $(ask find 'It rains' 1) ]] || fail "its words are still there"; shot letters-sealed
  kept '[["It rains on Sunday", 2, "2026-12-16", ""]]'
  keys u; where 'It rains on Sunday' >/dev/null || fail "UNDO lost his words"; kept '[]'; click 'SEAL IT'
  click 'WRITE ANOTHER'; keys 'The train is late' -k Escape; click 'a coin toss'; click 'A DAY LATER'; click 'SEAL IT'; where 'Sealed until 23 December.' >/dev/null
  keys -k Up; where 'What crossed your mind' >/dev/null || fail "CAUGHT is not above"; click LETTERS; where 'I expect that' >/dev/null
  stop_panel; export FAKE_NOW=2026-12-16T10:32
  sed -i 's/2026-12-15/2026-12-16/' "$DAY_VAULT/Tasks/Go to the Chinese church.md"; notes >"$tmp/notes-before"
  open_at letters-day; where 'A letter from you, 15 December' >/dev/null; [[ -z $(ask find 'It rains' 1) ]] || fail "it is open already"; shot letters-day
  click 'OPEN IT'; where 'It rains on Sunday' >/dev/null; shot letters-open
  keys n; where 'It didn’t happen. You were quite sure.' >/dev/null; [[ -z $(ask find 'A letter from you' 1)$(ask find 'How did it' 1) ]] || fail "it asks twice"
  keys u; where 'How did it turn out' >/dev/null; click 'too early'; where 'It asks again on 23 December.' >/dev/null; keys u; click 'never mind'; where 'Gone.' >/dev/null; keys u; settled
  toggle; toggle; keys i y; where 'It happened. You were quite sure.' >/dev/null; kept '[["The train is late", 0, "2026-12-23", ""], ["It rains on Sunday", 2, "2026-12-16", "yes"]]'; keys u; settled
  keys r; where 'Resting.' >/dev/null; [[ -z $(ask find 'A letter from you' 1) ]] || fail "it does not let him rest"; keys r
  toggle; toggle; keys -k Return; toggle; [[ -z $(ask find 'A letter from you' 1) ]] || fail "it lies in the way of his work"; unchanged
  keys i -s 100 o; where 'Too few to say anything yet.' >/dev/null; stop_panel
  python3 -c '
import json, sys
made = [(sure, end) for sure, (yes, no) in enumerate(((3, 2), (5, 2), (5, 3), (4, 1))) for end in ["yes"] * yes + ["no"] * no]
sealed = [{"id": f"s{n}", "text": "x", "sure": n % 4, "made": "2026-12-15", "day": f"2027-01-{n + 10}", "end": "", "ended": ""} for n in range(10)]
json.dump({"undo": None, "letters": sealed + [{"id": str(n), "text": f"The guess number {n}", "sure": sure, "made": "2026-12-01", "day": "2026-12-05", "end": end, "ended": f"2026-12-{n % 9 + 5:02}"}
    for n, (sure, end) in enumerate(made)]}, open(sys.argv[1], "w"))' "$letters"
  open_at letters-after; keys i; where 'and 2 more, for later days' >/dev/null; shot letters-shelf; keys o; where 'When you were “quite sure”, 5 of 8 came true.' >/dev/null; where 'That is closer to “rather”.' >/dev/null; shot letters-after
  click 'a coin toss'; where 'When you said “a coin toss”, 3 of 5 came true.' >/dev/null; keys 4; where 'When you were “certain”, 4 of 5' >/dev/null; keys -k Escape; where 'I expect that' >/dev/null
  echo '{half' >"$letters"; stop_panel; open_at letters-broken; keys i; where 'Your letters can’t be read.' >/dev/null; [[ $(<"$letters") == '{half' ]] || fail "his letters were written over"
}

section_lab() {  # the four experiments, each to its end; what each changes, where he meets it; and that a change goes with its result
  day_vault; python3 "$root/tests/panel/catch-vault.py" "$DAY_VAULT"; export CATCH_VAULT="$DAY_VAULT"; real_home '# Goals\n## French\nAround B1.\n'
  state="$XDG_STATE_HOME/perseverance-ai/home"; mkdir -p "$state"; echo '{"allowed": {"French": true}}' >"$state/prepared.json"
  gone() { [[ -z $(ask find "$1" 1) ]] || fail "“$1” is still there"; }
  export FAKE_NOW=2026-12-15T10:32
  open_at lab; keys f; where 'How do you test an idea' >/dev/null; gone 'When you are 90%'; gone 'Do you know how'; shot lab
  keys -k Return; gone 'SEAL IT, AND BEGIN'; keys y; shot lab-rule; keys -k Return -s 100 8 -k Return -s 100 10 -k Return -s 100 12 -k Return -s 100 y; where '✓ follows' >/dev/null
  keys 1 -k Tab -s 100 2 -k Tab -s 100 2 -k Escape; click 'I THINK IT FOLLOWS'; where '✗ does not · a surprise' >/dev/null; shot lab-tries
  keys x -k Tab -s 100 2 -k Tab -s 100 2 -k Return -s 100 n; where 'Three numbers, please.' >/dev/null
  keys -k Up; where 'What would make' >/dev/null; keys f; where '✓ follows' >/dev/null || fail "looking elsewhere lost what he tried"
  click 'I KNOW THE RULE'; keys 'two more each time' -k Return; where 'By your rule' >/dev/null; keys y n n n; gone 'BREAK THE SEAL'; keys n; shot lab-checks; click 'BREAK THE SEAL'
  where 'Another rule' >/dev/null; where 'The rule was: any three numbers that go up.' >/dev/null; shot lab-rule-found
  click 'YES, DO THAT'; where '✓ It does that now.' >/dev/null; keys -k Return
  where 'When you are 90%' >/dev/null; click 'LIFT THE GLASS'; keys 7 -k Return
  for range in '300 350' '1700 1800' '1000 2000' '150 200' '1 2' '206 206' '1904 1950'; do read -r low high <<<"$range"; keys "$low" -k Return -s 100 "$high" -k Return; done
  where '8 OF 8' >/dev/null; keys 1900 -k Return -s 100 1800; where 'The first number is the lower one.' >/dev/null; gone 'BREAK THE SEAL'; shot lab-sure
  keys -k Tab -s 100 "1 800" -k Return -s 100 1875 -k Return; where 'A little too sure' >/dev/null; where '384400' >/dev/null; shot lab-sure-found; keys y; keys -k Return
  where 'How much of it is left' >/dev/null; keys -k Return; where 'un délai' >/dev/null; shot lab-words; keys -k Return; gone 'un délai'; keys 6; shot lab-week; click 'SEAL IT'
  where 'Sealed until 22 December.' >/dev/null; where 'asks back on 22 December' >/dev/null; where 'Do you know how a bicycle' >/dev/null; gone '1'; shot lab-planted
  keys -k Return; keys 6 -k Return; where 'Draw what is missing' >/dev/null; gone 'IT IS DRAWN'
  point 1100 560 960 420; settled; point 960 420 820 560; settled; where 'IT IS DRAWN' >/dev/null; shot lab-drawing; keys -k Return; where 'The bright one' >/dev/null
  click 'MINE TOO'; click 'NOT QUITE' 2; click 'MINE TOO' 3; click 3; shot lab-judged; click 'BREAK THE SEAL'; where 'One part would not work.' >/dev/null; shot lab-bike-found; click 'YES, DO THAT'
  keys k; where 'Of eight ranges you were 90%' >/dev/null; shot lab-known; keys w; where 'BEFORE A DECISION' >/dev/null; where 'SAY IT BACK' >/dev/null; shot lab-changed
  # what they changed, where he works
  keys i; keys i -s 100 'The parcel comes' -k Return; keys 4; click 'SEAL IT'; where 'What could come between?' >/dev/null; keys 'a strike' -s 100; shot lab-letter; keys -k Return; where 'Sealed until' >/dev/null
  grep -qF '"between": "a strike"' "$state/letters.json" || fail "what could come between is not kept"
  keys c; click 'How does a heat pump'; click 'JUST SHOW ME'; click 'SAY IT BACK'; where 'The answer is away' >/dev/null; gone 'Cold air still'; shot lab-away
  keys 'Outside is still warmer than the fluid' -k Return; where 'Cold air still' >/dev/null; shot lab-back; click 'I HAD IT'; where 'Noted.' >/dev/null; gone 'I HAD IT'; ! grep -rq 'Outside is still' "$state" "$DAY_VAULT" || fail "his own words are kept"; notes >"$tmp/notes-before"  # what he read is marked in the vault
  keys g g; keys w -s 100 'Yes, that is it' -k Return; grep -qF 'what would show them that they are wrong' "$DAY_LOG.prompts" || fail "the Council was not told"; unchanged
  # a week later
  stop_panel; export FAKE_NOW=2026-12-22T10:32; open_at lab-week; where 'A letter from you' >/dev/null; gone 'Eight French words'
  keys i; where 'What could come between: a strike' >/dev/null; keys y; where 'Eight French words ask' >/dev/null; keys r; gone 'Eight French words'; keys r; where 'Eight French words ask' >/dev/null; shot lab-now; keys f; where '1 OF 8' >/dev/null; gone 'un délai'
  for word in 'délai' "joindre quelqu'un" 'justificatif' 'par contre' '' 'relancer' 'le point'; do [[ -z $word ]] || keys "$word"; keys -k Return; done
  where 'BREAK THE SEAL' >/dev/null; keys 'un acompte' -k Return; where '5 of 8' >/dev/null; where 'Missing: en revanche · un préavis · faire le point' >/dev/null; shot lab-week-found
  click 'YES, DO THAT'; keys -k Return; where 'All four are open.' >/dev/null; shot lab-all; grep -qF '"un préavis": ["2026-12-23", "2026-12-25", "2026-12-29"]' "$state/prepared.json" || fail "the words do not come back"
  keys k; click delete 3; click 'really delete it, and what it changed?'; where 'Gone, and with it' >/dev/null; ! grep -q 'préavis' "$state/prepared.json" "$state/lab.json" || fail "something of it is left"
  keys w; gone 'WORDS THAT WENT'; click 'switch off'; gone 'BEFORE A DECISION'; unchanged; stop_panel
  echo '{half' >"$state/lab.json"; open_at lab-broken; keys f; where 'What you found in the lab can’t be read.' >/dev/null; [[ $(<"$state/lab.json") == '{half' ]] || fail "it was written over"
}

"section_$PANEL_SECTION"
[[ -z $qs_pid ]] || stop_panel
if grep -hE ' WARN| ERROR' "${logs[@]}" 2>/dev/null | grep -vE 'portal|textinput|keyboard.leave'; then fail "Quickshell warnings"; fi
