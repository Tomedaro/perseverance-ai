// The house in a real Obsidian, on a made-up vault. Started by dev/house-check.sh.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readdirSync, readFileSync, statSync, utimesSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { connect, until, wait } from './driver.mjs';

const day = back => { const d = new Date(Date.now() - back * 864e5); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };

if (process.argv[2] === 'make') {
  const at = process.argv[3], put = (path, text, days = 200) => { const file = join(at, path); mkdirSync(dirname(file), { recursive: true }); writeFileSync(file, text); const t = Date.now() / 1000 - days * 86400; utimesSync(file, t, t); };
  put('Desk/Sharpening.md', 'Fifteen degrees. ' + 'x'.repeat(60) + '\r\nWindows line\r\n', 200);
  put('Desk/Soup.md', 'Leeks', 1); put('Desk/Unsorted/Bread.md', 'Another bread', 30);
  put('Library/Kitchen/Bread.md', 'The first bread. ' + 'x'.repeat(60), 400); put('Library/Kitchen/Café crème.md', 'Milk. ' + 'x'.repeat(60), 500);
  put('Library/Garden/Roses.md', 'See [[Desk/Sharpening]] and [[Sharpening|the angle]]. ' + 'x'.repeat(60), 5); put('Library/Loose leaf.md', 'No shelf', 3);
  put('Me/CV.md', 'Me', 9); put('Workshop/Templates/Day.md', '# {{date}}', 9); put('Workshop/Files/a.png', '', 9);
  put('Perseverance/Goals.md', '# Goals\n\n## Baking\nWhy\n- [x] Rye\n- [ ] Sourdough\n\n## Garden\n\n```\n## Not a goal\n```\n\n# Around the goals\n\n## Constraints\n', 9);
  put('TaskNotes/Tasks/Rye.md', `---\nprojects: ["[[Baking]]"]\ncompletedDate: ${day(0)}\n---\n`, 0);
  put(`Days/${day(2)}.md`, 'Rain', 2);
  put('.obsidian/daily-notes.json', JSON.stringify({ folder: 'Days', format: 'YYYY-MM-DD', template: 'Workshop/Templates/Day' }));
  put('.obsidian/app.json', JSON.stringify({ alwaysUpdateLinks: true, trashOption: 'local', promptDelete: false }));
  put('.obsidian/community-plugins.json', '["perseverance-house"]');
  put('Workshop/Phone setup/Obsidian/folders.json', JSON.stringify({ app: { newFileLocation: 'folder', newFileFolderPath: 'Desk', attachmentFolderPath: 'Workshop/Files' }, 'daily-notes': { folder: 'Days', format: 'YYYY-MM-DD', template: 'Workshop/Templates/Day' }, templates: { folder: 'Workshop/Templates' } }));
  put('Workshop/Phone setup/Obsidian/plugins/perseverance-house/manifest.json', '{"version":"99.0.0"}');
  process.exit(0);
}

const { HOUSE_PORT, HOUSE_VAULT: vault, HOUSE_OUT: out } = process.env;
const files = (at = vault) => readdirSync(at, { withFileTypes: true }).flatMap(e => e.name === '.obsidian' || e.name === '.trash' ? [] : e.isDirectory() ? files(join(at, e.name)) : [join(at, e.name)]);
const digest = () => files().sort().map(f => f.slice(vault.length) + ' ' + createHash('sha256').update(readFileSync(f)).digest('hex') + ' ' + Math.round(statSync(f).mtimeMs / 1000)).join('\n');
const has = path => existsSync(join(vault, path)), text = path => readFileSync(join(vault, path), 'utf8');
const o = await connect(HOUSE_PORT);
let failed = 0;
async function check(name, work) {
  try { await work(); console.log('pass', name); } catch (error) { failed++; console.log('FAIL', name, '\n    ', error.message.split('\n').slice(0, 12).join('\n     ')); await o.shot(join(out, 'failed-' + failed + '.png')); }
  await o.press('Escape').catch(() => {}); await wait(100);
}
const house = () => o.run(() => { const v = app.workspace.getLeavesOfType('perseverance-house')[0]; app.workspace.setActiveLeaf(v, { focus: true }); });
const said = part => until(async () => (await o.said()).includes(part), `“${part}”`, 5000).catch(async e => { throw new Error(`${e.message}; it says “${await o.said()}”`); });

await o.trust();
await until(() => o.run(() => document.querySelectorAll('.ph-shelf').length > 0), 'the house at start');
await wait(500);
const before = digest();

