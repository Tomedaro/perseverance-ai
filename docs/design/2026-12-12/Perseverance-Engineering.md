# Perseverance · Technical design and coding-agent handoff

Proposed build sequence · 12 December 2026 · Design basis at `1ebd199`. Read with the experience and interface guide. Begin with §9.1 only. Each subsequent unit needs its own accepted evidence and approval. The deliverable is a design package and synthetic simulator. Live product behaviour must be checked against the actual checkout.

## 9. Implementation plan

### Design boundary

The December brief and current-state evidence define the baseline. ADR 0009 places product code in `~/perseverance-ai` and deployment wiring in a separately reviewed NixOS change. ADR 0010 permits on-demand planning. Foundation 09 A1–A14 and the active roadmap still gate intervention work. Change 0004 resolves the discovery blocker described in 0003. Changes 0005 and 0006 supersede the earlier inventory about absent observation. Use the fixed reminders described in the brief and change 0008 as the baseline. Their effect after 5 December is unknown.

**Proposed sequencing decision.** Test an on-demand, read-only view with a local Open action before expanding Outcome. That is a small planning/navigation change. The full resume, Stuck and intervention loop follows the Outcome gate. If the repository treats even explicit note navigation as Phase 4 preparation, record this narrow sequencing decision in the unit spec and obtain approval before implementation. A8 stands throughout.

### Runtime design

| Component | Owner and input | Output and hard limit |
|---|---|---|
| Activation | GTK 4 / PyGObject, registered application ID, existing Super+I launcher | Present one window, preserve drafts. No provider startup on open. Keep CLI callable. |
| Planning read | Existing pinned read-only companion, explicit timezone and as-of instant | Typed snapshot with source health. Reuse existing mapping and occurrence expansion. No new frontmatter scanner. |
| Current Situation | Existing code combines declared intent and bounded observation | Pure internal estimate with warnings. No write permission and no authority to notify. |
| View selection | Deterministic function over snapshot, explicit UI selection and request | A view name, reason, safe navigation choices and focus. Recomputable. |
| Destination lookup | A user-selected, bounded local reference or the canonical task note | An allowlisted target descriptor. Only the local opener interprets it. No model-supplied path. |
| Planning | Existing sandboxed provider process after explicit Send | Strict proposal and editable buffer. The user can discard everything. |
| Commit | Existing validated planner path plus reviewed command handlers | Per-item write receipts and refreshed state. No arbitrary CLI verbs. |
| Outcome and receptivity | Separate deterministic projections with revision and provenance | Evidence can remain unknown. Receptivity can independently choose silence. |
| Phone | Existing Tasker contracts after on-device verification | Request, pending state, receipt, expiry and result. Syncthing transports files. |

Keep a single Python application process for the UI, local adapters and state transitions. Invoke the existing isolated reader and planner as already bounded. Put blocking work off the UI thread, marshal results to the GTK main loop, and label requests with a monotonically increasing view generation. An older response cannot replace a newer selection. Cancelled or stale model output cannot write. Never replay a write because a window was raised twice.

**Small local state.** Allowed local preferences include timezone, explicitly selected provider, quiet-until, shortcut preferences and opaque approved resource pointers. A return point contains an existing task or goal reference, optional occurrence key, bounded next-move string, locator, user-confirmed timestamp and source revision. Its deletion must leave the canonical task intact. Exclude mirrored status, priorities, schedule, task bodies and inferred personal traits. Keep these records private, removable and local. Store approved links independently of ActivityWatch. A browser observation never becomes a saved URL.

### Entry decision, in order

~~~text
choose_view(request, snapshot, as_of, timezone, policy):
    if request is local quiet or dismiss:
        return the requested local control
    if request is capture:
        return a draft, with Save gated by writer health
    if snapshot is missing, partial, or incompatible:
        return incomplete, with retry and direct TaskNotes access
    if request names a resource or an explicitly selected task:
        return matching choices or one verified target
    if declared intent is ambiguous:
        return a chooser with no preselected action
    if declared intent resolves to one current commitment:
        return that commitment and its best approved destination
    if there are date-level or later timed commitments:
        return Today, labelled with dates or times
    if a user-pinned goal or dated return point is available:
        return an optional way back, labelled with its origin
    return an empty day with Goals, Capture and Plan
~~~

