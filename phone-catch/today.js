// Today on the phone (ADR 0027): what the laptop wrote, with what he did here since. Used by today.html; no screen in here.
// The laptop writes tasks.json; the phone writes one file for each thing he does and deletes it once the laptop took it.
var KEY = /^\d{13}-[0-9a-f]{4}$/, MINUTE = 60000;
function sq(v) { return "'" + String(v).replace(/'/g, "'\"'\"'") + "'"; }
function two(n) { return ('0' + n).slice(-2); }
function folder(root) { return String(root).replace(/Catch$/, 'Phone'); }

function readCommand(root) {
  // cat alone: the echo of Android's shell turns a \n inside a file into a line of its own.
  return 'cd ' + sq(folder(root)) + ' || exit 3; [ -f tasks.json ] && { echo -n "T "; cat tasks.json; echo; }; ' +
    'for f in changes/*.json; do [ -f "$f" ] && { echo -n "C ${f#changes/} "; cat "$f"; echo; }; done; echo END';
}
function writeCommand(root, key, change) {
  if (!KEY.test(key)) throw new Error('bad key');
  return 'cd ' + sq(folder(root)) + ' && mkdir -p changes && cat > changes/.' + key + " <<'PAI_END' && mv changes/." + key + ' changes/' + key + '.json && echo OK\n' + JSON.stringify(change) + '\nPAI_END\n';
}
function forgetCommand(root, keys) {
  return 'cd ' + sq(folder(root)) + ' && rm -f ' + keys.filter(function (k) { return KEY.test(k); }).map(function (k) { return 'changes/' + k + '.json'; }).join(' ');
}
function parse(out) {
  var lines = String(out || '').split('\n').filter(function (l) { return l; }), plan = null, changes = {};
  if (lines[lines.length - 1] !== 'END') return null;
  lines.forEach(function (line) {
    try {
      if (line.slice(0, 2) === 'T ') { var value = JSON.parse(line.slice(2)); if (value.version === 1 && Array.isArray(value.rows)) plan = value; }
      var part = /^C (\S+)\.json (.*)$/.exec(line);
      if (part && KEY.test(part[1])) changes[part[1]] = JSON.parse(part[2]);
    } catch (e) { }  // still syncing
  });
  return { plan: plan, changes: changes };
}

function newKey(now, last) {
  // Later than the one before, so that the laptop does them in this order.
  return Math.max(now, last ? Number(last.slice(0, 13)) + 1 : 0) + '-' + ('000' + Math.floor(Math.random() * 65536).toString(16)).slice(-4);
}
function localTime(at) {
  var d = new Date(at), offset = -d.getTimezoneOffset(), away = Math.abs(offset);
  return isoDay(d) + 'T' + two(d.getHours()) + ':' + two(d.getMinutes()) + ':' + two(d.getSeconds()) + (offset < 0 ? '-' : '+') + two(Math.floor(away / 60)) + ':' + two(away - Math.floor(away / 60) * 60);
}
function isoDay(d) { return d.getFullYear() + '-' + two(d.getMonth() + 1) + '-' + two(d.getDate()); }
function dayOf(at, ahead) { var d = new Date(at); return isoDay(new Date(d.getFullYear(), d.getMonth(), d.getDate() + (ahead || 0))); }
// The day an evening belongs to: for some hours after midnight it is still the one before.
function eveningOf(at, night) { return dayOf(at - (night || 0) * MINUTE); }
// Tomorrow is after he has slept, and always later than the day it has.
function tomorrow(at, night, day) {
  var next = dayOf(at - (night || 0) * MINUTE, 1);
  return next > dayOf(at) || day !== next ? next : dayOf(at, 1);
}

// What he sees: the plan with every change the laptop has not taken yet.
function present(plan, changes, now) {
  var taken = plan.taken || [], back = {}, used = {}, rows = plan.rows.map(function (r) { return Object.assign({}, r); });
  var resting = !!plan.resting && plan.resting === eveningOf(now, plan.night), keys = Object.keys(changes).sort();
  keys.forEach(function (k) { if (changes[k].what === 'undo') back[changes[k].of] = true; });
  keys.forEach(function (k) {
    var c = changes[k], day = /^day:(\d{4}-\d\d-\d\d)(?:T(\d\d:\d\d))?$/.exec(c.what);
    if (taken.indexOf(k) >= 0 || back[k]) return;
    if (c.what === 'rest' || c.what === 'wake') { if (eveningOf(Date.parse(c.at), plan.night) === eveningOf(now, plan.night)) resting = c.what === 'rest'; }
    else if (c.what === 'said') used[c.key] = true;
    else rows = rows.filter(function (r) {
      if (r.id !== c.id) return true;
      if (day) { r.day = day[1]; r.time = day[2] || r.time; }
      if (c.what === 'no-day') { r.day = ''; r.time = ''; }
      return c.what !== 'done' && c.what !== 'let-go';
    });
  });
  return { rows: rows, resting: resting, back: back, sets: (plan.sets || []).filter(function (s) { return !used[s.key]; }) };
}

