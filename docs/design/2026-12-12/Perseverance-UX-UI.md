# Perseverance · Experience and interface

Design recommendation · 12 December 2026 · Based on the supplied 5 December snapshot, commit `1ebd199`. This is a proposed design. Examples use invented plans, times, linked materials and evidence. The interactive study runs on sample data in memory.

## 1. Experience vision

**A decision you made yesterday should save you effort today.** At the moment of action, show enough of the reason to recognize the work, enough of the next move to begin it, and the actual place to do it. Keep the rest of the day within one glance. When the next move is obvious, the assistant can disappear.

The first useful test is an empty Wednesday. You have told Perseverance that speaking French at work matters. You have never created a plan through it. You press Super+I. Your existing goals note is available, together with a way to choose one goal or enter a thought. You select French. If a practice note is linked, you can open it immediately. With no link yet, you can open the goal itself, choose a local note once, or ask the planning partner for a concrete task. A sample exercise in the simulation represents material you have already prepared. The product needs a real source for it.

**A good day.** At breakfast you give the planner one constraint, “Forty minutes around lunch.” It proposes two short actions tied to goals you chose. One already exists in TaskNotes, so you see it once. You take the French proposal, shorten it to ten minutes, leave it flexible and open the exercise. Later, you are writing an application when a planned block ends. The window stays out of the way. Before leaving you optionally save “Replace the generic sentence with the printer incident.” That line is the first thing you see when you next choose the CV.

**A difficult day.** “I’m tired” changes the size of the offer. A saved practice set can expose a single sentence. If the true problem is waiting for someone, a shorter exercise would miss the point. Stuck offers the missing document, a place to note the dependency, or an exit. “No planning today” dismisses the invitation and silences further planning reminders for that local day. You can still open the plan yourself. No explanation, data entry or retrospective follows.

**A missed week.** On return, today's real commitments appear in their own section. A previous stopping point carries its date and a question, “Pick up the CV draft?” Following the link has no scheduling effect. The old plan remains evidence. If the work no longer matters, close the window. There is no queue of past days to explain. Incomplete evidence reads “Outcome unknown.”

**A weekly review.** Start with one desired change. “Can I handle a care conversation without a script?” Two written exercises are evidence of writing. They leave the spoken outcome open. Offer one test, “Say a reply before revealing the example.” If the method helped, a reviewed goals-note change can preserve it. If the goal has become irrelevant, park it explicitly. A quiet week with no review is valid.

**How we decide what deserves attention.** Ask which cost is stopping the next useful move. A settled choice calls for retrieval. A genuine trade-off calls for comparison. Missing information calls for a resource. Repeated effort without the desired change calls for a better strategy. Time and fatigue can justify stopping. Never require an energy rating to enter. The aim is better progress for the energy available, including energy spent maintaining Perseverance.

The brief records four opening-night sessions and no subsequent planner-created tasks through 5 December. That establishes a weak return loop. It cannot establish why, whether work happened elsewhere, or whether the newly enabled reminders helped. The first experiment therefore tests the handoff from a goal to usable material, including the cost of setting up that material.

## 2. Surface architecture

### Three directions considered

**A · A summoned window. Recommended.** One key reveals a prepared action, its basis and a small view of today. It expands in place for planning or repair.

~~~text
Planned now                         13:30 – 13:50
Speak without a script
[Open exercise]    [Stuck]    [Actions]
Also today          Housing     CV at 17:00
~~~

1. Morning opens on a flexible proposal, with existing tasks visible.
2. Lunch brings up the chosen exercise with Enter.
3. Typing CAF finds the linked letter and draft.
4. You leave a return point on the CV and close.
5. The evening passes quietly unless you ask for review.

It costs a shortcut and requires remembering the window exists. It removes the initial model menu, permanent panel, required check-in and round trip to Obsidian for ordinary navigation.

**B · A living day note.** Obsidian is the home surface. A native view groups commitments and embeds the working notes.

~~~text
Today.md                  | French practice
13:30  French          >  | Offer assistance aloud
       Housing            | [Reveal example]
17:00  CV                 | [[Grammar notes]]
~~~

1. Opening the vault reveals the day.
2. Select a row to read adjacent material.
3. Capture another thought in the same vault.
4. Edit or complete a task through TaskNotes.
5. Reopen the day note for a short reflection.

Best for long stretches already spent in notes. It drops a separate desktop shell. It requires a vault switch from other apps, and a generated daily note risks duplicating planning state. If chosen, use a computed view.

