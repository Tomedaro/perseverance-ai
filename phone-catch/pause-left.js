// Runs when PipePipe goes away: until when this visit lasted. Its watch ends.
setGlobal('PausePipePipe', JSON.stringify({ at: Date.now() }));
setGlobal('PauseVisit', 'none');