A selected task controls this invocation. It does not declare a new session. Distinct simultaneous commitments stay visible. A named unlinked block is valid on its own. Never attach a similar-looking task by title. The existing resolver decides when a fresh explicit session supersedes an older declaration. Date-only, due-only and unscheduled states cannot mean “now”. A timed task needs a positive explicit duration. Use exclusive interval ends and the existing conservative DST rules. A gap, fold, stale session, missing record or truncated read cannot be silently resolved. Unknown capacity is different from available time.

### Resources and execution

Start with the exact canonical TaskNote path already identified by the approved reader. If that path is unavailable to the presentation layer, add only a bounded local reference behind the read boundary and keep it out of the model projection. When no task is scheduled, allow the known goals note and a user-selected Obsidian target. An explicit note picker can save that target as a single optional shortcut. Avoid an index of all vault content.

An approved descriptor can look like this. It is local input to the navigation handler, never a new planner schema.

~~~json
{
  "kind": "obsidian_open",
  "vault_alias": "personal",
  "relative_note": "French/Care conversations.md",
  "anchor_kind": "heading",
  "anchor": "Offering help"
}
~~~

Resolve the vault alias from configuration. Confirm the note exists under the allowed root after normalization, reject traversal, symlink escapes, unsupported schemes and control characters. Build only an Obsidian open URI from typed parts. Percent-encode the note component including its heading separator. Use the registered handler with an argument vector or GIO. Never interpolate shell text. Evaluate block, heading and note fallbacks on fixtures, including accents and punctuation. A URI dispatch is evidence of a launch request. When an exact anchor cannot be confirmed, label the fallback “Open note” and retain a way to repair the link.

For two documents, require two saved references and display both names before a single “Open both” gesture. Reuse matching windows only where reliable. If one fails, expose “Retry draft” for that target alone. No automatic focus stealing, tab closing, workspace reset, clipboard reading or sending email. Start with one Obsidian link. Add external file or HTTPS handlers as separately proven cases, with visible origin and explicit activation. A browser URL can contain private material.

### Proposal and write contract

1. Reuse `python/ai_system/planning.py` and the existing caller boundaries after inspecting the actual checkout. Preserve the CLI and smoke tests. Make presentation consume the same validated representation as the CLI.
2. Keep the existing required keys `reply`, `goals_note`, `tasks`. Each task keeps `title`, `scheduled`, `time_estimate_minutes`, `priority`, `project`, `why`. No paths, model-generated resource commands, unsupported updates or hidden properties.
3. Validate after editing and again at acceptance. Retain the 12-task maximum, 120-character safe titles, duplicate protection, no # or path separators, 5–480 minute estimates, existing 14-day scheduling bounds, priority enum, goals note at most 32 KiB and no #task. Respect local civil dates, null scheduling and explicit timezones. Recheck the selected set against the current snapshot.
4. Calculate proposed time only from known estimates. Ask whether a stated budget is total or additional when that affects the result. For 40 additional minutes and two 15-minute items, display 10 free. If an estimate is missing, label the total incomplete. Offer to remove or shorten something. No packing or rollover.
5. Freeze a review revision for the selected items. Accept is single-flight. Bind each attempt to its reviewed revision and item identity. An edit invalidates the old decision. Create each approved task with the existing exclusive new-file path. Compare the goals-note revision before replacement. Treat stale data as a conflict. No existing task is rewritten by the planner.
6. In a partially successful batch show created, skipped, failed and uncertain items separately. Reread before retry. Offer retry for the remaining items only. On uncertain writes reconcile by verified identity and content or require review. Do not equate equal titles with successful creation. A bounded local operation receipt may retain operation ID, keyed target fingerprint, expected version, result and expiry. It carries no task list.
7. For future status changes, verify that the pinned TaskNotes writer can target the correct occurrence and guard against concurrent edits. A preflight hash alone is insufficient against a concurrent sync. If atomic guarded mutation cannot be demonstrated, continue opening TaskNotes for the change. Undo must check the post-write version, restore only the intended change, and preserve intervening edits. No broad delete on a failed batch.
8. The simulation demonstrates single-step Undo entirely in memory. In production, a created item may offer a reviewed reversible archive only when the writer supports it safely. Otherwise offer Open created note. Never advertise an inverse that cannot be executed.

### Privacy and error paths

