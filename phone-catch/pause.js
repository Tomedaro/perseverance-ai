// Runs when the YouTube app comes to the front: is something planned for now? Then the sunset comes up, else nothing.
// The laptop writes the plan into the synced vault. Without a readable plan the phone is silent.
function read(text) { try { return JSON.parse(String(text)) || {}; } catch (e) { return {}; } }
var root = global('CatchRoot'), now = Date.now();
if (root) {
  var file = String(root).replace(/Catch$/, 'Phone/day.json');
  var plan = read(shell("cat '" + file.replace(/'/g, "'\"'\"'") + "'", false, 5)), state = read(global('PauseState'));
  var current = (plan.things || []).filter(function (t) { return t.start <= now && now < t.end; });
  var day = new Date(now - (plan.night || 0) * 60000), today = [day.getFullYear(), day.getMonth() + 1, day.getDate()].map(function (n) { return (n < 10 ? '0' : '') + n; }).join('-');
  var asked = current.map(function (t) { return t.id + t.end; }).join();
  // Away for less than five minutes is still the same visit.
  var same = asked === state.asked && now - (Number(global('PauseSeen')) || 0) < 300000;
  if (current.length && !same && !current.some(function (t) { return t.free; }) && state.off !== today && !(now < state.quiet)) {
    state.asked = asked;
    setGlobal('PauseState', JSON.stringify(state));
    setGlobal('PausePlan', JSON.stringify({ day: today, things: current }));
    setGlobal('PauseSeen', String(now));
    performTask('PAI Pause Screen', 100, '', '', '', false, false, '', false);
  }
}
