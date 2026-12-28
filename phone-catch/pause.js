// Is something planned for now? Then the sunset comes up, else nothing. Runs when PipePipe comes to the front, for each
// sign of life from AsuraScans (once a minute while it is read), and when PAI Pause Watch says that it is time.
// The task sets pause_place, and pause_still when the place has been in front all the time. Not par1: Tasker does not hand
// a script the variables whose names end in a digit.
// The laptop writes the plan into the synced vault. Without a readable plan the phone is silent.
function read(text) { try { return JSON.parse(String(text)) || {}; } catch (e) { return {}; } }
var root = global('CatchRoot'), now = Date.now();
var place = String(pause_place), still = typeof pause_still !== 'undefined';
if (root) {
  var file = String(root).replace(/Catch$/, 'Phone/day.json');
  var plan = read(shell("cat '" + file.replace(/'/g, "'\"'\"'") + "'", false, 5)), things = plan.things || [];
  var state = read(global('PauseState')), spot = read(global('Pause' + place)), shown = state.shown || {}, silent = state.silent || {};
  var current = things.filter(function (t) { return t.start <= now && now < t.end; });
  var day = new Date(now - (plan.night || 0) * 60000), today = [day.getFullYear(), day.getMonth() + 1, day.getDate()].map(function (n) { return (n < 10 ? '0' : '') + n; }).join('-');
  var asked = current.map(function (t) { return t.id + t.end; }).join();
  // Away for less than five minutes is still the same visit.
  var same = asked === shown[place] && (still || now - (spot.at || 0) < 300000);
  // Looked at again when the next thing begins, and at least every ten minutes: the plan can change meanwhile.
  var look = things.reduce(function (soonest, t) { return t.start > now ? Math.min(soonest, t.start) : soonest; }, now + 600000);
  setGlobal('Pause' + place, JSON.stringify({ at: now, look: look }));
  if (current.length && !same && !current.some(function (t) { return (t.own || []).indexOf(place) >= 0; }) && state.off !== today && !(now < silent[place])) {
    shown[place] = asked;
    setGlobal('PauseState', JSON.stringify({ off: state.off, days: state.days, shown: shown, silent: silent }));
    setGlobal('PausePlan', JSON.stringify({ place: place, day: today, things: current }));
    performTask('PAI Pause Screen', 100, '', '', '', false, false, '', false);
  }
  if (place === 'PipePipe') {
    setGlobal('PauseVisit', String(now));
    performTask('PAI Pause Watch', 100, '', '', '', false, false, '', false);
  }
}