- All local screens remain usable independently of subscription state. The Plan composer labels the chosen provider and shows a context summary before Send. Reuse the remembered choice as the visible default. Choosing another provider never transfers a draft until the user explicitly sends it.
- Reuse the existing model sandbox, no tools, no vault/home access beyond required provider credentials and bounded working files. The allowlist is the existing goals note, bounded task metadata, coarse activity where authorized and the conversation. Exclude raw events, titles of windows, browsing URLs, note bodies, saved return links, reply drafts and clipboard contents. No automatic fallback across providers.
- Existing planning logs are private local files in the planning state directory. Keep simulation values and new quick navigation out of transcript logs. Propose a separate retention decision before changing existing log policy.
- Change 0006 uses loopback-only bounded reads with freshness windows of 120 seconds for app and web, 300 for AFK. Missing evidence is unknown. A website domain, app foreground or a delayed heartbeat cannot prove task alignment, fatigue or distraction. Reuse those guards. Never treat silence during a speaking exercise as a failed exercise.
- During model waits, show progress text and Cancel. On invalid output or limit, keep the draft, suppress writes, and allow explicit retry or model selection. Distinguish invalid source, offline provider, destination failure and writer conflict in both copy and tests.

### Coding-agent instructions

Work only in the standalone checkout. Check HEAD, local changes and the applicable repository instructions. Reconcile this design with the current code. Record any meaningful mismatch. For each unit below, produce its bounded spec, fixture tests, acceptance evidence and rollback. Run the existing isolated gate, currently `nix develop -c bash dev/check.sh`, plus applicable focused tests. Use synthetic fixtures. A live demonstration needs an authorized, visible target. Keep private labels, paths and activity out of evidence. Stop after the chosen unit. The next unit requires explicit approval. Deployment is separate.

### 9.1 · A useful first opening

**Dependencies** — Accepted planning v0, existing reader and goals note path. Start here.

**Scope** — Provide a small local, read-only Today entry under a separate development command. Reuse the current resolver. For one timed task show its title and Open TaskNote. For an empty day show Open goals and Choose practice note. A user can select one approved Obsidian link, choose Remember explicitly, and open it directly next time as a labelled option. Keep Plan accessible through the existing CLI. Keep this unit to one destination type.

**Observable acceptance** — With providers unavailable, open a fixture containing a goals note and no tasks. Choose a linked French note once. Reopen, see the saved option and press Enter to reach its heading. With a timed fixture, reach its TaskNote. With two simultaneous tasks the panel asks which. A date-only fixture says Today. A broken pointer offers repair. Closing, opening or forgetting a pointer leaves the vault byte-identical. Report setup cost and warm and cold timings. Show that a provider never started.

**Non-goals** — No new planning schema, telemetry, app classification, notifications, task edits, automatic file launches, workspace control, new permanent service or production hotkey change.

**Rollback** — Remove the development entry or disable its flag. Forget the one local pointer. Existing CLI and vault continue independently.

### 9.2 · Put the tested window on the shortcut

**Depends on** — 9.1 and separate deployment approval.

**Scope** — Package the GTK entry, single-instance activation and preserved CLI fallback. Review generated NixOS launch command, app identity and matching floating rule against the installed Hyprland version. Keep the current shortcut.

**Acceptance** — Super+I twice raises one window, preserves text and never doubles an open. Esc returns focus. CLI fallback works on startup failure. Rollback restores the previous binding.

**Non-goals** — No new timers, model calls, daemon, or phone work.

### 9.3 · First accepted action without a conversation

**Depends on** — 9.1. Use 9.2 for live shortcut evaluation.

**Scope** — Add one editable local proposal using existing task validation and writer. Explicit choices are Capture without date, Add to today and optional protected time. Expose one button to open the confirmed note.

**Acceptance** — A fresh fixture gains one valid date-only task after acceptance. An unscheduled capture stays undated. A timed task with a positive estimate resolves only inside its interval. Declining, invalid input, a duplicate or a double activation produces no extra task. The next read finds the created note. Undo is shown only when supported.

**Non-goals** — No update to an existing task, auto-priority, mandatory project, AI or rescheduling.

### 9.4 · Planning in place

**Depends on** — 9.3.

**Scope** — Add multiline composer, model selection beside Send, progress, cancel and provider-limit recovery using the existing planner. Apply the prompt changes in the experience guide. Show the goals-note diff separately.

**Acceptance** — Navigation works without login. Explicit Send to the displayed provider is the first cloud action. Cancellation ignores late replies. Rate-limit recovery preserves the text and requires explicit resend. A changed goals note blocks replacement. Declining produces no planning writes.

**Non-goals** — No AI Stuck response, automatic provider switch, generic agent tools or new payload fields.

### 9.5 · Edit and accept a small plan

