# The phone

One Tasker project, `Perseverance.prj.xml`, built by `build.py`:

|Part|What|
|---|---|
|**PAI Catch**|Saves a thought to `Perseverance/Catch/` in the synced vault, also offline, and lists thoughts with their answers: [catch](../docs/features/catch.md)|
|**PAI Pause**|The sunset before PipePipe and AsuraScans while something is planned: [pause](../docs/features/pause.md)|
|**PAI Today**|One card with today's tasks, moved by hand: [today on the phone](../docs/features/phone.md)|

## Install, once

Needs Tasker 6.7.8 or later, with file access.

1. Delete the older projects **Perseverance Catch**, **Perseverance Pause** and **Perseverance Today** in Tasker with their contents, if they are there. Setup and counts are remembered.
2. Import `Workshop/Phone setup/Perseverance.prj.xml` from the vault as a project. The first time, run **PAI Catch Setup**. It finds the vault by its `Perseverance/Goals.md`, or asks for the folder.
3. Add home-screen shortcuts to **PAI Catch** and **PAI Today**.
4. Allow Tasker to display over other apps, to see which app is in front (usage access or its accessibility service), and to lock the screen (device administrator).
5. **PAI Pause Try** and **PAI Today Try** show both with samples, and write nothing.
6. For AsuraScans, the add-on. On <https://addons.mozilla.org/developers/addon/api/key/> make a key (a free account is needed) and run `bash phone-catch/sign-addon.sh`. In Fennec open *Settings → About*, tap the logo five times, go back, and choose *Install extension from file*: `Workshop/Phone setup/PerseverancePause.xpi` in the vault.

## Updates

The phone takes them by itself ([ADR 0028](../docs/adr/0028-the-phone-updates-itself.md)). When a screen of ours is opened, or PipePipe is left, `update.js` looks for a newer release, and once a day `after.js` sees to Obsidian and writes `Perseverance/Phone/phone.json`: the version it has, and what went wrong.

```sh
nix develop -c phone-catch/publish.py
```

publishes the present state, and puts a changed project beside it. An import is needed only when the number `SHELL` in `build.py` rose; the phone says so.

## Change

Edit the scripts, the pages or `build.py`, then:

```sh
python3 phone-catch/build.py
nix develop -c python3 dev/run_tests.py tests/phone_catch_smoke.py tests/phone_today_smoke.py tests/phone_update_smoke.py
```

When a test says that Tasker's own part changed, raise `SHELL` and set the new mark. Avoid it where a page or a script will do.

A changed add-on needs a higher `version` in `fennec/manifest.json` and a new signature. Check it with `nix run nixpkgs#web-ext -- lint -s phone-catch/fennec --self-hosted`.

A value for a script goes through a variable that its task sets, such as `%pause_place`. Not through `%par1`: Tasker does not hand a script the variables whose names end in a digit (seen on his phone, 2026-12-28).

The shell on the phone is `mksh`: its `echo` turns a `\n` inside a JSON file into a line break, so files go through `cat` alone. The tests run the scripts with it.

Tasker replaces `%name` inside a script before running it, so the scripts must not contain one. A page must not contain `://` either: Tasker would treat it as an address.

A script from a release is evaluated, and there Tasker's functions need the prefix `tk.`; `build.py` puts it before them.
