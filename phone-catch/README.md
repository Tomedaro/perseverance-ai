# Catch on the phone

A Tasker project with two screens. One saves a thought to `Perseverance/Catch/` in the synced vault, also offline. The other lists thoughts with the answers the laptop wrote, and asks the laptop to turn a plan into a task. See changes [0018](../changes/0018-catch/SPEC.md) and [0019](../changes/0019-catch-plans/SPEC.md).

## Install

Needs Tasker 6.7.8 or later, with file access.

1. In Tasker, import `PerseveranceCatch.prj.xml` as a project. It has four tasks, two scenes and no profiles.
2. Run **PAI Catch Setup** once. It finds the vault by its `Perseverance/Goals.md`, or asks for the folder.
3. Add a home-screen shortcut to **PAI Catch**.

To update, delete the project in Tasker and import the new file. Setup is remembered.

## Change

Edit the scripts, `thoughts.html` or `build.py`, then:

```sh
python3 phone-catch/build.py
nix develop -c env PYTHONPATH=python:tests python3 tests/phone_catch_smoke.py
```

Tasker replaces `%name` inside a script before running it, so the scripts must not contain one. The page must not contain `://` either: Tasker would treat it as an address.
