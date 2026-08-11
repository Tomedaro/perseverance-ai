# task-initiation-bridge

Opt-in real-device transport adapter for the laptop-owned task-initiation kernel.

The existing Obsidian vault is synchronized by Syncthing. Tasker writes
immutable JSON messages into the vault; the laptop bridge invokes the local
SQLite kernel and writes one active Card JSON file back into the synchronized
vault.

The module is disabled by default as a fail-safe deployment default. A host that uses the live Tasker adapter must opt in explicitly.

## Ownership and paths

Phone/Tasker writes:

```text
AI/inbox/task-initiation/stuck/<event_id>.json
AI/inbox/task-initiation/responses/<response_id>.json
AI/inbox/task-initiation/receipts/<receipt_id>.json
```

Laptop bridge writes:

```text
AI/outbox/to-phone/task-initiation/cards/<card_id>.json
AI/outbox/to-phone/task-initiation/cards-closed/<card_id>.json
AI/inbox/task-initiation/processed/<kind>/YYYY-MM-DD/*
AI/inbox/task-initiation/failed/<kind>/YYYY-MM-DD/*
$XDG_STATE_HOME/perseverance-ai/task-initiation-bridge/status.json
$XDG_STATE_HOME/perseverance-ai/task-initiation-bridge/events/YYYY-MM-DD.jsonl
AI/events/task-initiation-transport/receipts/<receipt_id>.json
```

The kernel database is local-only:

```text
$XDG_STATE_HOME/perseverance-ai/task-initiation/kernel.sqlite3
```

Never place it inside the synchronized vault.

The shared vault is bidirectional, but each transport path has one logical
writer. Do not edit, rename, or delete queue/Card files manually from the other
device. Syncthing conflict copies are treated as errors rather than alternate
messages.

## Card lifecycle

The phone queue contains at most one actionable Card:

```text
cards/<card_id>.json
```

A Receipt proves only that Tasker posted the notification. It does **not**
remove the Card or free the phone slot. The Card remains active until:

- Tasker writes a valid Response; or
- the Card expires and the retry timer reconciles it.

Only then does the bridge move the exact Card to:

```text
cards-closed/<card_id>.json
```

The closed copy prevents an exact old Stuck replay from resurrecting an expired
or already answered notification.

## Current scope

Implemented:

- immutable Stuck, Response, and frozen Card Receipt v1 queues;
- self-contained Stuck task descriptions captured on the phone at press time;
- exact kernel replay without duplicate Card publication;
- one active phone Card at a time;
- first-response-wins through the existing kernel;
- frozen notification Receipt v1 evidence without changing Card lifecycle;
- timer-driven expiry reconciliation;
- replay repair for Receipt reservation/evidence;
- processed/failed/closed archives;
- path activation plus a required retry path when stability delay is nonzero;
- local bridge locking;
- local status and operational diagnostics;
- synchronized immutable Receipt evidence files.

Not implemented or frozen:

- TaskNotes `task_ref` lookup;
- model/provider calls;
- kernel persistence of Receipt;
- kernel persistence of Receipt (not required for the pre-Outcome baseline);
- multiple simultaneous notifications;
- Outcome/evaluation metrics;
- retention/pruning for synchronized archives.

Receipt v1 remains transport evidence with `kernel_persisted: false`. Its frozen meaning is one successful Card-notification posting occurrence for a Card. Distinct Receipt IDs for the same Card are valid independent posting evidence, while the current Tasker adapter normally emits at most one per Card. Device/surface identity is intentionally absent; attribution to a particular device or surface would require a new version or separate transport metadata rather than silently widening v1.

The kernel uses receipt time as the authoritative Card-expiry boundary. A
Response may be queued while the phone is offline, but it must reach the laptop
before the Card expires; a late-arriving Response is refused even when its
phone timestamp is earlier. This spike does not change that safety policy.

## Bootstrap and NixOS

The vault initializer creates all transport directories. Rebuild once before
creating the Tasker profiles so the directories synchronize to Android.

The repository default is disabled. Enable it explicitly on a host only when the Tasker adapter is configured:

```nix
my.ai.taskInitiationBridge.enable = false;
```

Live host override:

```nix
my.ai.taskInitiationBridge.enable = true;
```

The default stability delay requires the retry timer. The module refuses the
unsafe combination of path-only activation with a nonzero delay.

After rebuilding:

