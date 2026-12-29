// Takes the newest version that the laptop has published (ADR 0028). Runs after a screen is open. It is part of the project,
// so what it does can only change with an import.
//   latest    a number; most of the time nothing else is read
//   release   first line: the signature of all that follows; second: {version, shell}; then one line for each file:
//             its name, a tab, its text as JSON
// The copy is checked, not the file in the vault: any application that may write there could change it meanwhile.
(function () {  // Tasker would copy every variable of a script that is not inside a function
var SHELL = @@SHELL@@, KEY = '@@KEY@@';
function sq(v) { return "'" + String(v).replace(/'/g, "'\"'\"'") + "'"; }
function sh(cmd) { var out = shell(cmd, false, 20); return typeof out === 'undefined' || out === null ? '' : String(out); }
function sha256(text) {  // of plain ASCII
  var K = [], H = [], n = 2, words = [], w = [], i, t;
  function part(x) { return ((x - Math.floor(x)) * 4294967296) | 0; }
  for (; K.length < 64; n++) { for (i = 2; i * i <= n && n % i; i++); if (i * i > n) { if (H.length < 8) H.push(part(Math.sqrt(n))); K.push(part(Math.cbrt(n))); } }
  for (i = 0; i < text.length; i++) words[i >> 2] |= text.charCodeAt(i) << (24 - (i & 3) * 8);
  words[text.length >> 2] |= 128 << (24 - (text.length & 3) * 8);
  words[(((text.length + 8) >> 6) << 4) + 15] = text.length * 8;
  function turn(x, k) { return (x >>> k) | (x << (32 - k)); }
  for (var at = 0; at < words.length; at += 16) {
    var h = H.slice();
    for (t = 0; t < 64; t++) {
      if (t < 16) w[t] = words[at + t] | 0;
      else { var a = w[t - 15], b = w[t - 2]; w[t] = (w[t - 16] + (turn(a, 7) ^ turn(a, 18) ^ (a >>> 3)) + w[t - 7] + (turn(b, 17) ^ turn(b, 19) ^ (b >>> 10))) | 0; }
      var one = (h[7] + (turn(h[4], 6) ^ turn(h[4], 11) ^ turn(h[4], 25)) + ((h[4] & h[5]) ^ (~h[4] & h[6])) + K[t] + w[t]) | 0;
      var two = ((turn(h[0], 2) ^ turn(h[0], 13) ^ turn(h[0], 22)) + ((h[0] & h[1]) ^ (h[0] & h[2]) ^ (h[1] & h[2]))) | 0;
      h = [(one + two) | 0, h[0], h[1], h[2], (h[3] + one) | 0, h[4], h[5], h[6]];
    }
    for (t = 0; t < 8; t++) H[t] = (H[t] + h[t]) | 0;
  }
  return H.map(function (x) { return ('0000000' + (x >>> 0).toString(16)).slice(-8); }).join('');
}
function signed(signature, body) {  // RSA with 2048 bits, PKCS #1 v1.5
  if (!/^[0-9a-f]{512}$/.test(signature)) return false;
  var key = BigInt('0x' + KEY), one = BigInt('0x' + signature), got = one;
  for (var i = 0; i < 16; i++) got = got * got % key;
  got = got * one % key;
  return got === BigInt('0x1' + new Array(203).join('ff') + '003031300d060960864801650304020105000420' + sha256(body));
}

var root = global('CatchRoot'), had = Number(global('PaiVersion') || 0), today = new Date(Date.now()).toDateString();
if (root) {
  var app = String(root).replace(/Catch$/, 'Phone/app'), latest = Number(sh('cat ' + sq(app + '/latest') + ' 2>/dev/null')), dir = String(global('PaiDir') || '');
  if (latest > had) {
    // Tasker's own folder, which no other application can read or write.
    dir = sh('P=$(tr "\\0" "\\n" </proc/$PPID/cmdline | head -1); [ -n "$P" ] && [ -w "/data/data/$P" ] || P=net.dinglisch.android.taskerm; D="/data/data/$P/files/pai"; ' +
      'mkdir -p "$D" && cp ' + sq(app + '/release') + ' "$D/new" && printf "$D"').trim();
    var text = dir ? sh('cat ' + sq(dir + '/new')) : '', cut = text.indexOf('\n'), body = text.slice(cut + 1).replace(/\n$/, ''), about = {};
    if (cut > 0 && signed(text.slice(0, cut), body)) about = JSON.parse(body.slice(0, body.indexOf('\n')));
    if (!about.version) {  // not whole yet, or not from the laptop: the next time looks again
      var folder = String(root).replace(/Catch$/, 'Phone');
      if (writeFile(folder + '/.phone.partial', JSON.stringify({ version: had, shell: SHELL, problem: dir ? 'release not whole or not signed' : 'no folder of its own' }), false)) sh('mv ' + sq(folder + '/.phone.partial') + ' ' + sq(folder + '/phone.json'));
    }
    if (about.shell > SHELL) {
      if (global('PaiNeeds') !== String(about.version)) flashLong('Perseverance: a new part for Tasker has arrived. Import Perseverance.prj.xml from Workshop, Phone setup.');
      setGlobal('PaiNeeds', String(about.version));
    } else if (about.version > had && sh('cd ' + sq(dir) + ' && mv new release && rm -f tried.* && printf OK') === 'OK') {
      setGlobal('PaiDir', dir); setGlobal('PaiVersion', String(about.version)); setGlobal('PaiProblem', ''); setGlobal('PaiDay', '');
      had = about.version;
    }
  }
  // Once a day, and at once with a new version: what belongs to it outside of Tasker, and a note to the laptop.
  if (had && global('PaiDay') !== today) {
    setGlobal('PaiDay', today);
    var line = sh('grep ' + sq('^after.js\t') + ' ' + sq(dir + '/release'));
    if (line) try { eval(JSON.parse(line.slice(line.indexOf('\t') + 1))); } catch (e) { setGlobal('PaiProblem', 'after.js: ' + e); }
  }
}
})();
