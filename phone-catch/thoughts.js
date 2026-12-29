// Reads and marks the synced files through one shell command each. Used by thoughts.html.
var ID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
var KIND = /^(read|thought|ask|deleted|plan\.(someday|\d{4}-\d\d-\d\d(T\d{4})?)(\.new)?)$/;
var LINK = /^https?:\/\/\S+(\s+https?:\/\/\S+)*$/i; // as in catch.py: kept without an answer until he asks
function sq(v) { return "'" + String(v).replace(/'/g, "'\"'\"'") + "'"; }

// The files go through `cat` alone: the echo of Android's shell turns a \n inside them into a line of its own.
function readCommand(root) {
  return 'cd ' + sq(root) + ' || exit 3; ' +
    'for f in thoughts/*.json; do [ -f "$f" ] && { echo -n "T "; cat "$f"; echo; }; done; ' +
    'for f in answers/*.json; do [ -f "$f" ] && { echo -n "A "; cat "$f"; echo; }; done; ' +
    'for f in plans/*.json; do [ -f "$f" ] && { echo -n "P "; cat "$f"; echo; }; done; ' +
    'for f in marks/*; do [ -f "$f" ] && echo "M ${f#marks/}"; done; echo END';
}
function markCommand(root, id, kind) {
  if (!ID.test(id) || !KIND.test(kind)) throw new Error('bad mark');
  var go = 'cd ' + sq(root) + ' && mkdir -p marks && : > marks/' + id + '.phone.' + kind;
  // The mark comes first: with it, a late sync cannot bring the text back.
  return go + (kind === 'deleted' ? ' && rm -f thoughts/' + id + '.json answers/' + id + '.json plans/' + id + '.json' : '') + ' && echo OK';
}

// Newest first. Returns null when the output is not complete. The states are those of catch.py's view.
function parse(out) {
  var lines = String(out || '').split('\n').filter(function (l) { return l; });
  if (lines[lines.length - 1] !== 'END') return null;
  var thoughts = [], answers = {}, records = {}, asks = {}, marks = { read: {}, thought: {}, ask: {}, deleted: {} };
  lines.forEach(function (line) {
    var rest = line.slice(2), value;
    if (line[0] === 'M') {
      var part = rest.split('.'), id = part[0];
      if (!ID.test(id) || !KIND.test(part.slice(2).join('.'))) return;
      if (part[2] === 'plan') (asks[id] = asks[id] || []).push(rest);
      else marks[part[2]][id] = true;
      return;
    }
    try { value = JSON.parse(rest); } catch (e) { return; } // still syncing
    if (!value || !ID.test(value.id)) return;
    if (line[0] === 'T' && value.schema_version === 'catch_thought.v1' && typeof value.text === 'string') thoughts.push(value);
    if (line[0] === 'A' && typeof value.lead === 'string' && typeof value.why === 'string') answers[value.id] = value;
    if (line[0] === 'P' && Array.isArray(value.tried)) records[value.id] = value;
  });
  return thoughts.filter(function (t) { return !marks.deleted[t.id]; }).map(function (t) {
    var secret = t['private'] !== false, answer = secret ? null : answers[t.id] || null;
    var plan = answer && answer.plan || null, record = !secret && records[t.id] || null;
    var asked = plan && (asks[t.id] || []).some(function (name) { return !record || record.tried.indexOf(name) < 0; });
    return { id: t.id, text: t.text, at: Date.parse(t.created_at) || 0, answer: answer, plan: plan,
      scheduled: record && record.state === 'added' ? record.scheduled : null,
      clash: record && record.state === 'exists' ? record.title : '',
      state: secret ? 'private' : record && record.state === 'added' ? 'added' : !answer ? LINK.test(t.text.trim()) && !marks.ask[t.id] ? 'link' : 'waiting' :
        asked || record && record.state === 'adding' ? 'adding' : plan && plan.sure && !marks.thought[t.id] ? 'plan' :
        marks.read[t.id] || marks.thought[t.id] ? 'read' : 'ready' };
  }).sort(function (a, b) { return b.at - a.at; });
}

var DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
var MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
function two(n) { return ('0' + n).slice(-2); }
function when(at, now) {
  var d = new Date(at), today = new Date(now), midnight = new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime();
  if (at >= midnight) return two(d.getHours()) + ':' + two(d.getMinutes());
  if (at >= new Date(today.getFullYear(), today.getMonth(), today.getDate() - 1).getTime()) return 'yesterday';
  return d.getDate() + ' ' + MONTHS[d.getMonth()].slice(0, 3);
}

// Days are local "2026-12-27" strings; a day is not always 24 hours long.
function dayAt(n, now) { var d = new Date(now); return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n); }
function iso(d) { return d.getFullYear() + '-' + two(d.getMonth() + 1) + '-' + two(d.getDate()); }
function fromIso(s) { var p = s.slice(0, 10).split('-'); return new Date(+p[0], p[1] - 1, +p[2]); }
function daysTo(s, now) { return Math.round((fromIso(s) - dayAt(0, now)) / 864e5); }
function longWhen(s) {
  if (!s) return 'No day yet';
  var d = fromIso(s);
  return DAYS[d.getDay()] + ' ' + d.getDate() + ' ' + MONTHS[d.getMonth()] + (s.length > 10 ? ', ' + s.slice(11) : '');
}

// What is picked on a card. day: '' = no day, '?' = the planned day has passed and a new one is needed.
function firstPick(row, now) {
  var day = row.plan.day, left = day ? daysTo(day, now) : 0;
  return { id: row.id, day: !day ? '' : left < 0 ? '?' : day, time: row.plan.time, week: Math.max(0, Math.floor(left / 7) * 7) };
}
function planKind(pick, again) {
  return 'plan.' + (pick.day ? pick.day + (pick.time ? 'T' + pick.time.replace(':', '') : '') : 'someday') + (again ? '.new' : '');
}
