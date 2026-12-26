# Change 0018 — Catch a thought, find an answer

Status: approved by the user on 2026-12-26, with the screens. Step 1 accepted on the phone the same day; see [evidence](EVIDENCE.md).

## Why

The user described this need in his own words: "There is much friction in capturing my thoughts, potential plans and ideas and questions … It would be great to capture them easily with my phone and beforelong to see suggestions and information." It is the first working slice of the Council direction.

## Behavior

**Phone.** A home-screen shortcut opens one text field with the keyboard up. CATCH IT saves on the phone, with or without a connection, and says so only after the file is written. A second screen lists thoughts and their answers.

**Laptop.** Super+I gains a CAUGHT section: a field (`c`), thoughts with a new answer, and thoughts on their way. Selecting one opens its answer in place. Thoughts already read fold into "earlier".

**Answers.**
- Every thought gets one short answer automatically, unless it is marked private: one usable line first, then a brief reason or example.
- An idea gets a remark or one small suggestion. It never becomes a task.
- A failed answer keeps the thought and offers a retry. It never shows an invented answer.
- Answers arrive silently. There are no notifications.

**Read state and deletion** apply on both devices. Deleting removes the thought and its answer, and leaves a marker without text so a late sync cannot bring them back.

## Privacy

- The model receives the thought's text and fixed instructions. It gets no notes, goals, tasks, history, device or time. Codex adds a few helper tools of its own that cannot be switched off (a clock, helper agents); none can read files, run commands or use the web.
- A private thought syncs between the user's own devices and is never sent to a model. Privacy is set before saving and cannot be switched off by the program.
- Thought text never appears in logs.

## Implementation scope

- **Storage:** `Perseverance/Catch/` in the synced vault. Each file has exactly one writer: the capturing device writes the thought, the laptop writes the answer, and each device writes its own read and delete marks. That avoids sync conflicts.
- **Laptop:** a user service that answers new thoughts through the planner's sandboxed Codex call, on the user's ChatGPT subscription, with one pinned model and no fallback. At most one call at a time, and 40 a day.
- **Phone:** `phone-catch/`, a Tasker project. The catch screen is a native Scene V2, because a web page cannot open the keyboard by itself; the list of thoughts and answers may be a page.
- **Panel:** `quickshell/home/shell.qml`.
- **ADR 0014:** user-requested answers before outcome tracking (they are not task-initiation interventions, A8), and program-owned files in the vault.

## Build order

1. Phone capture alone, on the user's phone. Measure from tapping the shortcut to being able to type. If it takes more than about one second, stop and choose another phone approach before building the rest.
2. Storage, answers and tests.
3. Panel section, tried in the preview.
4. Answers on the phone.

## Acceptance

1. Offline tests: laptop off for days, duplicate and partial files, a crash during an answer, deletion while an answer is being prepared, edits arriving late, a model failure, and the daily limit.
2. A private thought never reaches the model command.
3. No existing note or task changes.
4. Panel check and offline gate pass.
5. Live: a thought caught in airplane mode is answered on both devices after reconnecting.

## Trial

One week from first live use. It has failed if the user catches fewer than five thoughts or leaves most answers unopened. The counts come from the files above; nothing else is recorded.

## Not included

Voice input, photos, follow-up questions, turning thoughts into tasks, notifications, and any other part of the Council.

## Rollback

Disable the service, revert the commit and remove the phone shortcut. The files in `Perseverance/Catch/` stay with the user.
