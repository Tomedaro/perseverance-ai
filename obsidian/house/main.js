// The vault as a house at night (docs/features/house.md, ADR 0022). No build step: Obsidian loads this file as it is.
// It writes only on a press: a note moves to another room, goes to the trash, or is started. Each can be undone.
'use strict';
const { ItemView, Keymap, Notice, Platform, Plugin, PluginSettingTab, Setting, TFile, TFolder, debounce, normalizePath } = require('obsidian');

const VIEW = 'perseverance-house';
const DEFAULTS = {
  openAtStart: true, cat: true, // the cat brings one old note a day
  rooms: { desk: 'Desk', library: 'Library', me: 'Me', workshop: 'Workshop' }, goals: 'Perseverance/Goals.md',
  setup: 'Workshop/Phone setup/Obsidian', // what the laptop puts there for the phone
  brought: [], catDay: '', // notes the cat brought lately, and the day it was last answered
};
const SHOWN = new Set(['md', 'canvas', 'pdf', 'base']);
const OLD_DAYS = 90, BROUGHT_KEPT = 90, LISTED = 9, NIGHTS = 14;
const DAY = 86400000;

// --- The picture: 256 x 208 cells, each a few pixels wide. Brightness 0 to 8, dithered between eight ambers ---
const W = 256, H = 208;
const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];
const AMBER = ['#0c0a04', '#181005', '#291806', '#432609', '#6b3c0c', '#a05a10', '#d9821a', '#ffb000', '#ffdc8a']
  .map(c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16)));
const SELF = 7.9; // from here on a thing shines by itself
const ROOF = [128, 22, 84], LEFT = 36, RIGHT = 221, FLOOR1 = 84, FLOOR2 = 136, FLOOR3 = 180, WALL = 104, GROUND = 138;
const ROOMS = { Library: [62, 26, 132, 57], Me: [38, 87, 65, 48], Desk: [107, 87, 112, 48], Perseverance: [38, 139, 65, 40], Workshop: [107, 139, 112, 40], Days: [8, 3, 236, 17] };
const LABELS = { Library: [197, 58], Me: [34, 100, 'right'], Desk: [224, 100], Perseverance: [41, 140], Workshop: [183, 140], Days: [12, 27] };
const LIGHTS = [[128, 36, 26, 1.6], [150, 98, 60, 3.6], [54, 170, 46, 3.4], [140, 150, 44, 1.2], [60, 104, 34, 1.4]]; // x, y, reach, strength
const FIRE = [54, 154, 26, 25];
const CAT = { sits: [208, 124, 12, 12], sleeps: [84, 172, 16, 8] };
const FURNITURE = [
  [36, 84, 186, 2, 5], [36, 136, 186, 2, 5], [36, 180, 186, 3, 5], [36, 84, 2, 98, 5], [220, 84, 2, 98, 5], [104, 84, 2, 96, 5],
  [178, 24, 10, 32, .8], [178, 24, 1, 30, 5], [187, 24, 1, 36, 5], [176, 22, 14, 2, 5],
  [126, 117, 74, 2.4, 7], [130, 119, 3, 17, 5.5], [193, 119, 3, 17, 5.5], [137, 103, 2, 14, 6], [131, 98, 14, 4, 8],
  [44, 92, 16, 32, 6], [45, 93, 14, 30, 1], [48, 96, 1, 12, 4], [90, 124, 9, 12, 5], [91, 114, 2, 10, 6.6], [95, 111, 2, 13, 7], [88, 117, 2, 6, 6.4], [98, 116, 2, 7, 6.4], [64, 128, 20, 8, 3.4], [64, 124, 3, 12, 4.4],
  [50, 150, 32, 2.4, 6], [52, 152, 4, 28, 5], [76, 152, 4, 28, 5], [56, 152, 20, 28, .3], [57, 177, 18, 2, 4],
  [114, 162, 66, 2.4, 5.4], [118, 164, 3, 16, 4], [173, 164, 3, 16, 4], [126, 145, 10, 3, 6], [130, 148, 2, 11, 5], [146, 145, 2, 13, 5], [143, 145, 8, 2, 6], [160, 146, 12, 2, 5],
  [194, 156, 20, 24, 3], [195, 157, 18, 10, 1], [195, 169, 18, 10, 1], [203, 161, 3, 1, 7], [203, 173, 3, 1, 7],
];
const CATS = {
  sits: ['.#.....#....', '.##...##....', '.#######....', '.#o##o##....', '.#######....', '..#####.....', '..######....', '..#######..#', '..########.#', '..########.#', '..##.####.##', '..##..####..'],
  sleeps: ['................', '..#.#...........', '..###..#####....', '.######.######..', '.##############.', '.##############.', '..#############.', '....########....'],
};
// Greek letters drawn as pictures: praxis, theoria, techne, chronos, psyche, karteria.
const SIGNS = {
  Desk: `...oo..........
..oooo.........
...##......+++.
...#......+++++
####.#.....+++.
###############
###############
..##.......##..
..##.......##..
..##.......##..
..##.......##..
..##.......##..
..##.......##..
..##.......##..
.####.....####.`,
  Library: `....#######....
..###.....###..
.##.........##.
.#...........#.
##...+++++...##
#...++ooo++...#
#..++ooooo++..#
#.###ooooo###.#
#..++ooooo++..#
#...++ooo++...#
##...+++++...##
.#...........#.
.##.........##.
..###.....###..
....#######....`,
  Workshop: `.############..
##############+
##############+
.############..
......###......
......+#+......
......+#+......
......+#+......
......+#+......
......+#+......
......+#+......
......+#+......
......+#+......
......###......
......###......`,
  Days: `###############
.#...........#.
.##ooooooooo##.
..##ooooooo##..
...##ooooo##...
....##ooo##....
.....##o##.....
......#o#......
.....##o##.....
....##.o.##....
...##..o..##...
..##..ooo..##..
.##.ooooooo.##.
.#ooooooooooo#.
###############`,
  Me: `.oo....o....oo.
oooo..ooo..oooo
.##...ooo...##.
.##....#....##.
.##....#....##.
.##....#....##.
.###...#...###.
..###..#..###..
...#########...
....#######....
.......#.......
.......#.......
....+++++++....
....+++++++....
.....+++++.....`,
  Perseverance: `..o............
.ooo........##.
.ooo.......##..
..#.......##...
..##.....##....
..##....##.....
..##...##......
..##.###.......
..#####........
..##.###.......
..##...##......
..##....##.....
..##.....##....
..##......##...
.####.....####.`
};

