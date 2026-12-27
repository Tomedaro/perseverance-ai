# Change 0026 - evidence

2026-12-27, on the user's laptop.

- **Planted bugs:** 260 small faults, chosen at random in the Python of the installed app, one at a time. The engine tests noticed 186. For home, day, today, catch, resume and listen: 129 of 160. For the layers below them, mostly older: 57 of 100. Most of the missed ones are limits, file modes and log lines. The panel check was not part of this, and it covers a few of them.
- **Breaks that used to pass and are now caught:** Enter picking one of two overlapping tasks, `p` opening the old planner, window order reversed in `desktop.py`, a misspelt call in `retry`.
- **Board, driven in a browser:** try, freeze, draw, go back to the live page where it was, freeze again, reopen a drawing, paste a screenshot, reload without loss, send. Requests with another `Host` or `Origin` get 403.

## Not yet observed

- The user drawing on a board on his own desktop.
