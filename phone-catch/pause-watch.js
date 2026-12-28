// Every half minute while PipePipe stays in front: has a planned time begun? pause_visit was copied from PauseVisit when this
// watch began. A newer visit has its own watch, and this one ends.
function read(text) { try { return JSON.parse(String(text)) || {}; } catch (e) { return {}; } }
if (String(pause_visit) === String(global('PauseVisit'))) {
  var due = Date.now() >= read(global('PausePipePipe')).look && String(global('SCREEN')) !== 'off';
  performTask(due ? 'PAI Pause Still' : 'PAI Pause Watch', 100, '', '', '', false, false, '', false);
}
