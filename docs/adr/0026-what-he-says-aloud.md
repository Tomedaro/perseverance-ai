# ADR 0026 — This computer may hear what he says aloud

## Status

Accepted, 2026-12-29, by the user ("go"), to a plan that named it: speaking turned into text on his laptop, one correction, and one recording a month. Installed at his word the same day. Extends [ADR 0019](0019-preparing-something-to-say.md), where nothing listened.

## Context

French is his first goal, and what is missing is speaking. An exercise that nobody hears cannot tell him what to say better. The dictation he uses already runs without internet and understands French, so no new model and no service is needed.

## Decision

- **SPEAK is the permission to record,** each time. It ends with THAT'S IT. Leaving the card, NOT THIS ONE, a crash or the end of the panel throws it away: only what the panel expressly wants is used.
- **The sound stays here.** His dictation program (`ear` in `settings.py`) writes it down, then it is deleted.
- **One recording a month stays,** for each language: the first that is long enough, so that he can hear the change. He plays or deletes it under LOOK BACK. It is private state: not in the vault, not on the phone.
- **The text goes to ChatGPT only after a separate yes,** asked before the first recording and changed under the answer. With it go the language and the question of the exercise; no task, note, goal or sound. A recording that ended by itself after five minutes is not sent: others may have been speaking.
- **One correction at most,** and it has to quote his words. Code drops one that changes only spelling, or an ending that sounds the same: what the program wrote is not what he said wrong. Pronunciation is not judged.

## Consequences

- The dictation can mishear, or quietly repair a mistake. A missing correction is not a proof that it was right, and the card gives no score.
- Neither the text nor the correction is stored. What he wants back he saves as a missing word.
- It says nothing about a goal: no goal lights up because he spoke.