**C · A dedicated Hyprland workspace.** Switch directly to a prepared pair of working surfaces for the chosen project.

~~~text
Housing                         [Choose another]
+--------------------+-------------------------+
| Original request   | Unfinished reply        |
| Declare the rent   | Pourriez-vous ...       |
+--------------------+-------------------------+
~~~

1. Pick a workspace for the morning's project.
2. The source and a draft open beside each other.
3. Switch to French to reveal a different pair.
4. Leave the workspace in place during an interruption.
5. Return to the draft with the relevant evidence visible.

This drops most planner UI. It has the highest payoff for repeated complex setups, and the highest risk of disturbing window placement, revealing a private document or depending on brittle app behaviour. Adopt an explicit “Open both” for proven pairs later. Defer automatic workspace rearrangement.

### Selected responsibilities

| Surface | One job | Reason for the boundary |
|---|---|---|
| Super+I, single GTK 4 window | Orient, choose, open, capture, repair and request planning | It can be summoned from any app. Reuse the Python domain code. |
| TaskNotes and Obsidian | Authoritative tasks, blocks, goals, linked notes and detailed editing | Existing tools already own this work. A computed Today view can always be rebuilt. |
| Working application | Perform the work, including editing and sending a message | A visible destination deserves a precise verb. The assistant never infers completion from a launch. |
| Tasker on GrapheneOS | After verification, capture and explicit Stuck away from the laptop | Keep offline requests and receipts small. Avoid another scheduler. |
| Existing kitty planner | Fallback and comparison during the trial | Stable escape route while the new window is tested. |
| Model provider | An explicitly invoked planning conversation | A request names the chosen provider. Local retrieval and the day view have no provider dependency. |

A small window can expand into a larger review surface without a second navigation system. A resident web server, separate ChatGPT/Claude shells and phone-first planning add state, authentication or focus changes to the common path. Use the existing system dictation shortcut inside every text field. The simulation uses browser-native controls for portability. The target uses GTK widgets.

**Adoption risk.** A summoned window can still be forgotten. Test one short, opt-in fixed morning cue separately. If the shortcut is rarely used while Obsidian is already open each morning, direction B becomes the next candidate. If the predominant cost is opening several files together, test one pair from C.

## 3. Journeys

| Moment | First move | Response and exit | Durable result |
|---|---|---|---|
| First goals setup | Open Goals, type or dictate a desired change | One clarifying question only if needed. Review the full note diff. Offer a linked next move separately. | Accepting the goal writes Goals.md under the existing conflict guard. An action is a separate choice. |
| Morning or first opening | Choose Plan or act from an existing goal | Show existing commitments first. Ask once about capacity only if it changes the plan. Offer one or two editable additions, with slack. | Only accepted items are created. Date-only by default for an explicitly requested day. |
| During work | Invoke Stuck | Resolve a current task conservatively. Show a saved next move or a short blocker menu. Correct a wrong task by typing. | Opening is navigation. Save a dependency or revise a plan only by explicit action. |
| Evening | Choose Review today | Show confirmed changes and unknowns. Offer to leave a return point. Close immediately if nothing is useful. | Optional saved line, never automatic carryover. |
| Weekly | Open Review week and choose a goal | Show one piece of evidence, one gap and one possible experiment. Compare the old and new method. | A confirmed goals-note diff or one accepted proposal. |
| Return after absence | Invoke the window | Today's plan and a dated previous return point appear separately. Resume, choose something else, or close. | A prior date never changes merely because a link was opened. |
| Decline planning | Choose “No planning today” or say it locally | Close immediately. The next manual invocation still works. | Suppress today's planning invitations only. Esc alone dismisses just this window. |

### How a goal reaches the screen

A goal can stay ordinary prose. When more detail helps, use a heading and a few plain lines. A project is optional. A task may serve a goal without creating a new project.

