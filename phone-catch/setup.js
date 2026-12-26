// Runs once: finds the synced vault, proves that a file can be written there and remembers the folder.
function sq(v) { return "'" + String(v).replace(/'/g, "'\"'\"'") + "'"; }
function sh(cmd, seconds) { var out = shell(cmd, false, seconds); return typeof out === 'undefined' || out === null ? '' : String(out); }

var found = sh('find -L /sdcard -maxdepth 7 -path "*/Perseverance/Goals.md" 2>/dev/null', 40)
  .split('\n').map(function (p) { return p.trim(); })
  .filter(function (p) { return p && p.indexOf('/.') < 0; });
var vault = found.length === 1 ? found[0].slice(0, -'/Perseverance/Goals.md'.length) : null;
if (!vault) vault = prompt('Paste the full path of your Obsidian vault on this phone (the folder that contains Perseverance).', '/storage/emulated/0/Documents/');
vault = String(vault || '').trim().replace(/\/+$/, '');

if (!vault) flashLong('Catch is not set up: no folder given.');
else {
  var root = vault + '/Perseverance/Catch';
  var probe = root + '/.probe';
  var ready = sh('[ -f ' + sq(vault + '/Perseverance/Goals.md') + ' ] && mkdir -p ' + sq(root + '/thoughts') + ' && printf CATCH_OK', 10);
  if (ready.indexOf('CATCH_OK') < 0) flashLong('Catch is not set up: no Perseverance/Goals.md in ' + vault);
  else if (!writeFile(probe, 'ok', false) || sh('cat ' + sq(probe) + ' && rm ' + sq(probe), 10).indexOf('ok') < 0) flashLong('Catch is not set up: Tasker cannot write to ' + root);
  else { setGlobal('CatchRoot', root); flashLong('Catch is ready. Folder: ' + root); }
}
