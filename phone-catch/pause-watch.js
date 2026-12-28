// Every half minute while PipePipe stays in front: has a planned time begun? par1 names the visit; a newer one has its own
// watch, and this one ends.
function read(text) { try { return JSON.parse(String(text)) || {}; } catch (e) { return {}; } }
var spot = read(global('PausePipePipe'));
if (spot.on && String(spot.since) === String(par1)) {
  if (Date.now() >= spot.look && String(global('SCREEN')) !== 'off') performTask('PAI Pause', 100, 'PipePipe', 'still', '', false, false, '', false);
  else performTask('PAI Pause Watch', 100, String(par1), '', '', false, false, '', false);
}
