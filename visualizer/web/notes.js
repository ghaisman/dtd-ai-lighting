// Notes on a show while it plays: N opens a line at this moment, G, T and W say it in one key.
// The server keeps them, one file per song; without it (the published copy) there are none.

const $ = (id) => document.getElementById(id);
const KINDS = { g: 'great', t: 'too much', w: 'wrong or late' };
const make = (tag, props = {}, ...inside) => { const e = Object.assign(document.createElement(tag), props); e.append(...inside); return e; };
const plural = (n) => `${n} ${n === 1 ? 'note' : 'notes'}`;

export class Notes {
  // where(): the moment in a saved show, { song, show, at, part, seconds }, or null when live.
  // delay(): how late the live picture is shown. seek(s): go there.
  // about(): which of two compared versions is meant, { show, short }, or null for the one there is.
  constructor({ where, delay, seek, about = () => null }) {
    Object.assign(this, { where, delay, seek, about, songs: [], file: '', moment: null, on: false });
    for (const b of $('notes').querySelectorAll('[data-key]')) b.onclick = () => { b.blur(); this.quick(b.dataset.key); };
    $('noteopen').onclick = () => { $('noteopen').blur(); this.write(); };
    $('notecount').onclick = () => { $('notecount').blur(); this.toggle(); };
    $('noteclose').onclick = () => this.toggle(false);
    $('noteline').onsubmit = (e) => { e.preventDefault(); this.send($('notetext').value); };
    $('notetext').onkeydown = (e) => { if (e.key === 'Escape') this.close(); e.stopPropagation(); };
    $('notecancel').onclick = () => this.close();
    $('copy').onclick = () => this.copy(this.mine() ? [this.mine()] : []);
    $('copyall').onclick = () => this.copy(this.songs);
  }

  // Another show is open.
  async open() {
    this.on = true;
    this.file = '';
    this.close();
    $('notes').hidden = false;
    const w = this.where();
    try { this.take(await this.ask('notes' + (w ? `?song=${encodeURIComponent(w.song)}` : ''))); } catch { this.draw(); }
    clearInterval(this.follow);
    if (w) return;
    const look = () => this.now().then((m) => { if (this.where() || m.file === this.file) return; this.file = m.file; this.draw(); });
    look();
    this.follow = setInterval(look, 4000);      // the next song has its own notes
  }

  key(k) {
    if (!this.on) return false;
    if (KINDS[k]) this.quick(k); else if (k === 'n') this.write(); else return false;
    return true;
  }

  // ── what is playing at this moment ─────────────────────────────────
  now() {
    const w = this.where();
    if (w) return Promise.resolve({ ...w, file: this.file });
    const late = this.delay();
    return this.ask('notes/now').then((m) => ({ ...m, at: m.at === undefined ? null : Math.max(0, m.at - late) }), () => ({ at: null, file: '' }));
  }

