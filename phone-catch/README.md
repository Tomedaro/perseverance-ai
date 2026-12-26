# Catch on the phone

A Tasker project with one screen: type a thought, save it to `Perseverance/Catch/thoughts/` in the synced vault. It works offline. See [change 0018](../changes/0018-catch/SPEC.md).

## Install

Needs Tasker 6.7.8 or later, with file access.

1. In Tasker, import `PerseveranceCatch.prj.xml` as a project. It has three tasks, one scene and no profiles.
2. Run **PAI Catch Setup** once. It finds the vault by its `Perseverance/Goals.md`, or asks for the folder.
3. Add a home-screen shortcut to **PAI Catch**.

To update, delete the project in Tasker and import the new file. Setup is remembered.

## Change

Edit `build.py`, `save.js` or `setup.js`, then:

```sh
python3 phone-catch/build.py
nix develop -c python3 tests/phone_catch_smoke.py
```

Tasker replaces `%name` inside a script before running it, so the scripts must not contain one.