```bash
systemctl --user status ai-task-initiation-stuck.path
systemctl --user status ai-task-initiation-responses.path
systemctl --user status ai-task-initiation-receipts.path
systemctl --user status ai-task-initiation-bridge.timer
journalctl --user -u ai-task-initiation-bridge.service -f
```

Manual one-shot:

```bash
ai-task-initiation-bridge --once
```

## Tasker setup

Set one Tasker global variable to the absolute Android path of the synchronized
`AI` directory:

```text
%TI_ROOT=/storage/emulated/0/Documents/Obsidian/MyVault/AI
```

Use the real path from Syncthing/Obsidian and grant Tasker access to it.

### Atomic queue publication helper

Do not write directly to the final `.json` path. Each Tasker producer first
writes a hidden `.partial` file and then renames it into the queue on the same
filesystem. The laptop ignores partial files. This prevents it from treating a
half-written local file as a permanent malformed message.

Prepend this helper to each writer JavaScriptlet below:

```javascript
function shQuote(value) {
  return "'" + String(value).replace(/'/g, "'\"'\"'") + "'";
}

function publishJson(queueDir, id, payload) {
  var finalPath = queueDir + '/' + id + '.json';
  var partialPath = queueDir + '/.' + id + '.json.partial';
  if (!writeFile(partialPath, JSON.stringify(payload), false)) return false;

  // The final name is immutable. Refuse to overwrite an existing message.
  var command =
    'if [ -e ' + shQuote(finalPath) + ' ]; then exit 17; fi; ' +
    'mv ' + shQuote(partialPath) + ' ' + shQuote(finalPath);
  var output = shell(command, false, 10);
  if (typeof output === 'undefined') {
    deleteFile(partialPath, 0, false);
    return false;
  }
  return true;
}
```

The rename is non-root and stays inside the synchronized vault filesystem.

### 1. `TI Queue Stuck`

The event must capture the task label **on the phone when the button is
pressed**. Do not leave `task_description` null and let the laptop use whatever
session happens to be active after reconnect; that can bind an offline event to
the wrong task.

First JavaScriptlet: read the synchronized session snapshot.

```javascript
var root = global('TI_ROOT');
var ti_task_description = '';
try {
  var raw = readFile(root + '/state/session/current.json');
  var session = JSON.parse(raw);
  if (session && session.status === 'active' &&
      typeof session.task === 'string') {
    ti_task_description = session.task.trim();
  }
} catch (e) {
  ti_task_description = '';
}
```

If `%ti_task_description` is empty, use Tasker's **Input Dialog** action to ask
what the user is trying to do. The action returns text in `%input`; add **Variable
Set** `%ti_task_description` to `%input`. Stop without writing anything if it
remains empty.

Second JavaScriptlet: write the immutable Stuck file.

```javascript
function uuidv4() {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
    var r = Math.random() * 16 | 0;
    var v = c === 'x' ? r : (r & 0x3 | 0x8);
    return v.toString(16);
  });
}

var event_id = uuidv4();
var root = global('TI_ROOT');
var payload = {
  schema_version: 'task_initiation_stuck.v1',
  event_id: event_id,
  source: 'tasker',
  occurred_at_epoch: Math.floor(Date.now() / 1000),
  task_ref: null,
  task_description: ti_task_description
};

var ok = publishJson(
  root + '/inbox/task-initiation/stuck', event_id, payload
);
if (!ok) {
  flashLong('Could not queue Stuck');
  exit();
}
flash('Stuck request queued');
```

The UUID is the retry identity. Do not generate a replacement ID merely because
the phone is offline.

### 2. `TI Scan Cards`

Create a **File Modified** profile for the existing directory:

```text
%TI_ROOT/outbox/to-phone/task-initiation/cards
```

The directory must already exist when the profile is saved. Set the task
collision policy to **Abort New Task**. The profile calls one scanner task; do
not trust a single event-path parameter. Also run the scanner on **Device Boot**
and when Tasker's monitor starts. On boot, wait until the synchronized directory
exists (or retry for a bounded period) before the first scan.

Scanner JavaScriptlet:

