// Runs after the catch screen is already open: how many answers have not been read on any device.
var root = global('CatchRoot'), n = '0';
if (root) {
  var out = shell("cd '" + String(root).replace(/'/g, "'\"'\"'") + "' && N=0; for f in answers/*.json; do i=${f#answers/}; i=${i%.json}; " +
    '[ -f "$f" ] && [ ! -e "marks/$i.phone.read" ] && [ ! -e "marks/$i.laptop.read" ] && [ ! -e "marks/$i.phone.deleted" ] && [ ! -e "marks/$i.laptop.deleted" ] && N=$((N+1)); done; echo "N=$N"', false, 10);
  var found = /N=(\d+)/.exec(String(out));
  if (found) n = found[1];
}
setGlobal('CatchNew', n);
