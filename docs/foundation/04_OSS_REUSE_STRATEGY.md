# 04 — Open-Source Reuse Strategy

## Decision rule

Before building a subsystem:

1. Is there an upstream tool that already owns this domain well?
2. Can we consume a bounded read interface rather than mirror its state?
3. Would adoption create a second authority?
4. Is the maintenance/privacy cost lower than the expected behavioral value?

## Matrix

| Project / capability | Decision | Why |
|---|---|---|
| **TaskNotes v5 + mdbase** | **ADOPT** | Portable Markdown task model; structured planning; projects/contexts/dates/recurrence; already the planning authority |
| **mdbase-tasknotes (`mtn`)** | **ADOPT/EVALUATE immediately** | Direct Markdown access without Obsidian; JSON/scriptable; removes need for custom YAML/recurrence parser |
| **ActivityWatch 0.14.x** | **ADOPT** | Local-first passive observation; canonical events; desktop/browser/Android; multi-device sync |
| **aw-sync + Syncthing** | **ADOPT if live tests pass** | Matches existing local-first transport; each device owns its own data |
| **aw-watcher-web** | **ADOPT** | Browser evidence without a custom browser bridge |
| **aw-watcher-anki** | **EVALUATE** | Actual Anki review events may be stronger than app-open telemetry; community-maintained, so test compatibility first |
| **Tasker** | **KEEP** | Excellent low-friction explicit actions, notification/card UI and offline phone transport |
| **Syncthing** | **KEEP** | Existing local-first transport; avoid introducing cloud sync authority |
| **Super Productivity** | **REFERENCE, do not adopt as task authority** | Excellent capture→plan→focus→review UX; adopting it would duplicate TaskNotes |
| **Taskwarrior** | **REFERENCE** | Strong low-friction/open-data philosophy and CLI patterns; no need for second task DB |
| **HPI (Human Programming Interface)** | **REFERENCE; maybe later** | Excellent source-adapter philosophy; useful if source count becomes large; premature dependency now |
| **Promnesia** | **LATER / optional** | Valuable retrospective "where did I see this?" context; not a real-time intention/action sensor |
| **OpenRecall** | **OPTIONAL later** | Fully open screenshot memory; richer context but much higher data/privacy/storage burden than core requires |
| **screenpipe** | **OPTIONAL experimental** | Very rich accessibility/OCR/audio context; heavy resources/data and currently source-available/commercial-license mainline; not required for core loop |
| **Loop Habit Tracker** | **REFERENCE** | Simple offline habit UX; do not create separate habit authority until TaskNotes recurrence is proven insufficient |
| **Beeminder-style commitment** | **REFERENCE / explicit opt-in only** | Useful escalation for selected goals; conflicts with autonomy if automatic |
| **OpenSpec** | **REFERENCE, not install now** | Its change-spec discipline is useful; existing ADR/tests/docs can implement the pattern without another framework |
| **TaskNotes hosted app / mdbase Connect** | **DO NOT adopt now** | Existing Syncthing-based vault workflow already owns sync; avoid competing sync systems |
| **Home Assistant / n8n / generic automation bus** | **REJECT for core** | Large unrelated orchestration layer; project does not need another control plane |
| **vector DB / universal RAG** | **REJECT for core** | Wrong abstraction for current-intent and outcome problem |
| **multi-agent framework** | **REJECT for core** | Adds coordination/state complexity before a single closed loop is proven |

## 1. TaskNotes / mdbase

Current TaskNotes v5 uses a portable task model on Markdown/mdbase.

Preferred adapter strategy:

```text
mtn --path <vault> <read/query command> --json
                  ↓
strict bounded parser
                  ↓
IntentCandidate[]
```

Rules:
- pin/package the CLI through Nix or repository tooling;
- use explicit vault path;
- enforce timeout/output bounds;
- use read/query commands in Perseverance;
- never grant arbitrary mutating CLI authority to model code;
- validate actual JSON shape with fixtures before production use.

Do not let the core understand every TaskNotes YAML field.

## 2. ActivityWatch

ActivityWatch 0.14 introduced the capability set the project was previously approximating itself:
- canonical processed activity;
- AFK;
- desktop/window;
- browser;
- Android;
- multi-device merging;
- local-first sync.

Preferred strategy:

```text
ActivityWatch canonical query
        ↓
bounded local adapter
        ↓
Observation[]
```

Do not ingest the full raw history into Perseverance unless a specific feature proves it necessary.

## 3. Rich screen-memory tools

OpenRecall and screenpipe are tempting because they can reconstruct context missed by app/title telemetry.

Use a **capability escalation principle**:

```text
cheap low-data evidence sufficient?
        YES → stop
        NO
        ↓
is richer evidence necessary for a high-value use case?
        NO → stop
        YES
        ↓
evaluate optional local screen-memory source
```

Potential future use:
- reconstruct precise "where was I?" resume capsule;
- retrieve a lost visual context;
- investigate repeated ambiguous activity classifications.

Do not make 24/7 screenshots/audio a prerequisite for task initiation.

## 4. HPI pattern worth stealing

HPI's valuable idea is not necessarily its package. It is:

```text
messy personal source
      ↓
source-specific adapter
      ↓
ordinary typed/iterable data
```

Perseverance should follow the same philosophy:
- adapters own source weirdness;
- core consumes stable semantic types;
- no source-specific parsing leaks upward.

Only introduce an adapter registry/framework if the concrete source set actually demands it.

## 5. Super Productivity patterns worth stealing

Useful references:
- quick natural-language capture;
- explicit day plan;
- visible timebox;
- focus session tied to a task;
- end-of-day review.

Do not copy:
- a second complete task store;
- duplicate calendar ownership;
- UI complexity unrelated to the closed loop.

## 6. Taskwarrior patterns worth stealing

Taskwarrior explicitly values:
- low-friction capture;
- low complexity;
- open data;
- composability.

These are stronger design constraints for Perseverance than feature parity with productivity suites.

## 7. Promnesia as future "context memory"

Promnesia indexes URLs and their context across sources. It is potentially excellent for:
- "why did I save/open this?";
- "where did I encounter this source?";
- fast return to a research context.

This belongs to **resume/research context**, not activity judgment.

## References

- TaskNotes 5 / Obsidian: https://tasknotes.dev/obsidian/
- `mdbase-tasknotes`: https://tasknotes.dev/mdbase-tasknotes-cli/
- ActivityWatch releases: https://github.com/ActivityWatch/activitywatch/releases
- ActivityWatch canonical data: https://docs.activitywatch.net/en/latest/examples/querying-data.html
- ActivityWatch sync: https://docs.activitywatch.net/en/latest/syncing.html
- Super Productivity: https://github.com/super-productivity/super-productivity
- Taskwarrior philosophy: https://taskwarrior.org/docs/philosophy/
- HPI: https://github.com/karlicoss/HPI
- Promnesia: https://github.com/karlicoss/promnesia
- OpenRecall: https://github.com/openrecall/openrecall
- screenpipe: https://github.com/screenpipe/screenpipe
- Loop Habit Tracker: https://github.com/iSoron/uhabits
- OpenSpec: https://github.com/Fission-AI/OpenSpec