```javascript
var root = global('TI_ROOT');
var dir = root + '/outbox/to-phone/task-initiation/cards';
var listed = listFiles(dir, false);
var ti_no_card = '0';
var ti_suppress_notification = '0';

if (typeof listed === 'undefined' || !listed) {
  ti_no_card = '1';
} else {
  var jsonPaths = listed.split('\n').filter(function(path) {
    var name = path.substring(path.lastIndexOf('/') + 1);
    return name.endsWith('.json') && name.charAt(0) !== '.';
  });
  var validPaths = jsonPaths.filter(function(path) {
    var name = path.substring(path.lastIndexOf('/') + 1);
    return /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\.json$/.test(name);
  });

  if (jsonPaths.length !== 1 || validPaths.length !== 1) {
    if (jsonPaths.length > 0) {
      flashLong('Task initiation: invalid or multiple Card files');
    }
    ti_no_card = '1';
  } else {
    try {
      var path = validPaths[0];
      var name = path.substring(path.lastIndexOf('/') + 1);
      var card = JSON.parse(readFile(path));
      var nowEpoch = Math.floor(Date.now() / 1000);
      if (!card || card.schema_version !== 'task_initiation_card.v1' ||
          card.card_id + '.json' !== name ||
          typeof card.task_label !== 'string' ||
          !card.tiny_start ||
          typeof card.tiny_start.instruction !== 'string' ||
          typeof card.start_countdown_seconds !== 'number' ||
          typeof card.expires_at_epoch !== 'number' ||
          card.expires_at_epoch <= nowEpoch) {
        throw new Error('invalid Card projection');
      }
      setGlobal('TI_CARD_ID', card.card_id);
      setGlobal('TI_CARD_TASK', card.task_label);
      setGlobal('TI_CARD_INSTRUCTION', card.tiny_start.instruction);
      setGlobal('TI_CARD_COUNTDOWN', String(card.start_countdown_seconds));

      if (global('TI_RESPONDED_CARD_ID') === card.card_id) {
        // A Response is already queued locally, possibly while offline.
        ti_suppress_notification = '1';
      } else {
        setGlobal('TI_RESPONDED_CARD_ID', '');
      }
    } catch (e) {
      flashLong('Task initiation: could not read Card');
      ti_no_card = '1';
    }
  }
}
```

Then:

- if `%ti_no_card ~ 1`, use **Notify Cancel** for the stable title and clear
  `%TI_CARD_*` and `%TI_RESPONDED_CARD_ID`;
- if `%ti_suppress_notification ~ 1`, keep the notification cancelled and stop;
- otherwise issue the notification every time the scanner runs.

Unexpected JSON, expired Cards, or Syncthing conflict copies make the scanner
fail closed rather than silently selecting one Card. Repeated Notify actions with the same nonempty
title replace the existing notification. This is intentional: it restores the active Card after Android or
Tasker restart without stacking duplicates.

Create a dedicated Tasker notification category such as `AI Task Initiation`
and configure its visibility/sound once in Android settings. Then use:

```text
Category: AI Task Initiation
Title: AI: Take one small step
Text: <task label>
      <tiny-start instruction>
      Tap notification to Start
Permanent: enabled
Action 1: TI Respond Shrink
Action 2: TI Respond Blocked
Action 3: TI Respond Defer
```

Create a separate Tasker **Notification Click** profile matching the title
`AI: Take one small step`; its task is `TI Respond Start`. The notification must
be Permanent so tapping it cannot remove the only response surface before the
Response file is durably written. The response task explicitly cancels it after
a successful write.

Immediately after each successful Notify action, write a fresh immutable Receipt:

```javascript
function uuidv4() {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
    var r = Math.random() * 16 | 0;
    var v = c === 'x' ? r : (r & 0x3 | 0x8);
    return v.toString(16);
  });
}

var root = global('TI_ROOT');
var card_id = global('TI_CARD_ID');
var receipt_id = uuidv4();
var posted_at_epoch = Math.floor(Date.now() / 1000);
var payload = {
  schema_version: 'task_initiation_card_receipt.v1',
  receipt_id: receipt_id,
  card_id: card_id,
  posted_at_epoch: posted_at_epoch
};
var ok = publishJson(
  root + '/inbox/task-initiation/receipts', receipt_id, payload
);
if (!ok) flashLong('Could not queue Card Receipt');
```

Each successful Notify invocation gets a fresh Receipt ID. Reusing one ID with a new timestamp would be an idempotency conflict. Receipt v1 is posting evidence and must not cancel the notification. The current operational Tasker project emits at most one Receipt per Card; exact replay is idempotent.

### 3. Response tasks