**Depends on** — 9.4.

**Scope** — Present selected items with editable title, schedule, estimate and optional details. Separate existing commitments and reconcile receipts item by item.

**Acceptance** — In the 40-minute fixture, deselect one task and shorten the other. The total updates and only that item is written. Inject failure after the first create, restart, reconcile and retry. Each intended item exists once. Test missing estimates, an invalid title, DST fold, source change and allocation beyond capacity.

**Non-goals** — No optimizer, automatic calendar filling, task mutation or atomic batch claims.

### 9.6 · Outcome evidence before intervention

**Depends on** — 9.3 and the existing observation adapter. Recheck the roadmap's outstanding relation and source-coverage gates.

**Scope** — Define a pure local Outcome projection with as-of, policy version, provenance, explicit report and observable evidence kept separate. Start with replay of synthetic sessions. Test later windows of 0–5, 5–15 and 15–30 minutes as hypotheses. Record uncovered device and offline work as unknown.

**Acceptance** — Same evidence produces the same result. Open alone is acknowledged at most. A silent spoken exercise stays unknown. A user-confirmed completion can coexist with unavailable observation. Ambiguous app evidence cannot produce a sustained start. Disagreement remains visible. Do not promote the gate if required evidence is absent.

**Non-goals** — No user-visible score, AI prompt, new raw activity store or unsupported productivity labels.

### 9.7 · Deterministic repair and return

**Depends on** — 9.6 and the appropriate Phase 4 gate.

**Scope** — Add explicit Stuck, user-authored next move, Smaller when a meaningful alternative exists, and a labelled prior return point. Add episode-specific waiting and local dismissal. Open the canonical note for changes until 9.8.

**Acceptance** — Stuck on a known task takes no retyping. An ambiguous request presents a choice. Returning after a week preserves the old date. Waiting never becomes a motivation prompt. Delete a saved pointer and prove the underlying task survives. If a link is wrong, correct it in one lookup.

**Non-goals** — No model-generated initiation, unrequested interruptions, inferred blockers or silent rollover.

### 9.8 · Prove one reversible status action

**Depends on** — 9.7 and pinned writer capability evidence.

**Scope** — First prove Done for a single nonrecurring fixture with revision checks and guarded Undo. Keep Skip, Defer and recurring instances in TaskNotes pending their own separate acceptance units.

**Acceptance** — Mark done, refresh through the reader and undo on an unchanged fixture. A concurrent edit survives. An unsupported recurring task opens in TaskNotes. Failed or uncertain commits show no false success. If the backend lacks safe mutation, ship the direct-note fallback only.

**Non-goals** — No generic Markdown rewriting, bulk status updates, recurring-series changes or silent deletes.

### 9.9 · Review one goal

**Depends on** — 9.5 and 9.6.

**Scope** — Produce a local summary for one selected goal from user-confirmed links and evidence. Offer an optional inquiry about a change of approach. Use the guarded goals-note flow for an explicitly requested proposal.

**Acceptance** — Two written attempts do not certify speaking progress. A missing week produces no negative judgment. A user can preserve the goal, change only its method, compare the diff and decline it without a write.

**Non-goals** — No automatic retirement, hierarchy dashboard, automatic learning or cross-provider memory.

### 9.10 · Control existing invitations

**Depends on** — Existing change 0008 and 9.2.

**Scope** — Add manual-only, one chosen slot, quiet today and a bounded wake rule. Reuse fixed deterministic timers. Preserve existing settings until explicitly changed. Review deployment separately.

**Acceptance** — Dry-run a late wake, DST repeat, already handled slot, failed planner request, sleep, explicit quiet and manual reopening. At most one eligible invitation per enabled slot. A dismissal cannot escalate. A manual opening does not reset quiet.

**Non-goals** — No AI notification, attention inference, extra channels or implicit opt-in.

### 9.11 · Feature-frozen trial

**Depends on** — 9.6 and 9.7, with included optional units already accepted. Resolve or document required coverage limitations before asserting Phase 5 completion.

**Scope** — Freeze the chosen desktop configuration for approximately two weeks. Park enhancements. Compare ordinary and assisted openings where practical. Include setup and repair time. Ask at most one optional sampled question on a trial day.

**Acceptance** — Produce a private table of opportunities, known and unknown outcomes, wrong targets, useful starts, repair cost, interruptions and at least one concrete goal-level observation when available. Limited data yields an inconclusive finding. Decide whether to retain, simplify or drop the window.

