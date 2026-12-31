# Catch

A thought saved on the phone, with `c`, or on any workspace with Super+D, and one short answer that waits until he looks. No notification.

- **Super+D is one line over what he is doing:** Enter catches, ⇧ Enter makes it a task without asking a model, Tab keeps it private. Then it is gone and the keyboard is where it was. With the panel open it is the line in CAUGHT.
- **Answered automatically** unless marked private or nothing but a link: saving it is the request. A private thought is never sent. [ADR 0014](../adr/0014-requested-answers.md)
- **Sent to ChatGPT:** the thought's text and fixed instructions. No date, notes, goals or tasks. 40 a day, one at a time, one pinned model.
- **A question of his asks back first:** before the answer is shown he can seal [what he thinks](letters.md#a-question-he-caught), or have it shown at once.
- **A plan becomes a card** with a day, a time and at most one question. ADD TO PLAN creates one TaskNotes task; it never changes an existing note. MAKE IT A TASK does it for any other thought that is not private, here and in the attic: the task is then called what he wrote. The model returns "tomorrow", and the laptop works out the date from when the thought was caught.
- **Every file in `Perseverance/Catch/` has one writing device,** so that Syncthing never makes a conflict: the catching device writes the thought, the laptop the answer, each its own marks. The phone asks for a task with a mark; the laptop creates it.
- **Nothing disappears by being read.** The panel lists the last 30 that were read, private or planned; `perseverance-catch find` reaches all of them, by any of the words, in the thought or its answer, without regard to accents. It reads the files each time (5,000 in under half a second), keeps no index, logs nothing and asks no model. Private ones are only counted until they are asked for. In the panel that is [the attic](attic.md).
- **A bare link is kept and not sent.** ASK sends the address, and the answer is marked as a guess from it: no model opens a page. The laptop visits it once for its [title](attic.md#titles). OPEN THE PAGE opens it in his browser.
- "Private" means that no model gets it. It still travels between the laptop and the phone.
- Deleting leaves a marker without text, so a late sync cannot bring a thought back.

The service that answers and its timer are in `~/NixOS/modules/services/perseverance`. The preview pauses it, because both would answer the same thought.

## On trial until 2 January 2027

It has failed if he catches fewer than five thoughts, or leaves most answers unopened.