await check('it opens by itself, with a shelf for each subject and a paper for each note on the Desk', async () => {
  assert.deepEqual(await o.run(() => [[...document.querySelectorAll('.ph-shelf')].map(e => e.getAttribute('aria-label')), [...document.querySelectorAll('.ph-paper')].map(e => e.getAttribute('aria-label')), app.workspace.getLeavesOfType('perseverance-house').length]), [['Garden, 1', 'Kitchen, 2'], ['Soup', 'Bread', 'Sharpening'], 1]);
  await o.shot(join(out, 'house.png'));
});
await check('looking around changes nothing', async () => {
  for (const [room, word] of [['Library', 'Loose leaf'], ['Me', 'CV'], ['Workshop', 'Templates'], ['Perseverance', 'Baking'], ['Days', 'written'], ['Desk', 'Soup']]) {
    await o.run(r => document.querySelector(`.ph-room[data-room="${r}"]`).click(), room); await wait(100); assert.match(await o.card(), new RegExp(word), room);
  }
  assert.equal(digest(), before);
});
await check('a folder of the Workshop opens in the file list, also when Notebook Navigator hides it', async () => {
  await o.run(() => { app.workspace.leftSplit.collapse(); app.plugins.plugins['notebook-navigator'] = { api: { navigation: { navigateToFolder: async () => true } } }; document.querySelector('.ph-room[data-room="Workshop"]').click(); }); await wait(100);
  await o.click('.ph-pop .ph-row', 'Files');
  await until(() => o.run(() => [...document.querySelectorAll('.nav-file-title')].some(e => e.getClientRects().length && e.innerText.startsWith('a'))), 'a.png in the list', 5000);
  await o.run(() => { delete app.plugins.plugins['notebook-navigator']; app.workspace.leftSplit.collapse(); });
});
await check('goals are the headings before the background, with their milestones and flames', async () => {
  await o.run(() => document.querySelector('.ph-room[data-room="Perseverance"]').click()); await wait(100);
  const card = await o.card(); assert.match(card, /Baking\s+1 of 2 reached/); assert.match(card, /Garden/); assert.doesNotMatch(card, /Constraints|Not a goal/);
  assert.deepEqual(await o.run(() => app.workspace.getLeavesOfType('perseverance-house')[0].view.house.goals.map(g => g.finished > 0)), [true, false]);
});
await check('a paper dragged to a shelf moves, links follow, and UNDO gives back the same bytes and dates', async () => {
  await o.drag(await o.spot('.ph-paper', 'Sharpening'), await o.spot('.ph-shelf', 'Garden'));
  await said('now stands in Garden'); assert(has('Library/Garden/Sharpening.md') && !has('Desk/Sharpening.md'));
  await until(() => !text('Library/Garden/Roses.md').includes('Desk/Sharpening'), 'the link'); await wait(300);
  assert.deepEqual(await o.run(() => app.metadataCache.unresolvedLinks['Library/Garden/Roses.md']), {});
  await o.click('.ph-say .ph-key', 'UNDO'); await said('back where it was'); assert(has('Desk/Sharpening.md') && !has('Library/Garden/Sharpening.md'));
  await until(async () => (await o.run(() => Object.values(app.metadataCache.resolvedLinks['Library/Garden/Roses.md']).join())) === '2', 'both links again');
  assert(text('Desk/Sharpening.md').includes('\r\nWindows line\r\n')); assert(Date.now() - statSync(join(vault, 'Desk/Sharpening.md')).mtimeMs > 190 * 864e5);
});
await check('a press is not a drag, and a paper dropped in the air stays', async () => {
  await o.click('.ph-paper', 'Soup'); assert.match(await o.card(), /Soup[\s\S]*LET GO/); await o.press('Escape');
  const at = await o.spot('.ph-paper', 'Soup'); await o.drag(at, [at[0], at[1] + 120]); assert(has('Desk/Soup.md'));
});
await check('a name that is taken is refused, and nothing changes', async () => {
  const now = digest(); await o.drag(await o.spot('.ph-paper', 'Bread'), await o.spot('.ph-shelf', 'Kitchen')); await said('already a “Bread”'); assert.equal(digest(), now);
});
await check('LET GO uses the trash of Obsidian, and UNDO brings the note back', async () => {
  const now = digest(); await o.click('.ph-paper', 'Sharpening'); await o.click('.ph-key', 'LET GO'); await said('in the trash');
  assert(!has('Desk/Sharpening.md') && existsSync(join(vault, '.trash/Sharpening.md'))); await o.click('.ph-say .ph-key', 'UNDO'); await said('is back'); assert.equal(digest(), now);
});
await check('a name lights up its shelf, without accents, and Enter opens the note', async () => {
  await o.type('cafe'); assert.match(await o.card(), /Here it is[\s\S]*Café crème[\s\S]*Kitchen/); assert.equal(await o.run(() => document.querySelector('.ph-shelf.is-lit').getAttribute('aria-label')), 'Kitchen, 2'); await o.shot(join(out, 'found.png'));
  await o.press('Enter'); await until(async () => (await o.run(() => app.workspace.getActiveFile()?.path)) === 'Library/Kitchen/Café crème.md', 'the note'); await house();
});
await check('a name nobody has starts a note on the Desk', async () => {
  await o.type('Plums: a/b?'); assert.match(await o.card(), /Nothing is called that/); await o.press('Enter'); await until(() => has('Desk/Plums a b.md'), 'the new note'); await house();
  await until(() => o.run(() => document.querySelectorAll('.ph-paper').length === 4), 'its paper');
});
await check('the cat brings one old note, once a day', async () => {
  const note = await o.run(() => app.workspace.getLeavesOfType('perseverance-house')[0].view.cat.path); assert(['Library/Kitchen/Bread.md', 'Library/Kitchen/Café crème.md', 'Desk/Sharpening.md'].includes(note));
  await o.click('.ph-cat'); assert.match(await o.card(), /The cat found this/); await o.shot(join(out, 'cat.png')); await o.click('.ph-key', 'PUT IT BACK'); await said('sleeps until tomorrow');
  assert.equal(await o.run(async () => { const v = app.workspace.getLeavesOfType('perseverance-house')[0].view; await v.refresh(); return v.cat; }), null);
  assert.deepEqual(JSON.parse(readFileSync(join(vault, '.obsidian/plugins/perseverance-house/data.json'))).brought, [note]);
});
await check('an empty day stays empty, and today is started by Obsidian', async () => {
  await o.click('.ph-day', 'nothing written'); await said('Nothing was written'); const count = files().length; await wait(200); assert.equal(files().length, count);
  await o.run(() => document.querySelector('.ph-day.is-today').click()); await until(() => has(`Days/${day(0)}.md`), 'the note of today'); await wait(400); assert.equal(await o.run(() => app.workspace.getLeavesOfType('perseverance-house').length), 1, 'the house is still open'); await house();
});
await check('a new folder in the Library is a new shelf', async () => {
  await o.run(async () => { await app.vault.createFolder('Library/Attic'); }); await until(() => o.run(() => document.querySelectorAll('.ph-shelf').length === 3), 'the third shelf');
});
await check('thirty subjects still fit under the roof', async () => {
  for (let i = 0; i < 27; i++) mkdirSync(join(vault, `Library/Subject ${i}`));
  await until(() => o.run(() => document.querySelectorAll('.ph-shelf').length === 30), 'thirty shelves', 8000);
  const bad = await o.run(() => { const b = [...document.querySelectorAll('.ph-shelf')].map(e => e.getBoundingClientRect()), s = document.querySelector('.ph-scene').getBoundingClientRect(), z = s.width / 256; return b.filter((r, i) => r.width < 3 * z || Math.max(Math.abs(r.left - s.left - 128 * z), Math.abs(r.right - s.left - 128 * z)) > (r.top - s.top - 22 * z) * 1.5 + 2 || b.some((q, j) => j > i && r.left < q.right - 1 && q.left < r.right - 1 && r.top < q.bottom - 1 && q.top < r.bottom - 1)).length; });
  await o.shot(join(out, 'thirty.png')); assert.equal(bad, 0);
});
await check('on a phone: everything fits its width, and a finger can carry a paper', async () => {
  await o.send('Emulation.setDeviceMetricsOverride', { width: 412, height: 860, deviceScaleFactor: 2.6, mobile: true }); await o.send('Emulation.setTouchEmulationEnabled', { enabled: true });
  await o.run(() => { app.workspace.leftSplit.collapse(); app.workspace.rightSplit.collapse(); document.querySelector('.workspace-ribbon.mod-left')?.remove(); }); await wait(600); await o.shot(join(out, 'phone.png'));
  assert.deepEqual(await o.run(() => { const e = document.querySelector('.ph'); return [e.classList.contains('is-narrow'), e.scrollWidth <= e.clientWidth + 1]; }), [true, true]);
  await o.swipe(await o.spot('.ph-paper', 'Soup'), await o.spot('.ph-shelf', 'Garden')); await said('now stands in Garden'); assert(has('Library/Garden/Soup.md'));
  await o.click('.ph-paper', 'Plums'); await wait(200); await o.shot(join(out, 'phone-paper.png')); assert(await o.run(() => [...document.querySelectorAll('.ph-pop .ph-key')].every(b => b.getBoundingClientRect().height >= 43)));
  await o.send('Emulation.clearDeviceMetricsOverride'); await o.send('Emulation.setTouchEmulationEnabled', { enabled: false });
});
await check('the phone can take the folders and a newer house from the laptop', async () => {
  assert.deepEqual(await o.run(async () => { const p = app.plugins.plugins['perseverance-house']; for (const id of ['daily-notes']) app.internalPlugins.getPluginById(id).instance.options.folder = 'Old'; await p.takeFolders(); return [await p.newer(), app.vault.getConfig('newFileFolderPath'), app.internalPlugins.getPluginById('daily-notes').instance.options.folder, app.internalPlugins.getPluginById('templates').instance.options.folder]; }), ['99.0.0', 'Desk', 'Days', 'Workshop/Templates']);
});
await check('Obsidian reported no error', async () => assert.deepEqual(o.errors.filter(e => /perseverance|\bph-|house/i.test(e)), []));

o.close();
console.log(failed ? `${failed} FAILED (pictures in ${out})` : `The house: PASS (pictures in ${out})`);
process.exit(failed ? 1 : 0);
