# The phone

Two Tasker projects, built by `build.py`:

|Project|What|
|---|---|
|`PerseveranceCatch.prj.xml`|Saves a thought to `Perseverance/Catch/` in the synced vault, also offline, and lists thoughts with their answers: [catch](../docs/features/catch.md)|
|`PerseverancePause.prj.xml`|The sunset before the YouTube app while something is planned: [pause](../docs/features/pause.md)|

## Install

Needs Tasker 6.7.8 or later, with file access.

1. In Tasker, import `PerseveranceCatch.prj.xml` as a project. Run **PAI Catch Setup** once. It finds the vault by its `Perseverance/Goals.md`, or asks for the folder. The pause uses the same folder.
2. Add a home-screen shortcut to **PAI Catch**.
3. Import `PerseverancePause.prj.xml` as a project. Allow Tasker to display over other apps, to see which app is in front (usage access or its accessibility service), and to lock the screen (device administrator).
4. Run **PAI Pause Try**: the sunset with two samples, which counts nothing.

To update one, delete that project in Tasker and import the new file. Setup and counts are remembered.

## Change

Edit the scripts, the pages or `build.py`, then:

```sh
python3 phone-catch/build.py
nix develop -c python3 dev/run_tests.py tests/phone_catch_smoke.py
```

Tasker replaces `%name` inside a script before running it, so the scripts must not contain one. A page must not contain `://` either: Tasker would treat it as an address.