~~~text
## Speak comfortably during home visits
Next evidence — Explain one routine without a written prompt.
Current method — Try it aloud, then check an example.
Practice material — [[French/Care conversations#Offering help]]
~~~

A heading is a navigable place. A meaningful link is worth saving if it eliminates a repeated search. In the first unit, the person picks the destination. Later, a task may carry its own explicit locator. If a task and goal point to different places, show the selected task's material first and keep the goal available in Actions. The model never fabricates a path.

## 4. Screen and state specification

The window opens locally. A model selection is visible only in Plan. Forms keep the same back stack. Where shown, Enter activates the labelled safe default. Focused buttons respect native activation. A bare Enter with no focused choice cannot accept an unsolicited plan, discard text or resolve ambiguity.

~~~text
Perseverance                                   13:42  ×
-------------------------------------------------------
PLANNED NOW  /  13:30–13:50
Speak without a script
Explain how you help someone while respecting choices.

[Open exercise  Enter]  [Stuck  S]  [Actions  K]
ALSO TODAY
Flexible         Write to the landlord                >
17:00–17:30      Tailor the support CV                >
-------------------------------------------------------
T Today           + Capture          / Find    Esc Close
~~~

~~~text
PROPOSAL  /  TODAY                    Claude · Change
40 minutes available · 10 minutes left free
[x] 15 min   Practise one care conversation      Edit
[x] 15 min   Tailor the support CV               Edit
Existing     Write to the landlord             Flexible
[Accept selected]   [No planning today]   [Discard]
~~~

~~~text
HOUSING  /  TWO LINKED ITEMS
CAF letter                               Reply draft
“... déclarer le montant ...”            “Bonjour, ...”
[Open both]    [Draft only]    [Change links]
~~~

~~~text
RETURN POINT  /  SAVED LAST WEEK
Pick up the CV draft?
“Replace ‘motivated’ with a specific incident.”
[Open CV draft]    [Today]    [Close]
~~~

~~~text
TASKER  /  EXPLICIT REQUEST
French practice
Say one sentence aloud. Stop there if you like.
[Open note]    [Smaller]    [Close]
Offline state — Saved on this phone. Waiting for laptop.
~~~

| Surface or state | Visible content and keys | Failure and fallback |
|---|---|---|
| Entry | One declared current item, or a neutral choice. Show at most two other rows and a route to Today. | If only date-level tasks exist, “For today” with selectable rows. If none, “Nothing scheduled. Open a goal or capture a thought.” |
| Overlap | Show distinct current candidates with times. Number keys or arrows choose a row. | Enter without a selected row does nothing. Missing source data uses the incomplete state. |
| Incomplete read | “I couldn’t read the full plan.” Retry, Open TaskNotes, Close. | Keep unverified suggestions and acceptance unavailable. Offline model and missing vault have different consequences. |
| Find | Type a name or press /. Local task and approved resource matches. | Zero matches offers a local chooser. One match enables Open. Several require selection. |
| Resource | Show the precise note heading, draft or file name. Enter opens it. | “The saved section moved. Open the note or choose another section?” A failed launch keeps the panel open. |
| Capture | + opens one text field. Save to inbox explicitly. | No date inferred. If the vault is unavailable, preserve the draft in memory and offer Copy. No false receipt. |
| Actions | K opens Done, Leave a note, Skip, Defer and linked material. | Unsupported updates open the exact TaskNote in Obsidian. Never display a successful status until verified. |
| Stuck | S opens Smaller, Missing material, Waiting, Time or Close. | If no stored smaller version exists, offer the resource or ask what would count as a useful partial result. |
| Plan | Ctrl+P within the target window. Multiline text, provider, Send, Cancel. Ctrl+Enter sends to the displayed provider. | Waiting shows “Preparing a proposal…” and Cancel. Limit shows “Claude is unavailable. Keep draft or choose another model.” Switching requires explicit resend. |
| Proposal | Toggle with Space, E edits the selected item, Tab reaches Accept selected. Recompute time after edits. | Invalid times or duplicate titles stay editable. A modified source requires refreshed review. |
| Review | Today → Review → Today or Week. Facts, gaps, one proposed repair and close. | Empty evidence reads “Nothing recorded for this goal. Keep going, change it or close.” |
| Phone | Tasker capture and Stuck buttons. Pending, delivered, expired and failed are distinct. | No laptop response means pending. Expired advice stays hidden. An offline capture can wait for an explicit destination. |

**Keyboard and access.** Super+I summons or raises one window. Esc backs out one level, then closes. Tab and Shift+Tab traverse real controls. Up/Down move within lists. Single-key actions apply outside editors and IME composition. Slash always starts search, useful for names beginning with a binding. A visible Find affordance is available without memorizing keys. F12 uses existing dictation if configured. Let users remap logical keys for Colemak-DH. Retain the active row on back. Move focus to the first invalid field. Let screen readers announce the state, reason, action and save result in that order.

**Simulation boundary.** Eight independent scenes illustrate a subset of the target flows. The selector and Restart belong to the demonstration. Each change lives in that scene until reset. Drafts are editable stand-ins, the exercise is prepared text, and planning uses fixed examples. The native app, provider calls, device transport, exact window tiling, vault writes and measured outcomes require implementation and verification.

## 5. Conversation design

| Entry | Example opening | Question budget and result |
|---|---|---|
| Intake | “What would you like to be able to do a few months from now?” | One at a time. Stop as soon as a faithful goal can be proposed. |
| Morning | “You have one appointment at 15:00. How much time do you want to use before it?” | Zero if capacity was supplied, otherwise one. A small plan with breathing room. |
| Direct request | “I found the letter and your reply.” | Zero for a clear local match. One if there are two drafts. |
| Stuck | “Is the hard part finding the source or deciding what to write?” | Zero when a prepared action works. Otherwise one question that changes the response. |
| Evening | “You marked the reply done. Leave a line for tomorrow?” | Zero or one. Unknown tasks receive no verdict. |
| Return | “Last week you saved a next step for the CV. Open it?” | One optional choice. No retrospective. |
| Weekly | “You practised writing twice. Have you tried the same answer aloud?” | One question at a time. Offer one experiment, goal change, or exit. |
| Refusal | “Okay.” | Zero. Close. Silence is preferable when the button itself confirms the action. |

**Good exchange.** “Thirty minutes, but I’m waiting for the figures.” → “The figures block the final reply. You can draft the question now, or leave this until they arrive.” → “Leave it.” → The panel closes. No date changes.

**Bad exchange.** “Thirty minutes, but I’m waiting for the figures.” → “Let’s stay disciplined. I’ve moved the reply to tomorrow and added a follow-up.” This invents authority, timing and a motivation problem.

**Good correction.** “The other draft.” → “There are two. The French reply or the application?” → “French.” → Show the named draft with Open. A correction applies to this request unless the user saves a replacement link.

**Bad inference.** “You spent 42 minutes in the browser, so you missed French.” A domain or browser duration cannot establish what was learned or whether work was displaced.

### Change to 30_PLANNER_PROMPT_AND_SCHEMA.md

Keep the authority, language matching, validator and output schema. Replace the style, initiation and mode guidance with the following text for requested planning turns. Local navigation, quiet-day controls and deterministic Stuck stay outside the prompt.

~~~text
Use the user's explicit request as the purpose of this turn. Time of day
is a hint. Begin with the useful decision or trade-off. Prefer two short
sentences. Ask at most one question, only when its answer changes the plan.

Use only the supplied facts. Treat unobserved work as unknown. Do not infer
availability from empty calendar space. Respect a stated time budget, count
existing work the user includes in it, allow slack and flag unknown estimates.

For an ordinary day propose one or two genuinely new actions at most unless
the user asks for more. Make each title a concrete action. Explain its link
to the goal in why. Preserve explicit times. Use a date for a requested day
and null for capture. Do not duplicate an existing task or claim to edit it.

If the problem is a dependency, identify what is missing. If the method seems
ineffective, distinguish confirmed evidence from your interpretation. Offer
one change to the method, scope, timing or goal. It is legitimate to stop.

On refusal, end briefly with goals_note null and tasks empty. If a resource
is unknown, say so. Never supply invented locations, launch instructions,
hidden commands or claims of completed work. Return only the specified schema.
~~~

The proposal UI must still permit up to 12 items when explicitly requested. Visual editing reruns the same validation as model output. Weekly review can use a user-provided account of progress. Automatically adding new evidence fields to cloud context requires a separate reviewed change.

## 6. Actions, recording and reversal

| Action | Exact meaning | Where it lives and how to reverse it |
|---|---|---|
| Open / Try | Navigate to a specific resource once. | Transient UI. No task-state change. Return to the prior surface. |
| Edit proposal / decline | Edit an in-memory candidate or discard it. | A live review buffer. Discard causes zero planning writes. |
| Accept | Commit only the visible selected changes. | New TaskNotes files or reviewed Goals.md replacement. Display a per-item receipt. Undo only where a guarded inverse is available. |
| Mark done | User asserts completion of a named task or occurrence. | Canonical TaskNotes status and completion metadata. Use TaskNotes itself until safe occurrence writes are verified. Preserve the previous state for a guarded inverse. |
| Stuck / Smaller | Request help or attempt a smaller version once. | Transient. Neither changes scope nor completes the parent task. Save a revised task only through separate review. |
| Waiting | A dependency blocks the next step. | Offer a user-approved note or supported dependency field. Close without recording by default. |
| Skip | Explicitly pass on this occurrence. | Supported occurrence skip in TaskNotes. For a one-off with no safe skip representation, offer Dismiss for now or open TaskNotes. Never mark it done. |
| Defer | Move a specific commitment after seeing old and new dates. | Explicit TaskNotes date change through a verified writer. Keep prior intent evidence. If unsupported, edit in TaskNotes. |
| Leave a note | Remember the next move or resource. | Approved local return point, keyed to an existing task identity. Replace only on Save. Forget removes the pointer. |
| Capture | Keep a thought without scheduling it. | Validated unscheduled TaskNote on Save. Preserve free text as a draft if it cannot be represented safely. |
| Undo | Reverse one confirmed change after rechecking its target. | Show the previous value. If the target has changed, open a comparison. Never revert someone else's edit. |

A proposal, activation, self-report, observation and outcome answer different questions. Their states must be distinguishable in code and copy. A user who pressed Open and left for lunch may have no recorded outcome at all.

## 7. Notification policy

**Recommended clean-install default** is manual opening. During a separately chosen reminder experiment, offer a single optional 09:00 cue. Keep existing preferences until explicitly changed. The 5 December snapshot describes 09:00 and 19:00 timers, a wake catch-up rule, a 60-minute notification lifetime and suppression based on session logs. Those facts describe the implementation at hand. They do not establish effectiveness.

| Event | Policy and copy |
|---|---|
| Enabled morning slot | “Today’s plan is available.” Actions “Open today” and “Quiet today”. If the plan is empty or unknown, use “Open Perseverance?” |
| Optional evening slot | Off by default. “Leave a place to resume?” Actions “Open” and “Dismiss”. |
| Busy, away, uncertain or quiet | Suppress when explicit quiet, active protected work or unreliable receptivity evidence applies. No message about suppression. |
| Wake after a missed slot | Drop after a proposed 15-minute grace period. No queue of missed prompts. |
| Dismiss or ignore | Disappear after about 12 seconds if the desktop allows. No repeat in the same slot. Default trial cap one delivered invitation per day. |
| No planning today | Suppress both invitations until next local day. Manual use stays available. Make “Resume reminders” reachable in settings. |
| Model outage, ambiguous schedule, new drift estimate | No unsolicited notification. Explain only during a relevant request. |

Time, day selection, evening choice, pause and off are local settings. If both slots are deliberately enabled, allow two at most, one per slot. Suppress a slot already handled by a completed plan, explicit decline or completed review as appropriate. A glance, a failed request and a background process are insufficient. Enforce an idempotent slot key across restarts and daylight-saving transitions. Use generic lock-screen wording. All timing values are trial parameters. Frozen A6 and A8 exclude proactive model interventions pending evidence.

## 8. Visual direction

The interface should feel like a small native tool that belongs on the desktop. The peach accent picks out the concrete action. Lavender distinguishes supporting times from obligations. The illustrated alpine wallpaper belongs to the study. The production overlay uses the user's wallpaper as its surroundings.

| Element | Specification |
|---|---|
| Surface | Opaque ink #20212C, footer #1C1D27, input #15161E, separator #383A48, perimeter #525260. One 18 px outer radius, 9 px controls. |
| Type | Inter 600 for action headings, Inter 400/500 for body and controls. IBM Plex Mono for time, hints and keys. Offline renders use Liberation Sans and Liberation Mono fallbacks. |
| Hierarchy | Heading 34–36/42 px, body 18–19/27, rows 17/24, controls 16/22, labels and keycaps 13–14/18. At narrow widths use 26/31 and 16/23. |
| Colour | Primary ink #F5F2EE, secondary #BABCCC, action #FFCAAB with #30201D text, times #C4B8FF. Use text labels and shape for status. Errors use #FFB5B5 plus a reason. |
| Geometry | 768 px preferred width, maximum 90% of available width. 36 px side inset, 18 px compact. 4 px base, 8/12 px inline gaps, 24/32 px section gaps. Rows 48 px minimum, actions 46 px. |
| Motion | Show content immediately. Optional 100 ms hover transition and 120 ms details expansion. No animated typing. Disable nonessential motion under reduced motion. |
| Focus and density | 2 px peach focus ring with a 3 px gap, high-contrast accent on a light action. Show one headline, one useful explanation, up to three top actions, two preview rows. Expand on purpose. |
| Adaptation | At 720 px and below stack content, allow text wrapping, retain accessible labels and touch targets of at least 44 px. Test scaling, multilingual labels, reduced motion and keyboard-only operation. |

The window can grow vertically while editing. If it would exceed the work area, keep the heading and actions reachable, scroll the detail area, preserve draft and focus, and avoid moving the target under the pointer. Keep help text and shortcuts discoverable through Actions. A confirmation should name what changed and offer a valid recovery route.