Create four wrappers. Each wrapper captures the current Card into a **local**
variable before any dialog, then passes an immutable JSON argument to the shared
writer. Do not let the shared task reread `%TI_CARD_ID` after a dialog: an expiry
scan or a newly synchronized Card could change the global in the meantime.

For Start/Defer, build `%ti_response_args` in a JavaScriptlet:

```javascript
var ti_response_args = JSON.stringify({
  card_id: global('TI_CARD_ID'),
  detail: null
});
```

For Shrink/Blocked, first capture:

```javascript
var ti_response_card_id = global('TI_CARD_ID');
```

Then show **Input Dialog**. It returns the detail in `%input`. If the dialog is
cancelled or the value is empty, stop. Otherwise build:

```javascript
var ti_response_args = JSON.stringify({
  card_id: ti_response_card_id,
  detail: input.trim()
});
```

The wrappers call the same task:

```text
TI Respond Start   → Parameter 1 = start,   Parameter 2 = %ti_response_args
TI Respond Shrink  → Parameter 1 = shrink,  Parameter 2 = %ti_response_args
TI Respond Blocked → Parameter 1 = blocked, Parameter 2 = %ti_response_args
TI Respond Defer   → Parameter 1 = defer,   Parameter 2 = %ti_response_args
```

Set `TI Write Response` to **Abort New Task**. Task parameters are available as
`par1` and `par2`:

```javascript
function uuidv4() {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
    var r = Math.random() * 16 | 0;
    var v = c === 'x' ? r : (r & 0x3 | 0x8);
    return v.toString(16);
  });
}

var action = par1;
var args;
try {
  args = JSON.parse(par2);
} catch (e) {
  flashLong('Invalid Response arguments');
  exit();
}
var card_id = args.card_id;
var detail = args.detail || null;
if (!card_id) {
  flashLong('No Card for Response');
  exit();
}
if (action === 'start' || action === 'defer') detail = null;
if ((action === 'shrink' || action === 'blocked') && !detail) {
  flashLong('Response detail is required');
  exit();
}

var response_id = uuidv4();
var root = global('TI_ROOT');
var payload = {
  schema_version: 'task_initiation_response.v1',
  response_id: response_id,
  card_id: card_id,
  action: action,
  detail: detail,
  occurred_at_epoch: Math.floor(Date.now() / 1000)
};
var ok = publishJson(
  root + '/inbox/task-initiation/responses', response_id, payload
);
if (!ok) {
  flashLong('Could not queue Response');
  exit();
}

setGlobal('TI_RESPONDED_CARD_ID', card_id);
```

Only after this JavaScriptlet succeeds, run **Notify Cancel** for
`AI: Take one small step`. Keeping `%TI_RESPONDED_CARD_ID` prevents the scanner
from restoring the same Card while its Response is still queued offline. It is
cleared when the Card disappears or a different Card arrives.

A Start wrapper may then launch one Tasker-only countdown using
`%TI_CARD_COUNTDOWN`. It must not write TaskNotes, emit `action.v1`, start a
session/recovery flow, or open another app/URI in this spike.


## Generated Tasker project

The repository now includes a safe Tasker 6.7.6-beta Scene V2 calibration
project under `task-initiation-bridge/tasker/`. Import and round-trip that
project before generating the operational Tasker project. The calibration has
no profiles or transport authority; it exists only to establish the phone's
actual Tasker XML normalization and Scene V2 compatibility.

See `task-initiation-bridge/tasker/README.md`.

## Required live checks

Before calling Milestone 3 complete, record evidence for:

1. directories exist on both devices before Tasker writes;
2. offline Stuck retention with one stable ID and captured task description;
3. reconnect and exactly-once Card publication;
4. notification posting and Receipt creation without Card cancellation;
5. Start/Shrink/Blocked/Defer callbacks;
6. offline Response suppression across Android/Tasker restart;
7. response-card identity remains stable while a Shrink/Blocked dialog is open;
8. active notification restoration after reboot when no Response is pending;
9. an expired Card is cancelled locally and not re-notified;
10. a queued offline Response that reaches the laptop before expiry is applied,
    while one arriving after expiry is visibly refused;
9. exact replay without duplicate kernel consequence;
10. Card expiry and notification cancellation;
11. phone/laptop clock difference;
12. one-active-Card backpressure;
13. Tasker-only countdown authority boundaries.