**Non-goals** — No automatic training, new features during the trial, causal claims from correlations or implicit permission for Phase 6.

### Conditional backlog

Each row requires a separate proposal. Run only the branch supported by actual use.

| Unit | Dependency and scope | Observable acceptance | Non-goals |
|---|---|---|---|
| Exact pair | 9.1 and repeated evidence of reopening two resources. Open two reviewed targets. | Partial failure permits retry of just one. Existing windows survive. | No workspace takeover or send. |
| Skip occurrence | 9.8 plus verified recurrence writer. Target one occurrence. | The neighboring occurrences and series are byte- or semantically unchanged as appropriate. Undo respects conflicts. | No whole-series skip. |
| Defer | 9.8 plus verified history preservation. Show from/to before applying. | Original intent remains recoverable, decline is inert, DST conflicts block. | No background rollover. |
| Tasker | Revalidate August transport on the current GrapheneOS profile. Start with explicit Stuck using existing request identities. | Duplicate sync gives one answer, stale responses stay hidden, offline says pending. | No phone telemetry or task authority. |
| Model shadow | Only after Outcome and the deterministic trial meet their gates. Compare one provider with explicit context consent. | Hidden suggestions evaluated on agreed cases against the baseline. | No visible AI interventions or implicit promotion. |

## 10. Decisions reserved for the owner

These defaults permit design and simulation. Actual consent belongs to the user at the point of use.

| Decision | Recommended default | When to ask |
|---|---|---|
| What counts as meaningful progress? | One observable change for a chosen goal. | When a review would otherwise confuse activity with attainment. |
| Which private resource may reopen? | The canonical task note, plus a user-picked pointer. | First time a new link is remembered or an external pair is proposed. |
| What may leave the device? | Keep navigation local. Show the remembered provider and context before Send. | Before the first send or any expanded context. |
| May planning interrupt? | Manual during the first trial, with one optional fixed cue. | When the user changes current reminder settings. |
| Should the native shortcut be switched? | Verify and retain the CLI rollback first. | After observing 9.1 on the target machine. |

## 11. Risks, cuts and evaluation

**Biggest risk** — the user spends more effort preparing links than reopening the work manually. Start with the TaskNote, remember a better destination only on request, and time the first setup plus later repairs. Drop custom links for one-off tasks.

**Second risk** — ease of launching the wrong work. If two priorities compete, show one reason anchored in a known constraint and one alternative, or ask which to protect. Never promote the easiest task purely because it has a link. A shortcut to practising writing can become an efficient way to avoid speaking.

**Third risk** — an elegant window becomes a new maintenance project. Keep the CLI fallback, separate deployment, one visible unit at a time and the freeze. Cut compulsory morning and evening conversation, full model lists on entry, universal timeboxing, streaks, permanent panels, application productivity labels, screenshot memory, personality scoring, autonomous scheduling, multi-agent routing and speculative knowledge graphs. Historical 40-series ideas are prompts for experiments only.

### Test what would disprove the recommendation

| Question | Count or inspect | Interpretation |
|---|---|---|
| Did setup pay for itself? | Record setup time once and repair time when needed. Compare ordinary retrieval time with assisted retrieval for comparable tasks. | If setup takes 45 seconds and each return saves 9, five returns break even before repair. This is illustrative arithmetic. A single-use task rarely warrants a custom setup. |
| Was it the right destination? | Count wrong openings and explicit corrections over attempted openings. Separate ambiguous choosers. | Repeated wrong opens justify narrower matching or a chooser. |
| Did work actually begin? | For eligible intended opportunities, report known starts within 5 and 10 minutes, sustained activity and unknowns separately. | Show raw counts and coverage. Report confirmed starts over all opportunities and over known outcomes separately. No inferred failure from missing evidence. |
| Did it help with energy? | Optional “Easier / Same / Harder” on a small sample. Include decision effort, interruptions and time spent maintaining the helper. | Faster launches paired with greater burden are grounds to simplify. |
| Did a goal move? | One example of changed capability, sent application or resolved dependency, confirmed by the user. | An increase in completed tasks alone cannot settle this. |

For a lightweight comparison, select two or three repeatable work types. Where acceptable alternate assisted and familiar routes within each type. Keep prompts and goals stable, record eligibility before outcomes, and include abandoned attempts. Compare medians with counts and missingness. Time, novelty, workload and order can confound results. Use the trial to decide what earns a place. A later randomized trial requires its own agreement and enough observations.
