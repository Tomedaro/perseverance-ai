// Saves one thought. The screen follows the CatchState global, so "caught" appears only once the file exists;
// on any failure the text is still in the field.
function sq(v) { return "'" + String(v).replace(/'/g, "'\"'\"'") + "'"; }
function two(n) { return (n < 10 ? '0' : '') + n; }
function localTime(d) {
  var offset = -d.getTimezoneOffset(), away = Math.abs(offset);
  return d.getFullYear() + '-' + two(d.getMonth() + 1) + '-' + two(d.getDate()) + 'T' + two(d.getHours()) + ':' + two(d.getMinutes()) + ':' + two(d.getSeconds()) +
    (offset < 0 ? '-' : '+') + two(Math.floor(away / 60)) + ':' + two(away - Math.floor(away / 60) * 60);
}
function newId() {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function (c) {
    var r = Math.random() * 16 | 0;
    return (c === 'x' ? r : (r & 3 | 8)).toString(16);
  });
}

var state = 'failed';
try {
  var text = typeof catch_text === 'undefined' ? '' : String(catch_text).trim();
  var keep = typeof catch_private !== 'undefined' && String(catch_private) === 'true';
  var root = global('CatchRoot');
  if (!root) state = 'setup';
  else if (!text) state = 'edit';
  else {
    var id = newId(), file = root + '/thoughts/' + id + '.json', partial = root + '/thoughts/.' + id + '.partial';
    var thought = { schema_version: 'catch_thought.v1', id: id, device: 'phone', created_at: localTime(new Date()), 'private': keep, text: text };
    if (writeFile(partial, JSON.stringify(thought), false)) {
      var out = shell('[ -s ' + sq(partial) + ' ] && mv ' + sq(partial) + ' ' + sq(file) + ' && printf CATCH_OK', false, 10);
      if (String(out).indexOf('CATCH_OK') >= 0) state = keep ? 'private' : 'caught';
    }
  }
} catch (e) { state = 'failed'; }
setGlobal('CatchState', state);
