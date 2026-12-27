# Catch

A thought saved on the phone or with `c`, and one short answer that waits until he looks. No notification.

- **Answered automatically** unless marked private: saving it is the request. A private thought is never sent. [ADR 0014](../adr/0014-requested-answers.md)
- **Sent to ChatGPT:** the thought's text and fixed instructions. No date, notes, goals or tasks. 40 a day, one at a time, one pinned model.
- **A plan becomes a card** with a day, a time and at most one question. ADD TO PLAN creates one TaskNotes task; it never changes an existing note. The model returns "tomorrow", and the laptop works out the date from when the thought was caught.
- **Every file in `Perseverance/Catch/` has one writing device,** so that Syncthing never makes a conflict: the catching device writes the thought, the laptop the answer, each its own marks. The phone asks for a task with a mark; the laptop creates it.
- Deleting leaves a marker without text, so a late sync cannot bring a thought back.

The service that answers and its timer are in `~/NixOS/modules/services/perseverance`. The preview pauses it, because both would answer the same thought.

## On trial until 2 January 2027

It has failed if he catches fewer than five thoughts, or leaves most answers unopened.
