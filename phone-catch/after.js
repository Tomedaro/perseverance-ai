// What a new version brings beside Tasker's own part: Obsidian on the phone, whose settings do not sync, and a note to the
// laptop about what is here. update.js runs it, once a day and for each new version, and has set root, dir, had and SHELL.
var vault = String(root).replace(/\/Perseverance\/Catch$/, ''), own = vault + '/.obsidian', touched = [], troubles = [];
function file(path) { return sh('cat ' + sq(path) + ' 2>/dev/null'); }
function there(test) { return sh('[ ' + test + ' ] && printf OK') === 'OK'; }
function parse(text, other) { try { return JSON.parse(text); } catch (e) { return other; } }
function part(name) { var line = sh('grep ' + sq('^' + name + '\t') + ' ' + sq(dir + '/release')); return JSON.parse(line.slice(line.indexOf('\t') + 1)); }
function put(name, text) {
  // What was there first stays in Tasker's folder, once.
  var to = own + '/' + name, partial = own + '/.pai.partial', kept = dir + '/before/' + name.replace(/\//g, '_');
  sh('mkdir -p ' + sq(dir + '/before') + ' ' + sq(to.replace(/\/[^\/]*$/, '')) + '; [ -e ' + sq(kept) + ' ] || cp ' + sq(to) + ' ' + sq(kept));
  if (writeFile(partial, text, false) && sh('[ -s ' + sq(partial) + ' ] && mv ' + sq(partial) + ' ' + sq(to) + ' && printf OK') === 'OK') touched.push(name);
}
// A setting is given until it was found there on a later day: an Obsidian that is open can write its old one over it. After
// that it is his, and changing it on the phone is respected.
function give(key, value, name, empty, found, change) {
  var text = file(own + '/' + name).trim(), now = text ? parse(text, null) : empty;
  if (now === null || String(global(key) || '') === 'seen ' + value) return;  // a damaged file is his to look at
  if (!text && there('-s ' + sq(own + '/' + name))) { troubles.push('could not read ' + name); return; }
  if (found(now)) { setGlobal(key, 'seen ' + value); return; }
  change(now); save(name, now); setGlobal(key, 'given ' + value);
}
function save(name, value) { put(name, JSON.stringify(value, null, 2)); }

// The folders of the vault until 29 December 2026, and where they went. The longest comes first.
var MOVED = [['001Zettelkasten/Daily', 'Days'], ['001Zettelkasten/Weekly', 'Days/Weeks'], ['001Zettelkasten/02Communication', 'Library/Speech'], ['001Zettelkasten/03People', 'Library/People'],
  ['003functionalFiles/Templates', 'Workshop/Templates'], ['003functionalFiles/Skript', 'Workshop/Templates/Skript'], ['001Zettelkasten', 'Desk'], ['002Files', 'Workshop/Files'],
  ['000MySelf', 'Me'], ['Excalidraw', 'Workshop/Drawings']];
function place(value) {
  for (var i = 0; i < MOVED.length; i++) if (value === MOVED[i][0] || value.indexOf(MOVED[i][0] + '/') === 0) {
    var to = MOVED[i][1] + value.slice(MOVED[i][0].length), name = value.replace(/^.*\//, '');
    if (!/\.(md|canvas|base)$/.test(name) || there('-e ' + sq(vault + '/' + to))) return to;
    // A note was sorted by itself: it is where the only one of its name is now.
    var found = sh('cd ' + sq(vault) + ' && find . -name ' + sq(name.replace(/[\[\]*?\\]/g, '\\$&')) + ' -not -path "*/.*"').split('\n').filter(Boolean);
    return found.length === 1 ? found[0].slice(2) : value;
  }
  return value;
}
// Changes only what is a path: it says so by its name, or has a folder in it.
function follow(value, name, seen) {
  if (typeof value === 'string') {
    var to = value.length < 300 && value.indexOf('\n') < 0 && (value.indexOf('/') > 0 || /folder|path|dir|location/i.test(name)) ? place(value) : value;
    if (to !== value) seen.push(name);
    return to;
  }
  if (Array.isArray(value)) return value.map(function (v) { return follow(v, name, seen); });
  if (value && typeof value === 'object') { var out = {}; Object.keys(value).forEach(function (k) { out[k] = follow(value[k], k, seen); }); return out; }
  return value;
}

var told = { version: had, shell: SHELL, at: new Date().toISOString(), page: String(navigator.userAgent).replace(/^.*Chrome\/(\d+).*$/, '$1'),
  problem: String(global('PaiProblem') || ''), profiles: String(global('PENABLED') || '').split(',').filter(function (n) { return n.indexOf('PAI') === 0; }) };
function obsidian() {
  var arrived = there('-d ' + sq(vault + '/Days')) && !there('-d ' + sq(vault + '/001Zettelkasten/Daily'));
  // The house and the signs: his switch counts once they have been seen switched on.
  var house = 'plugins/perseverance-house/', version = JSON.parse(part('house/manifest.json')).version;
  if ((parse(file(own + '/' + house + 'manifest.json'), {}) || {}).version !== version) ['main.js', 'styles.css', 'manifest.json'].forEach(function (n) { put(house + n, part('house/' + n)); });
  if (file(own + '/snippets/perseverance-signs.css').trim() !== part('house/signs.css').trim()) put('snippets/perseverance-signs.css', part('house/signs.css'));
  give('PaiHouse', 'on', 'community-plugins.json', [], function (now) { return now.indexOf('perseverance-house') >= 0; }, function (now) { now.push('perseverance-house'); });
  give('PaiSigns', 'on', 'appearance.json', {}, function (now) { return (now.enabledCssSnippets || []).indexOf('perseverance-signs') >= 0; },
    function (now) { now.enabledCssSnippets = (now.enabledCssSnippets || []).concat(['perseverance-signs']); });
  if (arrived) {
    // Where new notes, daily notes, pictures and templates go: as on the laptop.
    var folders = JSON.parse(part('folders.json'));
    Object.keys(folders).forEach(function (name) {
      var mine = folders[name];
      give('Pai' + name.replace(/(^|-)(.)/g, function (m, dash, c) { return c.toUpperCase(); }), JSON.stringify(mine), name + '.json', {},
        function (now) { return Object.keys(mine).every(function (k) { return JSON.stringify(now[k]) === JSON.stringify(mine[k]); }); },
        function (now) { Object.keys(mine).forEach(function (k) { now[k] = mine[k]; }); });
    });
    var left = [];
    sh('cd ' + sq(own) + ' && ls *.json plugins/*/data.json 2>/dev/null').split('\n').forEach(function (name) {
      if (!name || /^workspace/.test(name) || !there('$(wc -c <' + sq(own + '/' + name) + ') -lt 1000000')) return;
      var was = parse(file(own + '/' + name), null), seen = [];
      if (was === null) return;
      var now = follow(was, '', seen);
      if (seen.length && String(global('PaiMoved') || '').split('|').indexOf(name) < 0) { save(name, now); setGlobal('PaiMoved', String(global('PaiMoved') || '') + '|' + name); }
      else if (seen.length) left.push(name + ': ' + seen.slice(0, 5).join(', '));
    });
    told.left = left;
  }
  told.obsidian = { arrived: arrived, changed: touched, plugins: (parse(file(own + '/community-plugins.json'), []) || []).length };
}
// The report comes whatever happened before it, and before anything that is only for his eyes.
try { if (there('-d ' + sq(own))) obsidian(); } catch (e) { troubles.push('obsidian: ' + e); }
if (troubles.length) told.problem = [told.problem].concat(troubles).filter(Boolean).join('; ');
var folder = String(root).replace(/Catch$/, 'Phone');
sh('cd ' + sq(folder) + " && cat >.phone.partial <<'PAI_END' && mv .phone.partial phone.json\n" + JSON.stringify(told) + '\nPAI_END\n');
if (touched.length) flashLong('Obsidian on this phone follows the laptop now. Close it and open it again once.');