const seed = text => {
  let h = 2166136261;
  for (const c of text) h = Math.imul(h ^ c.codePointAt(0), 16777619);
  h ^= h >>> 13; h = Math.imul(h, 1274126177);
  return ((h ^ h >>> 16) >>> 0) / 2 ** 32;
};
const fold = text => text.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase();
const clean = text => text.replace(/[\\/:*?"<>|#^[\]\u0000-\u001f]/g, ' ').replace(/\s+/g, ' ').trim().replace(/^\.+/, '').slice(0, 120).trim();
const localDay = (at = Date.now()) => window.moment(at).format('YYYY-MM-DD');
function ago(at) {
  const days = (Date.now() - at) / DAY;
  if (days < 1) return 'today';
  if (days < 2) return 'yesterday';
  if (days < 45) return Math.round(days) + ' days';
  if (days < 690) return Math.round(days / 30.4) + ' months';
  return (days / 365).toFixed(1).replace(/\.0$/, '') + ' years';
}

function make(tag, props = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === 'class') el.className = value;
    else if (key === 'style') el.style.cssText = value;
    else if (key.startsWith('aria-')) el.setAttribute(key, value);
    else el[key] = value;
  }
  el.append(...kids.flat(9).filter(kid => kid != null && kid !== false));
  return el;
}
const div = (name, ...kids) => make('div', { class: name }, ...kids);
const key = (label, onclick, name = '') => make('button', { class: 'ph-key ' + name, onclick }, label);
const cells = ([x, y, w, h]) => [['left', x], ['top', y], ['width', w], ['height', h]].filter(p => p[1] != null).map(([k, v]) => `${k}:calc(var(--z)*${v})`).join(';');

const NS = 'http://www.w3.org/2000/svg';
function sign(name) {
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', '0 0 15 15'); svg.setAttribute('aria-hidden', 'true');
  SIGNS[name].split('\n').forEach((row, y) => [...row].forEach((c, x) => {
    if (c === '.') return;
    const cell = document.createElementNS(NS, 'rect');
    for (const [k, v] of Object.entries({ x, y, width: 1.02, height: 1.02, fill: { '#': '#ffb000', '+': '#b8691a', o: '#ffdc8a' }[c], 'shape-rendering': 'crispEdges' })) cell.setAttribute(k, v);
    svg.append(cell);
  }));
  return svg;
}

/** Shelves for any number of subjects: the row under the ridge is shorter; a third row comes when two are too narrow. */
function shelves(count) {
  const rows = count <= 3 ? [count] : count <= 14 ? [Math.floor(count * .42), count - Math.floor(count * .42)] : [Math.floor(count * .24), Math.floor(count * .33), count - Math.floor(count * .24) - Math.floor(count * .33)];
  const bottoms = rows.length === 1 ? [80] : rows.length === 2 ? [61, 80] : [52, 66, 80], tall = rows.length === 3 ? 10 : 14;
  return rows.flatMap((n, r) => {
    const wide = (bottoms[r] - tall - ROOF[1]) * 3 - 8, each = Math.min(24, wide / n), from = ROOF[0] - each * n / 2;
    return Array.from({ length: n }, (_, i) => [from + i * each + 1, bottoms[r] - tall, each - 3, tall]);
  });
}

// --- What is in the vault -------------------------------------------------------------------------------------------

class Vault {
  constructor(plugin) { this.app = plugin.app; this.plugin = plugin; }
  get set() { return this.plugin.settings; }

  inside(path) {
    const out = [], root = this.app.vault.getAbstractFileByPath(normalizePath(path));
    const walk = folder => folder.children.forEach(child => child instanceof TFolder ? walk(child) : SHOWN.has(child.extension) && out.push(child));
    if (root instanceof TFolder) walk(root);
    return out.sort((a, b) => b.stat.mtime - a.stat.mtime);
  }

  folders(path) {
    const root = this.app.vault.getAbstractFileByPath(normalizePath(path));
    return root instanceof TFolder ? root.children.filter(c => c instanceof TFolder).sort((a, b) => a.name.localeCompare(b.name)) : [];
  }

  /** Where Obsidian itself keeps daily notes. */
  daily() {
    const options = this.app.internalPlugins.getPluginById('daily-notes')?.instance?.options ?? {};
    return { folder: (options.folder || '').replace(/^\/|\/$/g, ''), format: options.format || 'YYYY-MM-DD' };
  }

  day(back) {
    const { folder, format } = this.daily(), when = window.moment().subtract(back, 'days');
    const path = normalizePath((folder ? folder + '/' : '') + when.format(format) + '.md');
    return { when, path, file: this.app.vault.getAbstractFileByPath(path), today: back === 0 };
  }

