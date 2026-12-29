# The phone

Three Tasker projects, built by `build.py`:

|Project|What|
|---|---|
|`PerseveranceCatch.prj.xml`|Saves a thought to `Perseverance/Catch/` in the synced vault, also offline, and lists thoughts with their answers: [catch](../docs/features/catch.md)|
|`PerseverancePause.prj.xml`|The sunset before PipePipe and AsuraScans while something is planned: [pause](../docs/features/pause.md)|
|`PerseveranceToday.prj.xml`|One card with today's tasks, moved by hand: [today on the phone](../docs/features/phone.md)|

## Install

Needs Tasker 6.7.8 or later, with file access.

1. In Tasker, import `PerseveranceCatch.prj.xml` as a project. Run **PAI Catch Setup** once. It finds the vault by its `Perseverance/Goals.md`, or asks for the folder. The pause uses the same folder.
2. Add a home-screen shortcut to **PAI Catch**.
3. Import `PerseverancePause.prj.xml` as a project. Allow Tasker to display over other apps, to see which app is in front (usage access or its accessibility service), and to lock the screen (device administrator).
4. Run **PAI Pause Try**: the sunset with two samples, which counts nothing.
5. For AsuraScans, the add-on. On <https://addons.mozilla.org/developers/addon/api/key/> make a key (a free account is needed) and run `bash phone-catch/sign-addon.sh`. In Fennec open *Settings → About*, tap the logo five times, go back, and choose *Install extension from file*: `Workshop/Phone setup/PerseverancePause.xpi` in the vault.
6. Import `PerseveranceToday.prj.xml` as a project. Run **PAI Today Try**: the card with made-up tasks, which writes nothing. Add a home-screen shortcut to **PAI Today**.

To update one, delete that project in Tasker with its contents and import the new file. Setup and counts are remembered.

## Change

Edit the scripts, the pages or `build.py`, then:

```sh
python3 phone-catch/build.py
nix develop -c python3 dev/run_tests.py tests/phone_catch_smoke.py tests/phone_today_smoke.py
```

A changed add-on needs a higher `version` in `fennec/manifest.json` and a new signature. Check it with `nix run nixpkgs#web-ext -- lint -s phone-catch/fennec --self-hosted`.

A value for a script goes through a variable that its task sets, such as `%pause_place`. Not through `%par1`: Tasker does not hand a script the variables whose names end in a digit (seen on his phone, 2026-12-28).

The shell on the phone is `mksh`: its `echo` turns a `\n` inside a JSON file into a line break, so files go through `cat` alone. The tests run the scripts with it.

Tasker replaces `%name` inside a script before running it, so the scripts must not contain one. A page must not contain `://` either: Tasker would treat it as an address.