function minutesOf(clock) { return clock ? Number(clock.slice(0, 2)) * 60 + Number(clock.slice(3, 5)) : -1; }
// The deck: what is on today, first what is for now, then what is still to come, then what has no time or is past it.
function deck(rows, now) {
  var d = new Date(now), clock = d.getHours() * 60 + d.getMinutes(), today = dayOf(now);
  function rank(r) {
    var at = minutesOf(r.time);
    return at < 0 ? [2, 0] : at <= clock && clock < at + (r.minutes || 30) ? [0, at] : at > clock ? [1, at] : [3, at];
  }
  return rows.filter(function (r) { return r.day === today; }).map(function (r, n) { return { r: r, k: rank(r).concat(n) }; })
    .sort(function (a, b) { return a.k[0] - b.k[0] || a.k[1] - b.k[1] || a.k[2] - b.k[2]; }).map(function (x) { return x.r; });
}
// Then one small thing after another, in the order of the laptop; what waits for a later day only when he picked it himself.
function smaller(rows, small, now, picked) {
  var today = dayOf(now), by = {}, first = { id: picked, whole: true };
  rows.forEach(function (r) { by[r.id] = r; });
  return (picked ? [first] : []).concat((small || []).filter(function (s) { return s.id !== picked; }))
    .map(function (s) { var r = by[s.id]; return r && r.day !== today && (r.day < today || s === first) ? Object.assign({ whole: s.whole }, r) : null; }).filter(Boolean);
}

// --- The hand ------------------------------------------------------------------
// Fed with each reading of the motion sensors: t in ms; a: acceleration without gravity (m/s²); g: with it; r: turning (°/s).
// Answers 'shake', 'twist' (out and back again), 'down' (lies on its face), or ''.
function Hand() {
  var hits = [], peaks = [], calm = 0, waiting = 0, faceSince = 0, faceTold = false, quiet = 0;
  return function (t, a, g, r) {
    var n, axis;
    if (t < quiet) return '';
    for (n = 0; n < 3; n++) {
      if (Math.abs(a[n]) > 13) {
        var last = hits[hits.length - 1];
        if (!last || last.axis !== n || last.up !== a[n] > 0) hits.push({ t: t, axis: n, up: a[n] > 0 });
      }
      if (Math.abs(r[n]) > 260) {
        var peak = peaks[peaks.length - 1];
        if (!peak || peak.axis !== n || peak.up !== r[n] > 0) peaks.push({ t: t, axis: n, up: r[n] > 0 });
      }
    }
    hits = hits.filter(function (h) { return t - h.t < 1100; });
    peaks = peaks.filter(function (p) { return t - p.t < 700; });
    for (axis = 0; axis < 3; axis++) if (hits.filter(function (h) { return h.axis === axis; }).length >= 4) { hits = []; peaks = []; waiting = 0; quiet = t + 900; return 'shake'; }
    for (axis = 0; axis < 3; axis++) {
      var mine = peaks.filter(function (p) { return p.axis === axis; });
      if (mine.length >= 2 && mine[0].up !== mine[mine.length - 1].up) waiting = waiting || t;
    }
    // A twist ends with a still hand; a shake goes on.
    if (waiting) {
      calm = Math.max(Math.abs(r[0]), Math.abs(r[1]), Math.abs(r[2])) < 130 ? calm || t : 0;
      if (calm && t - calm > 140) { waiting = 0; calm = 0; peaks = []; hits = []; quiet = t + 700; return 'twist'; }
      if (t - waiting > 1200) { waiting = 0; calm = 0; }
    }
    if (g[2] < -8.8) { faceSince = faceSince || t; if (!faceTold && t - faceSince > 1200) { faceTold = true; return 'down'; } }
    else { faceSince = 0; faceTold = false; }
    return '';
  };
}
