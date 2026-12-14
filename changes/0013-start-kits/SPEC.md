# Change 0013 — Start kits: one press opens what a task needs

Status: approved by the user 2026-12-14 with decision A1, together with [ADR 0012](../../docs/adr/0012-start-kits.md); implemented, live check pending. See [evidence](EVIDENCE.md). Builds on [0010](../0010-today-view/EVIDENCE.md), [0011](../0011-today-shortcut/EVIDENCE.md) and [0012](../0012-planner-friction/EVIDENCE.md).

## Why

The user's French task opens only its task note. The user asked for **Start**: one press that opens a fresh workspace with the practice material and the tools they study with. They want the planner to suggest the kit and the user to approve it.

Their choices:
- **Steps:** practice note, Anki, a ChatGPT languages project, LearnHarness, and a dictation reminder.
- **Who sets it up:** the planner suggests, the user approves.
- **Where:** a fresh workspace.
- **Timer:** a small one in the bar. That is the next unit, 0014.

Installed and checked:

| Application | Desktop entry |
| --- | --- |
| Anki | `anki.desktop` |
| ChatGPT desktop | `chatgpt.desktop`, which also handles https |
| LearnHarness | `learnharness.desktop` |
| Obsidian | `md.obsidian.Obsidian.desktop` |
| Zen | `zen-beta.desktop` |
| hyprwhspr dictation | Super+C |

## Behavior

### 1. A kit

A kit is attached to one or more project names. It holds up to 5 steps, in order:

| Kind | Content | Opens with |
| --- | --- | --- |
| `note` | vault-relative note, optional heading | Obsidian URI (existing builder) |
| `app` | installed desktop-entry ID | `Gio.DesktopAppInfo.launch` (no arguments) |
| `link` | https URL, optional desktop-entry ID | that application's `launch_uris`, or the default handler |
| `hint` | `dictation` | a desktop notification: "Super+C dictates; you'll see what you said." |

Kits live in `~/.local/state/perseverance-ai/today/kits.json` (directory `0700`, file `0600`, atomic writes, versioned, size-bounded). They are never in the vault.

### 2. The planner proposes a kit

- **Prompt.** The planner prompt gains one optional output field, `start_kit` (null, or `{project, steps}`), and one rule: "Propose a Start kit only when the user asks for one. Use only names and URLs the user wrote."
- **Context.** The project names that already have kits are added, so new tasks reuse the same project label. No step contents are sent.
- **Validation.** Code resolves each step against the user's own messages in this conversation:
  - an application name must appear in a user message and match exactly one installed desktop entry by `Name` (case-insensitive);
  - a URL must appear verbatim in a user message and be https;
  - a note name must appear in a user message and resolve to exactly one vault note (heading optional, checked against the note);
  - a hint must be `dictation`.
  - Anything else is rejected and shown as "(ignored …)".
- **Approval.** The terminal shows the resolved steps (application names with IDs, the full URL, the note path) and asks "Save this Start kit for <project>? [y/N]". It replaces an existing kit for that project only on `y`.
- **Example.** "For French speaking, open my Care conversations note, Anki, my ChatGPT languages project https://chatgpt.com/…, LearnHarness, and remind me about dictation."

### 3. The Today window shows Start

- **Project names.** The reader exposes each task's `projects` as plain strings: wikilink brackets and aliases stripped, at most 10 per task, 120 characters each. They are used only for kit matching and are not added to Current Situation or the planning context.
- **Rows with a kit.** A Now, Choose or Today row whose task has a project with a kit gets **Start** (Enter when that row is selected or is the Now item), with "Opens: Care conversations · Anki · ChatGPT · LearnHarness". **Open task note** stays available.
- **Rows without a kit** behave as before.

### 4. Start

1. Switch to an empty workspace with `hyprctl dispatch`, using the Lua dispatcher form verified on this Hyprland 0.57.0.
2. Run the steps in order.
3. For an application that is already running elsewhere (today: Obsidian on workspace 5, ChatGPT in the special workspace), **move its existing window to the task workspace** (decision A below) instead of opening a second one. Other windows are never touched; nothing is closed.
4. Show the hint, if any.
5. Close the Today window.

