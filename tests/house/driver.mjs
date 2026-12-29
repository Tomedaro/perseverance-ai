// Drives a running Obsidian through its debugging port.
import { writeFile } from 'node:fs/promises';
export const wait = ms => new Promise(r => setTimeout(r, ms));
export async function until(test, what, ms = 15000) {
  for (const end = Date.now() + ms; Date.now() < end; await wait(100)) { const found = await test(); if (found) return found; }
  throw new Error('waited in vain: ' + what);
}
export async function connect(port) {
  const page = await until(async () => { try { return (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(p => p.type === 'page' && p.url.includes('index.html')); } catch { return null; } }, 'Obsidian', 40000);
  const socket = new WebSocket(page.webSocketDebuggerUrl); await new Promise((done, fail) => { socket.onopen = done; socket.onerror = fail; });
  const errors = [], waiting = new Map(); let id = 0;
  socket.onmessage = ({ data }) => {
    const m = JSON.parse(data);
    if (waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); }
    if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.exception?.description ?? m.params.exceptionDetails.text);
    if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') errors.push(m.params.args.map(a => a.value ?? a.description).join(' '));
  };
  const send = (method, params = {}) => new Promise((done, fail) => { waiting.set(++id, m => m.error ? fail(new Error(m.error.message)) : done(m.result)); socket.send(JSON.stringify({ id, method, params })); setTimeout(() => fail(new Error('no answer to ' + method)), 20000); });
  const run = async (f, ...args) => { const r = await send('Runtime.evaluate', { expression: `(${f})(...${JSON.stringify(args)})`, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? 'failed in the page'); return r.result.value; };
  await send('Runtime.enable');
  const mouse = (type, [x, y], more = {}) => send('Input.dispatchMouseEvent', { type, x, y, button: 'left', buttons: type === 'mouseReleased' ? 0 : 1, clickCount: 1, ...more });
  const touch = (type, at) => send('Input.dispatchTouchEvent', { type, touchPoints: at ? [{ x: at[0], y: at[1] }] : [] });
  const path = ([a, b], [c, d]) => Array.from({ length: 12 }, (_, i) => [a + (c - a) * (i + 1) / 12, b + (d - b) * (i + 1) / 12]);
  return {
    errors, send, run,
    /** The middle of the first thing with this selector, and this text if given. */
    spot: (selector, text = '') => until(() => run((s, t) => { const e = [...document.querySelectorAll(s)].find(e => (e.textContent + '|' + (e.getAttribute('aria-label') ?? '')).includes(t) && e.getClientRects().length); if (!e) return null; const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }, selector, text), `${selector} “${text}”`, 6000),
    async click(selector, text) { const at = await this.spot(selector, text); await mouse('mouseMoved', at, { button: 'none', buttons: 0 }); await mouse('mousePressed', at); await mouse('mouseReleased', at); await wait(120); },
    async drag(from, to) { await mouse('mouseMoved', from, { button: 'none', buttons: 0 }); await mouse('mousePressed', from); for (const at of path(from, to)) { await mouse('mouseMoved', at); await wait(12); } await mouse('mouseReleased', to); await wait(150); },
    async swipe(from, to) { await touch('touchStart', from); for (const at of path(from, to)) { await touch('touchMove', at); await wait(12); } await touch('touchEnd'); await wait(150); },
    async type(text) { await run(() => { const f = document.querySelector('.ph-field input'); f.focus(); f.select(); }); await send('Input.insertText', { text }); await wait(120); },
    async press(name) { for (const type of ['keyDown', 'keyUp']) await send('Input.dispatchKeyEvent', { type, key: name, code: name, windowsVirtualKeyCode: { Enter: 13, Escape: 27 }[name], ...(name === 'Enter' && type === 'keyDown' ? { text: '\r' } : {}) }); await wait(150); },
    async shot(file) { await writeFile(file, Buffer.from((await send('Page.captureScreenshot', { format: 'png' })).data, 'base64')); },
    said: () => run(() => document.querySelector('.ph-say span')?.textContent ?? ''),
    card: () => run(() => { const p = document.querySelector('.ph-pop'); return p && !p.hidden ? p.innerText : ''; }),
    trust: async function () { await until(() => run(() => !!window.app?.workspace?.layoutReady), 'the vault', 30000); await wait(600); if (await run(() => { const b = [...document.querySelectorAll('.modal button')].find(b => /^Trust/.test(b.innerText)); b?.click(); return !!b; })) await wait(1500); await run(() => { app.setting?.close?.(); document.querySelectorAll('.modal-close-button').forEach(b => b.click()); }); await wait(300); },
    close: () => socket.close(),
  };
}
