// What he chose on the sunset: counts it, then does it. The laptop only reads the counts.
function read(text) { try { return JSON.parse(String(text)) || {}; } catch (e) { return {}; } }
function sq(v) { return "'" + String(v).replace(/'/g, "'\"'\"'") + "'"; }
var choice = String(pause_choice), plan = read(global('PausePlan')), state = read(global('PauseState'));
var thing = (plan.things || [])[Number(pause_number)] || {};
if (choice === 'started') {
  mediaControl('pause');
  // A task that is not on the phone: away from the video, and the phone to sleep.
  if (!thing.app || !loadApp(thing.app, '', false)) { goHome(0); if (!systemLock()) flash('To lock the screen here, allow Tasker as device administrator.'); }
}
if (plan.day) {
  if (choice === 'intentional') { state.silent = state.silent || {}; state.silent[plan.place] = Math.max.apply(null, plan.things.map(function (t) { return t.end; })); }
  if (choice === 'off') state.off = plan.day;
  var days = state.days || {}, counts = (days[plan.day] = days[plan.day] || {});
  var name = plan.place + ' on the phone', site = (counts[name] = counts[name] || {});
  site[choice] = (site[choice] || 0) + 1;
  Object.keys(days).sort().slice(0, -60).forEach(function (old) { delete days[old]; });
  state.days = days;
  setGlobal('PauseState', JSON.stringify(state));
  var folder = String(global('CatchRoot')).replace(/Catch$/, 'Phone'), partial = folder + '/.pause.partial';
  if (writeFile(partial, JSON.stringify({ days: days }), false)) shell('mv ' + sq(partial) + ' ' + sq(folder + '/pause.json'), false, 10);
}
