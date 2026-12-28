// To Tasker on this phone. The request carries no address of a page. Without Tasker nothing happens.
browser.runtime.onMessage.addListener(function () { fetch('http://127.0.0.1:38417/pause/asurascans', { cache: 'no-store' }).catch(function () {}); });