- **Failure.** If any step fails, the window stays open and lists each failed step with Retry; steps that worked are not repeated.
- **Duplicate presses.** A second Start within 10 seconds is ignored.
- **No outcome.** Nothing about the outcome is recorded.

### Decision A (needs your answer with approval)

Single-window apps that are already open (Obsidian, ChatGPT, Anki) cannot open a second window on the new workspace.

| Option | Effect |
| --- | --- |
| **A1, recommended:** move them to the task workspace on Start | The workspace really holds everything. Afterwards, ChatGPT stays on the task workspace until you send it back (Super+Shift+I behaviour is unchanged otherwise). |
| A2: leave them where they are | The fresh workspace gets only newly started apps. Already-open apps are raised on their own workspace, so you jump between workspaces. |

## Implementation scope

- `integrations/tasknotes/read.ts` emits `projects`, and the pinned collector is rebuilt. Read-boundary tests and the fixtures are updated.
- `today.py`:
  - kit model, store and validation;
  - matching rows to kits;
  - `Session.start()` with an injected launcher and an injected workspace dispatcher.
- `planning.py`:
  - schema field `start_kit` and the prompt rule;
  - kit-project names in the context;
  - the resolver/validator (installed desktop entries enumerated through `Gio.AppInfo.get_all()`, or an injectable list for tests).
- `planning_cli.py`: present the kit and save only on `y`.
- `today_gtk.py`: the Start button, "Opens:" line, failure/Retry state, and hint notification.
- The `today` and `plan` packages gain what they need: `hyprctl` from the system PATH; `pygobject` for desktop-entry lookup in `plan`.
- No `~/NixOS` change beyond the usual re-pin.

## Acceptance

Offline (`tests/today_smoke.py`, `tests/planning_smoke.py` and the read-boundary tests, all in the isolated gate):

1. Kit validation, against fixture desktop entries and a fixture vault:
   - Accepted: names, URLs and notes typed by the user. Each resolves to one installed app, one https URL or one existing note or heading.
   - Rejected:
     - a name the user didn't type;
     - an ambiguous app name;
     - a non-https or not-typed URL;
     - a missing note or heading;
     - path traversal;
     - an unknown hint;
     - more than 5 steps;
     - any extra field (command, arguments, path).
2. The planner shows a proposed kit with resolved details. Declining leaves the kit store untouched; accepting writes `kits.json` (`0600`) and replaces only that project's kit. Model calls and prompts are unchanged when the user doesn't ask for a kit.
3. Reader:
   - `projects` appear for planner-written tasks and for wikilink projects;
   - they are bounded;
   - Current Situation and the planning prompt do not contain them.
4. Today:
   - a task whose project has a kit shows Start with the "Opens:" list, and others do not;
   - Enter rules are unchanged (nothing opens without a selection in Choose);
   - Start calls the workspace dispatcher once, then each step in order, through recording stubs;
   - a failing step yields Retry for that step only;
   - a double Start within 10 s runs once;
   - no model provider starts;
   - the vault digest is unchanged.
5. The isolated gate and the NixOS build pass.

Live, after `rebuild` (reported by the user):

6. Ask the planner for a French kit and approve it.
7. Super+I → Start on the French task:
   - a fresh workspace;
   - the note at its heading;
   - Anki, the ChatGPT languages project, LearnHarness;
   - the dictation hint.
   - Record whether the ChatGPT project URL opens inside the desktop app; that is unverified today.
8. Record kit setup time and Start-to-ready time. Note whether the kit pulled you toward writing or chatting instead of speaking (design risk).

## Non-goals

- The bar timer (next unit, 0014).
- Stuck, return points, outcome recording or a "done" button.
- Automatic Start or reminders that start kits.
- Kits for tasks without a project.
- Commands, scripts or arguments in steps.
- Model-chosen URLs or apps the user didn't name.
- Closing or rearranging windows outside the kit.
- Phone support.

## Rollback

Revert the repository commits and the `~/NixOS` re-pin, then rebuild. Delete `~/.local/state/perseverance-ai/today/kits.json`. Tasks keep their `projects` field, which TaskNotes already uses.