  async ask(url, data) {
    const r = await fetch(url, data && { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(data) });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.error || 'The note was not saved.');
    return d;
  }

  // ── writing ────────────────────────────────────────────────────────
  write(moment, text = '') {
    if (!$('noteline').hidden) return $('notetext').focus();
    const m = this.moment = moment || this.now();
    $('noteline').hidden = false;
    $('said').hidden = true;
    $('notetext').value = text;
    $('noteat').textContent = '';
    m.then((w) => { if (this.moment === m) { this.at = w.at == null ? '' : clock(w.at); this.meant(); } });
    $('notetext').focus();
  }

  // Another version is meant: said in the open line.
  meant() { $('noteat').textContent = [this.at, this.about()?.short].filter(Boolean).join('  '); }

  close() { $('noteline').hidden = true; $('notetext').blur(); this.moment = null; }

  quick(k) {                           // with the line open it also takes the text along
    this.send($('noteline').hidden ? '' : $('notetext').value, KINDS[k]);
  }

  async send(text, kind = '') {
    if (!text.trim() && !kind) return this.close();
    const line = this.moment, moment = line || this.now(), about = this.about();
    this.close();                      // at once, so that the next key is a key again
    const m = await moment;
    try {
      const d = await this.ask('notes/add', { song: m.song, at: m.at, show: about?.show || m.show, part: m.part, text, kind });
      this.file = d.added.file;
      this.take(d);
      const { id, time } = d.added.note;
      this.say(`${cap(kind || 'Noted')} at ${time}${about ? `, ${about.short}` : ''}`, async () => this.take(await this.ask('notes/delete', { file: d.added.file, id })));
    } catch (e) {
      if (line && !this.moment) this.write(line, text);        // what was typed is not lost
      this.say(e instanceof TypeError ? 'Not saved: the visualizer is not running' : e.message);
    }
  }

  say(text, undo) {
    const p = $('said');
    p.replaceChildren(text);
    if (undo) p.append(make('button', { textContent: 'Undo', onclick: () => { p.hidden = true; undo().catch((e) => this.say(e.message)); } }));
    p.hidden = false;
    clearTimeout(this.quiet);
    this.quiet = setTimeout(() => { p.hidden = true; }, undo ? 5000 : 3500);
  }

  // ── the list ───────────────────────────────────────────────────────
  take(d) { this.songs = d.songs; if (d.file !== undefined) this.file = d.file; this.draw(); }
  mine() { return this.songs.find((s) => s.file === this.file); }

  async toggle(on = $('notelist').hidden) {
    $('notelist').hidden = !on;
    if (on) { $('panel').hidden = true; $('settings').setAttribute('aria-expanded', false); }      // they share a place
    $('notecount').setAttribute('aria-expanded', on);
    if (on && !this.where()) { this.file = (await this.now()).file; this.draw(); }
  }

  draw() {
    const mine = this.mine(), notes = mine?.notes || [], w = this.where(), others = this.songs.length > (mine ? 1 : 0);
    $('notecount').textContent = plural(notes.length);
    $('notetitle').textContent = mine?.song || 'No notes on this song';
    $('copy').hidden = !notes.length;
    $('copyall').hidden = !others;
    const shows = new Set(notes.map((n) => n.show));
    $('noterows').replaceChildren(...notes.map((n) => {
      const text = make('button', { className: 'words', onclick: () => edit() }), li = make('li');
      if (n.kind) text.append(make('b', { textContent: cap(n.kind) }), n.text ? ' ' : '');
      text.append(n.text || '');
      if (shows.size > 1 && n.show) text.append(make('small', { textContent: n.show }));
      const edit = () => {
        const box = make('input', { type: 'text', value: n.text || '', maxLength: 2000 });
        box.setAttribute('aria-label', 'Note');
        let done = false;
        const end = (keep) => { if (done) return; done = true; if (!keep || box.value.trim() === (n.text || '')) this.draw(); else this.ask('notes/edit', { file: mine.file, id: n.id, text: box.value }).then((d) => this.take(d), (e) => { this.say(e.message); this.draw(); }); };
        box.onkeydown = (e) => { e.stopPropagation(); if (e.key === 'Enter') end(true); else if (e.key === 'Escape') end(false); };
        box.onblur = () => end(true);
        text.replaceWith(box);
        box.focus();
      };
      const time = w && n.at !== undefined
        ? make('button', { className: 'time', textContent: n.time, title: 'Go there', onclick: (e) => { e.target.blur(); this.seek(n.at - 2); } })       // a little earlier: the key came after the light
        : make('span', { className: 'time', textContent: n.time });
      const gone = make('button', { className: 'gone', textContent: '×', onclick: () => this.drop(mine.file, n.id) });
      gone.setAttribute('aria-label', `Delete the note at ${n.time}`);
      li.append(time, text, gone);
      return li;
    }));
    $('marks').replaceChildren(...(w ? notes.filter((n) => n.at <= w.seconds).map((n) => { const i = make('i'); i.style.left = `${(n.at / w.seconds) * 100}%`; return i; }) : []));
  }

  drop(file, id) {
    this.ask('notes/delete', { file, id }).then((d) => {
      this.take(d);
      if (d.deleted) this.say('Deleted', async () => { this.take(await this.ask('notes/restore', { file, note: d.deleted })); });
    }).catch((e) => this.say(e.message));
  }

  // ── to paste into a chat ───────────────────────────────────────────
  copy(songs) {
    const line = (n) => [n.time, n.bar === undefined ? '' : `bar ${n.bar}`, n.part && `(${n.part})`, [n.kind, n.text].filter(Boolean).join(': ')].filter(Boolean).join('  ');
    const text = songs.map((s) => {
      const shows = [...new Set(s.notes.map((n) => n.show || ''))];
      return shows.map((show) => `Notes on ${s.song}${show ? `, ${show}` : ''}\n` + s.notes.filter((n) => (n.show || '') === show).map(line).join('\n')).join('\n\n');
    }).join('\n\n') + '\n\n(The times are when the key was pressed, so a moment after what is meant.)\n';
    const said = () => this.say(`Copied ${plural(songs.reduce((k, s) => k + s.notes.length, 0))}`);
    const byHand = () => {
      const a = make('textarea', { value: text });
      document.body.append(a); a.select();
      const ok = document.execCommand('copy');
      a.remove();
      if (ok) said(); else this.say('This browser does not let the page copy. The notes are in the folder "notes".');
    };
    if (navigator.clipboard) navigator.clipboard.writeText(text).then(said, byHand); else byHand();
  }
}

const cap = (s) => s[0].toUpperCase() + s.slice(1);
const clock = (s) => { const d = Math.round(s * 10); return `${Math.floor(d / 600)}:${String(Math.floor(d / 10) % 60).padStart(2, '0')}.${d % 10}`; };
