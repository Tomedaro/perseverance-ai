// On AsuraScans only: once when the page is on the screen, and every minute while it stays there. It reads nothing of the page.
function seen() { if (document.visibilityState === 'visible') browser.runtime.sendMessage('seen'); }
document.addEventListener('visibilitychange', seen);
setInterval(seen, 60000);
seen();
