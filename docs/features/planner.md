# The goals conversation and the reminders

## Conversation (`perseverance-open`)

A terminal conversation from before the panel had [its own](talk.md). It goes once the user says that one replaces it.

- He picks the model: ChatGPT through the Codex login, or Claude through Claude Code (`nix run ~/perseverance-ai -- --login-claude`). When one is out of usage he is offered another; it never switches by itself. [ADR 0010](../adr/0010-planning-assistance-before-outcome.md)
- **Sent,** from his first message on: the goals note, task titles, status and dates, the conversation, the names of projects with something remembered, and whether the computer is in use (from ActivityWatch: no application, page or title).
- The model runs in a sandbox without the vault or his home folder. He accepts a goals note or a task before it is written.

## Reminders

09:00 opens the Plan view and is skipped when the morning is planned; 19:00 opens the evening close and is skipped when the day is closed or tomorrow is kept. No model. The timers are in `~/NixOS/modules/services/perseverance`. A click opening the view has not been confirmed yet.