  /** Goals as the panel reads them: "##" headings up to the second "#" heading, with their "- [ ]" milestones. */
  async goals() {
    const file = this.app.vault.getAbstractFileByPath(this.set.goals);
    if (!(file instanceof TFile)) return [];
    const found = []; let titles = 0, code = false;
    for (const line of (await this.app.vault.cachedRead(file)).split(/\r?\n/)) {
      if (/^\s*(```|~~~)/.test(line)) code = !code;
      if (code) continue;
      if (/^#\s/.test(line) && ++titles > 1) break;
      const head = /^##\s+(.+?)\s*#*$/.exec(line), step = /^\s{0,3}[-*+]\s+\[([ xX])\]\s+(.+)$/.exec(line);
      if (head) found.push({ name: head[1], steps: [], finished: 0 });
      else if (step && found.length) found[found.length - 1].steps.push({ text: step[2], done: step[1] !== ' ' });
    }
    // A flame is high when a task of the project with the goal's name was finished lately.
    for (const note of this.app.vault.getMarkdownFiles()) {
      const front = this.app.metadataCache.getFileCache(note)?.frontmatter;
      if (!front?.completedDate) continue;
      const names = [front.projects ?? []].flat().map(p => fold(String(p).replace(/^\[\[|\]\]$/g, '').split('|')[0].split('/').pop()));
      for (const goal of found) if (names.includes(fold(goal.name))) goal.finished = Math.max(goal.finished, window.moment(front.completedDate).valueOf() || 0);
    }
    return found;
  }

  async read() {
    const { rooms } = this.set;
    return {
      desk: this.inside(rooms.desk),
      library: this.folders(rooms.library).map(f => ({ name: f.name, path: f.path, files: this.inside(f.path) })),
      loose: this.inside(rooms.library).filter(f => f.parent.path === normalizePath(rooms.library)),
      me: this.inside(rooms.me),
      workshop: this.folders(rooms.workshop).map(f => ({ name: f.name, path: f.path, count: f.children.length })),
      days: Array.from({ length: NIGHTS }, (_, i) => this.day(NIGHTS - 1 - i)),
      goals: await this.goals(),
    };
  }

  /** The note the cat brings today: long untouched, not brought lately, and the same all day. */
  found(house) {
    if (!this.set.cat || this.set.catDay === localDay()) return null;
    const lately = new Set(this.set.brought), day = localDay();
    const old = [...house.library.flatMap(s => s.files), ...house.desk].filter(f => f.extension === 'md' && f.stat.size > 40 && Date.now() - f.stat.mtime > OLD_DAYS * DAY && !lately.has(f.path));
    return old.reduce((best, f) => !best || seed(day + f.path) < seed(day + best.path) ? f : best, null);
  }

  async catAnswered(path) {
    Object.assign(this.set, { catDay: localDay(), brought: [...this.set.brought, path].slice(-BROUGHT_KEPT) });
    await this.plugin.saveData(this.set);
  }

  /** Obsidian moves it, so links stay right. Returns how to undo it. */
  async move(file, folder) {
    const from = file.path, to = normalizePath(`${folder}/${file.name}`);
    if (from === to) return null;
    if (this.app.vault.getAbstractFileByPath(to)) throw new Error(`There is already a “${file.basename}” there.`);
    await this.app.fileManager.renameFile(file, to);
    return async () => {
      const now = this.app.vault.getAbstractFileByPath(to);
      if (!now || this.app.vault.getAbstractFileByPath(from)) throw new Error('It has been moved since, so I left it alone.');
      await this.app.fileManager.renameFile(now, from);
    };
  }

  /** To the trash the user chose in Obsidian. Undo writes the same bytes and dates back. */
  async letGo(file) {
    const { path } = file, { ctime, mtime } = file.stat, bytes = await this.app.vault.readBinary(file);
    await this.app.fileManager.trashFile(file);
    return async () => {
      if (this.app.vault.getAbstractFileByPath(path)) throw new Error('There is another note with that name now.');
      await this.app.vault.createBinary(path, bytes, { ctime, mtime });
    };
  }

  async start(name) {
    const folder = normalizePath(this.set.rooms.desk), path = `${folder}/${clean(name)}.md`;
    if (!clean(name)) throw new Error('A note needs a name.');
    if (!this.app.vault.getAbstractFileByPath(folder)) await this.app.vault.createFolder(folder);
    return this.app.vault.getAbstractFileByPath(path) ?? this.app.vault.create(path, '');
  }
}

// --- The house ------------------------------------------------------------------------------------------------------

class HouseView extends ItemView {
  constructor(leaf, plugin) {
    super(leaf);
    Object.assign(this, { plugin, vault: plugin.vault, icon: 'house', navigation: true, house: null, word: '', entered: null, held: null, near: null, told: '', undo: null, tick: 0, busy: false });
  }
  getViewType() { return VIEW; }
  getDisplayText() { return 'The house'; }

  async onOpen() {
    const root = this.contentEl;
    root.empty(); root.addClass('ph');
    this.picture = make('canvas', { width: W, height: H });
    this.things = div('ph-things'); this.pop = div('ph-pop'); this.pop.hidden = true;
    this.field = make('input', { type: 'text', placeholder: 'Where is …? Its room lights up', autocomplete: 'off', spellcheck: false, 'aria-label': 'Find a note, or start one' });
    this.say = make('span', { 'aria-live': 'polite' }); this.back = key('UNDO', () => this.takeBack()); this.back.hidden = true;
    this.scene = div('ph-scene', this.picture, this.things);
    root.append(div('ph-home', this.scene, this.pop, div('ph-foot', div('ph-field', this.field), div('ph-say', this.say, this.back))));
    this.field.oninput = () => { this.word = this.field.value.trim(); this.entered = this.held = null; this.tell(''); this.draw(); };
    this.field.onkeydown = e => { if (e.key === 'Enter' && !e.isComposing) { const hits = this.hits(); if (hits.length) this.show(hits[0].file, e); else if (this.word) this.begin(this.word, e); } };
    this.registerDomEvent(root, 'keydown', e => { if (e.key === 'Escape') this.closeAll(); });
    this.sizes = new ResizeObserver(() => this.fit()); this.sizes.observe(root);
    const later = debounce(() => this.refresh(), 350, true);
    for (const name of ['create', 'delete', 'rename', 'modify']) this.registerEvent(this.app.vault.on(name, later));
    this.registerEvent(this.app.metadataCache.on('resolved', later));
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)');
    this.registerInterval(window.setInterval(() => { if (!calm.matches && this.house && root.isShown()) { this.tick++; this.fire(); } }, 180));
    this.registerInterval(window.setInterval(() => { if (this.day !== localDay()) this.refresh(); }, 60000));
    this.fit(); await this.refresh();
  }
  async onClose() { this.sizes?.disconnect(); this.ghost?.remove(); }

  /** Whole screen pixels for each cell, or the dithering turns to stripes. */
  fit() {
    const { clientWidth: w, clientHeight: h } = this.contentEl; if (!w) return;
    const narrow = w < 720, dots = window.devicePixelRatio || 1, room = Math.min(w / W, narrow ? 9 : (h - 104) / H);
    this.contentEl.toggleClass('is-narrow', narrow);
    this.field.placeholder = narrow ? 'Where is …?' : 'Where is …? Its room lights up';
    this.contentEl.style.setProperty('--z', Math.max(1, Math.floor(room * dots)) / dots + 'px');
    this.contentEl.style.setProperty('--ph-label', Math.max(12, Math.min(30, room * 7.2)) + 'px');
    this.contentEl.style.setProperty('--ph-size', narrow ? '15px' : Math.max(13, Math.min(20, room * 4.6)) + 'px');
  }

  async refresh() {
    const turn = this.turn = (this.turn ?? 0) + 1, house = await this.vault.read();
    if (turn !== this.turn) return;
    this.day = localDay(); this.house = house; this.cat = this.vault.found(house);
    if (this.held && !this.app.vault.getAbstractFileByPath(this.held.path)) this.held = null;
    if (!this.drag) this.draw();
  }

  tell(text, undo = null) { this.told = text; this.undo = undo; this.say.textContent = text || this.hint(); this.back.hidden = !undo; }
  hint() { return this.near ? { Desk: 'What you are working on now', Library: 'What you may want to look at again', Me: 'CV, plans, and who you want to be', Days: 'One note for each day', Perseverance: 'Your goals', Workshop: 'Templates, pictures, drawings' }[this.near] : 'Drag a paper from the Desk to a shelf, press anything, or type a name.'; }
  closeAll() { this.entered = this.held = null; this.word = this.field.value = ''; this.tell(''); this.draw(); }

  /** One change at a time; what went wrong is said, never guessed. */
  async act(work, said, again) {
    if (this.busy) return;
    this.busy = true;
    try {
      const undo = await work();
      this.tell(said, undo ? () => this.act(async () => { await undo(); }, again) : null);
    } catch (error) { this.tell(error instanceof Error ? error.message : 'That did not work. Nothing was changed.'); }
    this.busy = false; this.held = null; await this.refresh();
  }
  takeBack() { this.undo?.(); }

  place(file, folder, name) { return this.act(() => this.vault.move(file, folder), `“${file.basename}” now stands in ${name}.`, `“${file.basename}” is back where it was.`); }
  letGo(file) { return this.act(() => this.vault.letGo(file), `“${file.basename}” is in the trash.`, `“${file.basename}” is back.`); }

  async show(file, event, heading = '') {
    const leaf = this.app.workspace.getLeaf(Platform.isMobile ? false : Keymap.isModEvent(event) || 'tab');
    await leaf.openFile(file, heading ? { eState: { subpath: '#' + heading } } : undefined);
  }
  async begin(name, event) { try { const file = await this.vault.start(name); this.closeAll(); await this.show(file, event); } catch (error) { this.tell(error.message); } }

  /** The house is for arriving and tidying; for a long list there is the file list. `plain`: Obsidian's own. Notebook
      Navigator may hide the working folders, and answers all the same that it went there. */
  inList(path, plain = false) {
    const folder = this.app.vault.getAbstractFileByPath(normalizePath(path)); if (!folder) return;
    const navigator = this.app.plugins.plugins['notebook-navigator']?.api?.navigation, files = this.app.internalPlugins.getEnabledPluginById?.('file-explorer');
    if (navigator && !(plain && files)) { navigator.navigateToFolder(folder); return; } // not awaited: it answers only once its list is on the screen
    if (!files) { this.tell('Switch on “Files” in the core plugins to see this folder.'); return; }
    files.revealInFolder(folder);
    this.app.workspace.getLeavesOfType('file-explorer')[0]?.view.fileItems?.[folder.path]?.setCollapsed?.(false); // revealed is not yet open
  }

  hits() {
    if (this.word.length < 2 || !this.house) return [];
    const words = fold(this.word).split(/\s+/), fits = f => { const name = fold(f.basename); return words.every(w => name.includes(w)); }, { house } = this;
    const from = (files, room, shelf = '') => files.filter(fits).map(file => ({ file, room, shelf }));
    const days = /\d/.test(this.word) ? from(this.vault.inside(this.vault.daily().folder || '/').filter(f => f.path.startsWith(this.vault.daily().folder)), 'Days') : [];
    return [...from(house.desk, 'Desk'), ...house.library.flatMap(s => from(s.files, 'Library', s.name)), ...from(house.loose, 'Library'), ...from(house.me, 'Me'), ...days];
  }

  // --- Drawing ---

  draw() {
    if (!this.house) return;
    const { house } = this; this.places = shelves(house.library.length); this.lit = this.hits();
    this.paint(); this.furnish(); this.panel(); this.say.textContent = this.told || this.hint();
  }

  /** Every cell's own brightness: walls, furniture, books. -1 is air. */
  solid() {
    const map = new Float32Array(W * H).fill(-1), { house } = this;
    const put = (x, y, w, h, v) => { for (let b = Math.max(0, Math.round(y)); b < Math.min(H, Math.round(y + h)); b++) for (let a = Math.max(0, Math.round(x)); a < Math.min(W, Math.round(x + w)); a++) map[b * W + a] = v; };
    for (let k = 0; k < 62; k++) { put(128 - k * 1.5 - 2, 22 + k, 4, 1, 5); put(128 + k * 1.5 - 1, 22 + k, 4, 1, 5); }
    FURNITURE.forEach(piece => put(...piece));
    put(200, 122, 6, 2, 4); put(200, 124, 2, 12, 4); put(205, 112, 1, 24, 4); // the chair
    // A book for each note: high and bright when touched lately, brightest when it is what he is looking for.
    const wanted = new Set(this.lit.map(hit => hit.file.path));
    house.library.forEach((shelf, i) => {
      const [x, y, w, h] = this.places[i], step = Math.max(1, Math.min(2.4, (w - 1) / Math.max(1, shelf.files.length)));
      put(x - 1, y + h, w + 2, 1.6, 5);
      shelf.files.slice(0, Math.floor((w - 1) / step)).forEach((file, n) => {
        const tall = h * (.55 + seed(file.path) * .42), fresh = Date.now() - file.stat.mtime < 45 * DAY;
        put(x + n * step, y + h - tall, Math.max(1, step - .4), tall, wanted.has(file.path) ? 8 : fresh ? 7.4 : 3.6 + seed(file.name) * 2.2);
      });
    });
    const [pose, [cx, cy]] = this.cat ? ['sits', CAT.sits] : ['sleeps', CAT.sleeps];
    if (this.vault.set.cat) CATS[pose].forEach((row, b) => [...row].forEach((c, a) => c !== '.' && put(cx + a, cy + b, 1, 1, c === 'o' ? 8 : pose === 'sits' ? 5.6 : 4.6)));
    // The moon as it is tonight.
    const phase = ((Date.now() / DAY - 10962.76) / 29.530588 % 1 + 1) % 1;
    for (let b = -5; b <= 5; b++) for (let a = -5; a <= 5; a++) if (a * a + b * b < 27) {
      const edge = Math.sqrt(27 - b * b) * Math.cos(phase * 2 * Math.PI);
      put(232 + a, 34 + b, 1, 1, (phase < .5 ? a > edge : a < -edge) ? 8 : 1.3);
    }
    return map;
  }

  paint() {
    this.map = this.solid();
    this.glow = new Set(this.lit.map(hit => hit.room));
    this.region(0, 0, W, H); this.fire();
  }

  region(x0, y0, w, h, flames = []) {
    const pen = this.picture.getContext('2d'), image = pen.createImageData(w, h), hour = new Date().getHours() + new Date().getMinutes() / 60;
    const dusk = Math.max(0, 1 - Math.min(Math.abs(hour - 7.5), Math.abs(hour - 18)) / 2.5), light = hour > 7.5 && hour < 18 ? 1 : dusk; // how light it is outside
    const glows = [...this.glow, this.near, this.entered?.room].filter(Boolean).map(name => [ROOMS[name], this.glow.has(name) ? 1.4 : .8]);
    for (let y = y0; y < y0 + h; y++) for (let x = x0; x < x0 + w; x++) {
      let own = this.map[y * W + x], v;
      for (const [a, b, c, d, f] of flames) if (x >= a && x < a + c && y >= b && y < b + d) own = f;
      const indoors = y >= ROOF[1] && y < ROOF[2] && Math.abs(x - ROOF[0]) < (y - ROOF[1]) * 1.5 || x > LEFT && x < RIGHT && y >= FLOOR1 && y < FLOOR3;
      if (indoors) {
        let lamp = 0;
        for (const [a, b, reach, power] of LIGHTS) lamp += power * Math.max(0, 1 - Math.hypot(x - a, (y - b) * 1.1) / reach);
        for (const [[a, b, c, d], power] of glows) if (x >= a && x < a + c && y >= b && y < b + d) lamp += power;
        v = own >= SELF ? own : own >= 0 ? Math.min(8, own * (.72 + Math.min(lamp, 3) * .13)) : .6 + lamp;
      } else if (own >= 0) v = own;
      else if (y > GROUND) v = seed(x + 'g' + y) > .93 ? 2.2 : .7;
      else v = (seed(x * 3 + '.' + y * 7) > .9965 ? (3.4 + seed(y + 't' + x) * 3) * (1 - light * .8) : .1) + Math.max(0, (y - 60) / 140) * (1 + light * 3) + light * .5;
      const low = Math.floor(v), shade = AMBER[Math.max(0, Math.min(8, low + (v - low > (BAYER[(y & 3) * 4 + (x & 3)] + .5) / 16 ? 1 : 0)))];
      image.data.set([...shade, 255], ((y - y0) * w + x - x0) * 4);
    }
    pen.putImageData(image, x0, y0);
  }

  /** A flame for each goal; embers when nothing was finished lately. Only this corner is drawn again. */
  fire() {
    const { goals } = this.house, step = Math.min(6, 18 / Math.max(1, goals.length)), flames = goals.flatMap((goal, i) => {
      const days = (Date.now() - goal.finished) / DAY, heat = days < 2 ? 3 : days < 9 ? 2 : 1, x = 58 + i * step, tall = 2 + heat * 3.4 + Math.sin(this.tick * .9 + i * 2) * 1.1;
      return [[x - 1, 177 - tall * .5, 5, tall * .5, heat > 1 ? 7 : 5], [x, 177 - tall, 3, tall, heat > 1 ? 8 : 6.2]];
    });
    this.region(...FIRE, flames);
  }

  // --- What can be pressed ---

  furnish() {
    const { house } = this, onto = shelf => this.lit.some(hit => hit.shelf === shelf.name);
    const enter = room => ({ onclick: () => this.enter({ room }), onmouseenter: () => this.approach(room), onmouseleave: () => this.approach(null) });
    const rooms = Object.entries(ROOMS).map(([name, box]) => { const el = make('button', { class: 'ph-room', style: cells(box), 'aria-label': name, ...enter(name) }); el.dataset.room = name; return el; });
    const labels = Object.entries(LABELS).map(([name, [x, y, side]]) => make('div', { class: 'ph-label', style: side ? `right:calc(var(--z)*${W - x});top:calc(var(--z)*${y})` : cells([x, y]) }, sign(name), make('b', {}, name)));
    this.shelfEls = house.library.map((shelf, i) => {
      const el = make('button', { class: 'ph-shelf' + (onto(shelf) ? ' is-lit' : '') + (this.entered?.shelf === shelf.name ? ' is-on' : ''), style: cells(this.places[i]), 'aria-label': `${shelf.name}, ${shelf.files.length}`, onclick: () => this.enter({ room: 'Library', shelf: shelf.name }) }, make('span', {}, shelf.name, make('small', {}, ' ' + shelf.files.length)));
      el.folder = shelf.path; el.title2 = shelf.name; this.accept(el); return el;
    });
    const n = house.desk.length, each = Math.min(9, 54 / Math.max(1, n));
    const papers = house.desk.slice(0, 40).map((file, i) => {
      const old = Math.min(1, (Date.now() - file.stat.mtime) / DAY / 270);
      const el = make('button', { class: 'ph-paper' + (this.lit.some(h => h.file === file) ? ' is-lit' : '') + (this.held === file ? ' is-on' : ''), style: cells([143 + i * each, 108 + i % 2, Math.max(1.4, each - .6), 9]) + `;--old:${old.toFixed(2)}`, 'aria-label': file.basename, onclick: () => { if (!this.dragged) { this.entered = null; this.held = file; this.tell(''); this.draw(); } } }, make('i'), make('span', {}, `${file.basename} · ${ago(file.stat.mtime)}`));
      this.carry(el, file); return el;
    });
    const days = house.days.map((day, i) => make('button', { class: 'ph-day' + (day.file ? ' is-written' : '') + (day.today ? ' is-today' : ''), style: cells([16 + i * 17, 16 - Math.sin(i / (NIGHTS - 1) * Math.PI) * 9]), 'aria-label': day.when.format('dddd D MMMM') + (day.file ? '' : ', nothing written'), title: day.when.format('dddd D MMMM'), onclick: e => this.toDay(day, e) }, make('i')));
    const cat = this.vault.set.cat && make('button', { class: 'ph-cat' + (this.cat ? ' has-note' : ''), style: cells(this.cat ? CAT.sits : CAT.sleeps), 'aria-label': this.cat ? 'The cat has found something' : 'The cat is asleep', onclick: () => { if (this.cat) this.enter({ room: 'Desk', cat: true }); else this.tell('It sleeps by the fire until tomorrow.'); } }, this.cat && make('span', {}, 'The cat has found something'));
    this.things.replaceChildren(...rooms, ...labels, ...this.shelfEls, ...days, ...papers, ...[cat].filter(Boolean));
    this.accept(rooms.find(el => el.dataset.room === 'Me'), this.vault.set.rooms.me, 'Me');
    this.accept(rooms.find(el => el.dataset.room === 'Desk'), this.vault.set.rooms.desk, 'the Desk');
  }

  approach(room) { if (this.near === room || this.drag) return; this.near = room; this.region(0, 0, W, H); this.fire(); if (!this.told) this.say.textContent = this.hint(); }
  enter(what) { const same = JSON.stringify(this.entered) === JSON.stringify(what); this.entered = same ? null : what; this.held = null; this.word = this.field.value = ''; this.tell(''); this.draw(); }

  toDay(day, event) {
    if (day.file) this.show(day.file, event);
    else if (day.today) { // Obsidian starts it, from his template, in the tab in front: that must not be the house
      if (!Platform.isMobile) this.app.workspace.setActiveLeaf(this.app.workspace.getLeaf('tab'), { focus: true });
      this.app.commands.executeCommandById('daily-notes');
    }
    else this.tell(`Nothing was written on ${day.when.format('dddd D MMMM')}.`);
  }

  /** Carry a paper with mouse or finger. A press without moving is a press. */
  carry(el, file) {
    el.onpointerdown = down => {
      if (down.button || this.busy) return;
      this.dragged = false;
      const at = [down.clientX, down.clientY], move = e => {
        if (!this.drag && Math.hypot(e.clientX - at[0], e.clientY - at[1]) < 7) return;
        if (!this.drag) { this.drag = file; this.dragged = true; this.ghost = document.body.appendChild(div('ph-ghost', file.basename)); this.contentEl.addClass('is-carrying'); }
        this.ghost.style.transform = `translate(${e.clientX + 12}px,${e.clientY + 12}px)`;
        this.over(this.target(e.clientX, e.clientY));
      }, end = e => {
        el.removeEventListener('pointermove', move); el.removeEventListener('pointerup', end); el.removeEventListener('pointercancel', end);
        const to = this.drag && e.type === 'pointerup' && this.target(e.clientX, e.clientY);
        this.ghost?.remove(); this.ghost = this.drag = null; this.contentEl.removeClass('is-carrying'); this.over(null);
        if (to) this.place(file, to.folder, to.title2); else if (this.dragged) this.refresh();
        window.setTimeout(() => { this.dragged = false; }, 0);
      };
      el.setPointerCapture(down.pointerId);
      el.addEventListener('pointermove', move); el.addEventListener('pointerup', end); el.addEventListener('pointercancel', end);
    };
  }

  /** The nearest shelf within a finger's width, else the room Me. */
  target(x, y) {
    let best = null, least = 22;
    for (const el of this.shelfEls) { const r = el.getBoundingClientRect(), gap = Math.hypot(Math.max(r.left - x, 0, x - r.right), Math.max(r.top - y, 0, y - r.bottom)); if (gap < least) [best, least] = [el, gap]; }
    const me = this.things.querySelector('[data-room="Me"]'), r = me.getBoundingClientRect();
    return best ?? (x > r.left && x < r.right && y > r.top && y < r.bottom ? me : null);
  }
  over(el) { this.things.querySelectorAll('.is-over').forEach(e => e.removeClass('is-over')); el?.addClass('is-over'); }

  /** Notes dragged here from Obsidian's own lists. */
  accept(el, folder = el.folder, title = el.title2) {
    el.folder = folder; el.title2 = title;
    const files = () => { const d = this.app.dragManager?.draggable; return d?.type === 'file' ? [d.file] : d?.type === 'files' ? d.files : []; };
    const good = e => files().some(f => f instanceof TFile) || [...e.dataTransfer.types].includes('obsidian/file');
    el.addEventListener('dragover', e => { if (good(e)) { e.preventDefault(); e.stopPropagation(); this.over(el); } });
    el.addEventListener('dragleave', () => this.over(null));
    el.addEventListener('drop', e => {
      if (!good(e)) return;
      e.preventDefault(); e.stopPropagation(); this.over(null);
      const file = files().find(f => f instanceof TFile) ?? this.app.vault.getAbstractFileByPath(e.dataTransfer.getData('obsidian/file'));
      if (file instanceof TFile) this.place(file, folder, title);
    });
  }

  // --- The card at the side ---

  panel() {
    const kids = this.card(); this.pop.hidden = !kids; this.contentEl.toggleClass('has-card', !!kids);
    this.pop.replaceChildren(...(kids ?? []).flat(9).filter(Boolean));
  }

  rows(files, side = f => ago(f.stat.mtime), press = (f, e) => this.show(f, e)) {
    return div('ph-list', files.slice(0, LISTED).map(f => make('button', { class: 'ph-row', onclick: e => press(f, e) }, make('span', {}, f.basename), make('small', {}, side(f)))), files.length > LISTED && make('small', {}, `and ${files.length - LISTED} more in the file list`));
  }

  shelvesFor(file, first = async () => {}) {
    const put = async (path, name) => { await first(); this.entered = null; await this.place(file, path, name); };
    return [make('small', {}, 'or to a shelf'), div('ph-keys', this.house.library.filter(s => s.path !== file.parent.path).map(s => key(s.name, () => put(s.path, s.name))), key('Me', () => put(this.vault.set.rooms.me, 'Me')))];
  }

  card() {
    const { house, held, entered: open } = this, title = text => make('h2', {}, text), shut = key('CLOSE', () => this.closeAll()), list = path => key('IN THE FILE LIST', () => this.inList(path)), { rooms } = this.vault.set;
    if (held) return [title(held.basename), make('p', {}, `On the Desk, last changed ${this.since(held)}.`), div('ph-keys', key('OPEN', e => this.show(held, e), 'is-main'), key('LET GO', () => this.letGo(held)), key('IT STAYS', () => { this.held = null; this.draw(); })), this.shelvesFor(held)];
    if (this.word.length > 1) {
      const hits = this.lit, where = new Map(hits.map(h => [h.file, h.shelf || h.room]));
      if (hits.length) return [title(hits.length === 1 ? 'Here it is' : `${hits.length} are called that`), this.rows(hits.map(h => h.file), f => where.get(f))];
      return [title('Nothing is called that'), make('p', {}, 'Start it on the Desk?'), div('ph-keys', key(`START “${clean(this.word).slice(0, 40)}”`, e => this.begin(this.word, e), 'is-main'))];
    }
    if (!open) return null;
    if (open.cat && this.cat) {
      const file = this.cat, onDesk = file.path.startsWith(normalizePath(rooms.desk) + '/'), done = async () => { await this.vault.catAnswered(file.path); };
      return [title(file.basename), make('p', {}, `The cat found this ${onDesk ? 'on the Desk' : 'in ' + file.parent.name}. Last changed ${this.since(file)}.`), div('ph-keys', key('OPEN', async e => { await done(); this.closeAll(); await this.show(file, e); }, 'is-main'), !onDesk && key('TO THE DESK', async () => { await done(); this.entered = null; await this.place(file, rooms.desk, 'the Desk'); }), key('PUT IT BACK', async () => { await done(); this.closeAll(); await this.refresh(); this.tell('It is back in its place. The cat sleeps until tomorrow.'); })), onDesk && this.shelvesFor(file, done)];
    }
    if (open.shelf) {
      const shelf = house.library.find(s => s.name === open.shelf); if (!shelf) return null;
      return [title(shelf.name), shelf.files.length ? this.rows(shelf.files) : make('p', {}, 'This shelf is empty.'), div('ph-keys', list(shelf.path), shut)];
    }
    if (open.room === 'Library') return [title('Library'), div('ph-list', house.library.map(s => make('button', { class: 'ph-row', onclick: () => this.enter({ room: 'Library', shelf: s.name }) }, make('span', {}, s.name), make('small', {}, String(s.files.length))))), house.loose.length > 0 && [make('small', {}, 'On no shelf'), this.rows(house.loose)], div('ph-keys', list(rooms.library), shut)];
    if (open.room === 'Desk') return [title('Desk'), house.desk.length ? this.rows(house.desk, undefined, f => { this.entered = null; this.held = f; this.draw(); }) : make('p', {}, 'The Desk is clear.'), div('ph-keys', list(rooms.desk), shut)];
    if (open.room === 'Me') return [title('Me'), this.rows(house.me), div('ph-keys', list(rooms.me), shut)];
    if (open.room === 'Workshop') return [title('Workshop'), div('ph-list', house.workshop.map(f => make('button', { class: 'ph-row', onclick: () => this.inList(f.path, true) }, make('span', {}, f.name), make('small', {}, String(f.count))))), div('ph-keys', shut)];
    if (open.room === 'Days') return [title('The last two weeks'), div('ph-list', [...house.days].reverse().map(d => make('button', { class: 'ph-row', onclick: e => this.toDay(d, e) }, make('span', {}, d.when.format('dddd D MMMM')), make('small', {}, d.file ? 'written' : d.today ? 'start it' : 'empty')))), div('ph-keys', shut)];
    const goalsFile = this.app.vault.getAbstractFileByPath(this.vault.set.goals);
    return [title('The fire'), make('p', {}, 'A flame for each goal. It is high when a task of its project was finished lately.'), div('ph-list', house.goals.map(g => make('button', { class: 'ph-row', onclick: e => this.show(goalsFile, e, g.name) }, make('span', {}, g.name), make('small', {}, g.steps.length ? `${g.steps.filter(s => s.done).length} of ${g.steps.length} reached` : g.finished ? ago(g.finished) : 'no milestones')))), div('ph-keys', shut)];
  }
  since(file) { const t = ago(file.stat.mtime); return /^(today|yesterday)$/.test(t) ? t : t + ' ago'; }
}

// --- The plugin -----------------------------------------------------------------------------------------------------

const FILES = ['manifest.json', 'main.js', 'styles.css'];

module.exports = class PerseveranceHouse extends Plugin {
  async onload() {
    const saved = (await this.loadData()) ?? {};
    this.settings = { ...DEFAULTS, ...saved, rooms: { ...DEFAULTS.rooms, ...saved.rooms } };
    this.vault = new Vault(this);
    this.registerView(VIEW, leaf => new HouseView(leaf, this));
    this.addRibbonIcon('house', 'Open the house', () => this.goHome());
    this.addCommand({ id: 'open', name: 'Open', icon: 'house', callback: () => this.goHome() });
    this.addSettingTab(new HouseSettings(this.app, this));
    this.app.workspace.onLayoutReady(() => { if (this.settings.openAtStart) this.goHome(); if (Platform.isMobile) this.newer().then(v => v && new Notice(`House ${v} has arrived from the laptop. Take it in the settings of Perseverance House.`, 10000)); });
  }

  async goHome() {
    const { workspace } = this.app, there = workspace.getLeavesOfType(VIEW)[0];
    if (there) return workspace.revealLeaf(there);
    const leaf = workspace.getLeaf(workspace.activeLeaf?.view?.getViewType() === 'empty' ? false : 'tab');
    await leaf.setViewState({ type: VIEW, active: true });
    await workspace.revealLeaf(leaf);
  }

  // .obsidian does not sync, so the laptop leaves this plugin and the names of the folders in the vault for the phone.
  get left() { return normalizePath(`${this.settings.setup}/plugins/${this.manifest.id}`); }
  async newer() {
    try {
      const { version } = JSON.parse(await this.app.vault.adapter.read(`${this.left}/manifest.json`));
      return version.localeCompare(this.manifest.version, undefined, { numeric: true }) > 0 ? version : null;
    } catch { return null; }
  }
  async takeNewer() { for (const name of FILES) await this.app.vault.adapter.write(`${this.manifest.dir}/${name}`, await this.app.vault.adapter.read(`${this.left}/${name}`)); }
  async takeFolders() {
    const { vault, internalPlugins } = this.app, from = JSON.parse(await vault.adapter.read(normalizePath(`${this.settings.setup}/folders.json`)));
    for (const [name, value] of Object.entries(from.app)) vault.setConfig(name, value);
    for (const id of ['daily-notes', 'templates']) {
      const plugin = internalPlugins.getPluginById(id); if (!plugin) continue;
      if (!plugin.enabled) await plugin.enable(true);
      Object.assign(plugin.instance.options, from[id]); await plugin.saveData(plugin.instance.options);
    }
  }
};

class HouseSettings extends PluginSettingTab {
  constructor(app, plugin) { super(app, plugin); this.plugin = plugin; }
  display() {
    const { containerEl: el, plugin } = this, { settings } = plugin; el.empty();
    const save = async () => { await plugin.saveData(settings); plugin.app.workspace.getLeavesOfType(VIEW).forEach(leaf => leaf.view.refresh?.()); };
    new Setting(el).setName('Open the house when Obsidian starts').addToggle(t => t.setValue(settings.openAtStart).onChange(v => { settings.openAtStart = v; save(); }));
    new Setting(el).setName('The cat').setDesc(`Once a day it brings a note you have not changed for ${OLD_DAYS} days.`).addToggle(t => t.setValue(settings.cat).onChange(v => { settings.cat = v; save(); }));
    for (const [name, label] of Object.entries({ desk: 'Desk', library: 'Library', me: 'Me', workshop: 'Workshop' })) new Setting(el).setName(label).setDesc('Folder of this room').addText(t => t.setValue(settings.rooms[name]).onChange(v => { settings.rooms[name] = v.trim() || DEFAULTS.rooms[name]; save(); }));
    new Setting(el).setName('Goals').setDesc('The note with your goals').addText(t => t.setValue(settings.goals).onChange(v => { settings.goals = v.trim() || DEFAULTS.goals; save(); }));
    if (!Platform.isMobile) return;
    const press = (row, label, work, said) => row.addButton(b => b.setButtonText(label).onClick(async () => { try { await work(); new Notice(said, 8000); } catch { new Notice('That did not work. Is “' + settings.setup + '” on this phone yet?', 8000); } }));
    press(new Setting(el).setName('Use the folders of the laptop').setDesc('New notes, daily notes, pictures and templates then go to the same rooms as there.'), 'Use them', () => plugin.takeFolders(), 'This phone now uses the same folders.');
    plugin.newer().then(v => v && press(new Setting(el).setName('A newer house is here').setDesc('Version ' + v), 'Take it', () => plugin.takeNewer(), 'Done. Close Obsidian and open it again.'));
  }
}
