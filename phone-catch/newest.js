// Runs the newest version of @@NAME@@ that the laptop has published, else the one that came with the project.
var paiText = '', paiDir = global('PaiDir');
if (paiDir && typeof tk !== 'undefined') paiText = String(shell("grep '^@@NAME@@\t' '" + paiDir + "/release'", false, 5) || '');
if (paiText.indexOf('@@NAME@@\t') === 0) {
  try { eval(JSON.parse(paiText.slice(paiText.indexOf('\t') + 1))); } catch (e) { setGlobal('PaiProblem', '@@NAME@@: ' + e); }
} else {
@@OWN@@
}
