// Reads and marks the synced files through one shell command each. Used by thoughts.html.
var ID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
function sq(v) { return "'" + String(v).replace(/'/g, "'\"'\"'") + "'"; }

function readCommand(root) {
  return 'cd ' + sq(root) + ' || exit 3; ' +
    'for f in thoughts/*.json; do [ -f "$f" ] && { echo "T $(cat "$f")"; }; done; ' +
    'for f in answers/*.json; do [ -f "$f" ] && { echo "A $(cat "$f")"; }; done; ' +
    'for f in marks/*; do [ -f "$f" ] && echo "M ${f#marks/}"; done; echo END';
}
function markCommand(root, id, kind) {
  if (!ID.test(id)) throw new Error('bad id');
  var go = 'cd ' + sq(root) + ' && mkdir -p marks && : > marks/' + id + '.phone.' + kind;
  // The mark comes first: with it, a late sync cannot bring the text back.
  return go + (kind === 'deleted' ? ' && rm -f thoughts/' + id + '.json answers/' + id + '.json' : '') + ' && echo OK';
}

// Newest first. Returns null when the output is not complete.
function parse(out) {
  var lines = String(out || '').split('\n').filter(function (l) { return l; });
  if (lines[lines.length - 1] !== 'END') return null;
  var thoughts = [], answers = {}, marks = { read: {}, deleted: {} };
  lines.forEach(function (line) {
    var rest = line.slice(2), value;
    if (line[0] === 'M') {
      var part = rest.split('.');
      if (part.length === 3 && ID.test(part[0]) && marks[part[2]]) marks[part[2]][part[0]] = true;
      return;
    }
    try { value = JSON.parse(rest); } catch (e) { return; } // still syncing
    if (!value || !ID.test(value.id)) return;
    if (line[0] === 'T' && value.schema_version === 'catch_thought.v1' && typeof value.text === 'string') thoughts.push(value);
    if (line[0] === 'A' && typeof value.lead === 'string' && typeof value.why === 'string') answers[value.id] = value;
  });
  return thoughts.filter(function (t) { return !marks.deleted[t.id]; }).map(function (t) {
    var secret = t['private'] !== false, answer = secret ? null : answers[t.id] || null;
    return { id: t.id, text: t.text, at: Date.parse(t.created_at) || 0, answer: answer,
      state: secret ? 'private' : !answer ? 'waiting' : marks.read[t.id] ? 'read' : 'ready' };
  }).sort(function (a, b) { return b.at - a.at; });
}

function when(at, now) {
  var d = new Date(at), today = new Date(now), midnight = new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime();
  if (at >= midnight) return ('0' + d.getHours()).slice(-2) + ':' + ('0' + d.getMinutes()).slice(-2);
  if (at >= midnight - 864e5) return 'yesterday';
  return d.getDate() + ' ' + ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][d.getMonth()];
}
