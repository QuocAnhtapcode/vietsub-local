'use strict';
/* The list of cues: choosing, editing, timing, undo and the keyboard. */
let cueUid = 0,
  revision = 0,
  typing = '',
  sourceOnly = false, // Nothing is translated yet, so the spoken lines are what one edits.
  found = 0, // Lines that match the search.
  out = 0, // Lines left out of the film.
  used = null, // Lines in the film when the last edit began.
  flags = [],
  uses = [];
const undoStack = [],
  redoStack = [],
  openFull = new Set(),
  openSource = new Set();
const editing = () => {
  const e = document.activeElement;
  return !!e?.matches('textarea, input:not([type=checkbox])') && !!e.closest('#cueList, #cueTools');
};

/* Every edit calls remember() before the change and touch() after it. */
function touch(text = 'Chưa lưu') {
  dirty = true;
  revision++;
  say(text);
  window.dispatchEvent(new Event('edited'));
}
const frame = () => ({ rows: data.map((x) => ({ ...x })), idx });
function remember() {
  typing = '';
  used = new Set(inFilm().map((x) => x.uid));
  undoStack.push(frame());
  if (undoStack.length > 200) undoStack.shift();
  redoStack.length = 0;
  historyState();
}
function historyState() {
  $('undo').disabled = !undoStack.length;
  $('redo').disabled = !redoStack.length;
}
function travel(from, to, text) {
  if (!from.length) return;
  to.push(frame());
  const old = from.pop();
  data = old.rows;
  typing = '';
  used = null;
  stopAt = null;
  render(old.idx);
  historyState();
  touch(text);
}
const undo = () => travel(undoStack, redoStack, 'Đã hoàn tác');
const redo = () => travel(redoStack, undoStack, 'Đã làm lại');

/* Why a line needs a look, or nothing. in_film() in backend/cues.py has to agree. */
function issue(x, i, translated) {
  const length = x.b - x.a,
    next = data[i + 1],
    before = data[i - 1],
    heard =
      x.conf != null && x.conf < -1
        ? 'Nghe không chắc'
        : before && x.ja.trim() && before.ja.trim() === x.ja.trim()
          ? 'Lặp câu trước'
          : '';
  if (x.warning) return x.warning;
  if (!x.vi.trim() && translated && (x.keep || !heard)) return 'Thiếu bản dịch';
  if (heard) return heard;
  if (length > 7000) return 'Hiện quá lâu · ' + seconds(length) + ' giây';
  if (next && x.b > next.a) return 'Chồng lên câu sau';
  if (x.vi.split('\n').length > 2) return 'Hơn hai dòng';
  if (Array.from(x.vi.replace(/\s/g, '')).length * 1000 > 18 * length) return 'Đọc không kịp';
  return '';
}
/* A line that needs a look stays out of the film until a person adds it: a missing line does
   less harm than a wrong one. */
const leftOut = (i) => !!flags[i]?.textContent && !data[i].keep;
const inFilm = () => data.filter((x, i) => !leftOut(i));
function refreshFlags() {
  const translated = data.some((x) => x.vi.trim());
  let count = 0;
  out = 0;
  data.forEach((x, i) => {
    const text = issue(x, i, translated);
    // An edit never takes a line out unseen. Only a changed spoken line needs a new translation.
    if (text && !x.warning && used?.has(x.uid)) x.keep = true;
    if (text) count++;
    if (flags[i].textContent !== text) flags[i].textContent = text;
    if (leftOut(i)) out++;
    uses[i].checked = !!x.keep;
    cards[i].classList.toggle('flagged', !!text);
    cards[i].classList.toggle('out', leftOut(i));
  });
  $('onlyLabel').textContent = 'Cần kiểm tra (' + count + ')';
  $('only').disabled = !count && !$('only').checked;
  tally();
}
function tally() {
  const some = $('only').checked || $('search').value.trim();
  $('count').textContent =
    found + (some ? '/' + data.length : '') + ' câu' + (out ? ' · bỏ ' + out : '');
}

function choose(i, seek = true, scroll = true) {
  if (!cards[i]) return;
  cards[idx]?.classList.remove('active');
  idx = i;
  cards[i].classList.add('active');
  if (seek && src) {
    p.pause();
    stopAt = null;
    if (p.readyState >= 1) p.currentTime = data[i].a / 1000;
  }
  if (scroll) reveal(i);
  updateTools();
  paint();
}
/* The nearest cue before or after the chosen one that the filters leave visible. */
function beside(step) {
  for (let i = idx + step; i >= 0 && i < data.length; i += step) if (!cards[i].hidden) return i;
  return -1;
}
function reveal(i) {
  const box = $('cueList'),
    card = cards[i];
  if (!card.getClientRects().length || box.scrollHeight <= box.clientHeight) return;
  const a = card.getBoundingClientRect(),
    b = box.getBoundingClientRect();
  if (a.top < b.top || a.bottom > b.bottom) box.scrollTop += a.top - b.top - 40;
}
function focusCue(i, at) {
  const input = cards[i]?.querySelector(sourceOnly ? '[data-k=ja]' : '[data-k=vi]');
  if (!input) return;
  input.focus({ preventScroll: true });
  input.setSelectionRange(at, at);
  reveal(i);
}

const cueLabel = (x, i) => i + 1 + '  ▶  ' + stamp(x.a).slice(0, -4);
function makeCard(i) {
  const x = data[i],
    art = el('article'),
    line = el('div', 'top'),
    time = el('button', 'time', cueLabel(x, i)),
    flag = el('small', 'warning'),
    use = el('input'),
    add = el('label', 'toggle use', 'Dùng câu này'),
    lock = el('input'),
    toggle = el('label', 'toggle lock', 'Khóa');
  time.title = 'Phát câu này · Alt+R';
  time.onclick = () => {
    choose(i);
    replay();
  };
  toggle.title = 'Giữ nguyên câu này khi dịch lại cả đoạn';
  lock.type = 'checkbox';
  lock.checked = !!x.locked;
  lock.onchange = () => {
    remember();
    x.locked = lock.checked;
    touch();
  };
  toggle.prepend(lock);
  add.title = 'Câu cần kiểm tra mặc định bị bỏ khỏi phim. Đánh dấu để dùng';
  use.type = 'checkbox';
  use.onchange = () => {
    remember();
    used.delete(x.uid);
    x.keep = use.checked;
    refreshFlags();
    paint();
    touch();
    // A line left out from the start was never translated.
    if (x.keep && !sourceOnly && !x.vi.trim()) {
      choose(i, false, false);
      $('redoCue').click();
    }
  };
  add.prepend(use);
  flags[i] = flag;
  uses[i] = use;
  line.append(time, flag, add, toggle);
  art.append(line);

  const field = (k, title) => {
    const label = el('label', '', title),
      input = el('textarea');
    input.dataset.k = k;
    input.rows = 1;
    input.value = x[k];
    input.spellcheck = false;
    if (k === 'ja') input.lang = spokenLanguage();
    if (k === 'vi' && !sourceOnly) input.placeholder = 'Chưa dịch';
    // A playing film keeps running while you type. Only a paused one jumps to the chosen cue.
    input.onfocus = () => {
      typing = '';
      if (idx !== i) choose(i, p.paused, false);
    };
    input.oninput = () => {
      const key = k + x.uid;
      if (typing !== key) {
        remember();
        typing = key;
      }
      x[k] = input.value;
      x.conf = null;
      if (k === 'ja') x.warning = x.vi.trim() ? 'Lời gốc đã sửa, nên dịch lại' : '';
      else {
        x.warning = '';
        x.locked = lock.checked = x.keep = true;
        if (!openFull.has(x.uid)) x.full = x.vi;
      }
      refreshFlags();
      updateTools();
      paint();
      touch();
    };
    label.append(input);
    return label;
  };
  if (sourceOnly) {
    const only = field('ja', '');
    only.firstElementChild.setAttribute('aria-label', 'Lời gốc câu ' + (i + 1));
    art.append(only);
    return art;
  }
  if (openSource.has(x.uid)) art.append(field('ja', 'Lời gốc'));
  else if (x.ja) {
    const orig = el('p', 'original', x.ja);
    orig.lang = spokenLanguage();
    orig.title = 'Bấm để sửa lời gốc';
    orig.tabIndex = 0;
    orig.onclick = () => editSource(i);
    orig.onkeydown = (e) => {
      if (e.key !== 'Enter') return;
      e.preventDefault();
      editSource(i);
    };
    art.append(orig);
  }
  if (x.vi !== x.full) openFull.add(x.uid);
  const fields = el('div', 'fields');
  if (openFull.has(x.uid))
    fields.append(field('vi', 'Chữ hiện trên phim'), field('full', 'Bản dịch đầy đủ'));
  else {
    fields.classList.add('single');
    fields.append(field('vi', ''));
    fields.querySelector('textarea').setAttribute('aria-label', 'Bản dịch câu ' + (i + 1));
  }
  art.append(fields);
  return art;
}
function redraw(i) {
  const card = makeCard(i);
  cards[i].replaceWith(card);
  cards[i] = card;
  refreshFlags();
  filter(true);
  if (i === idx) choose(i, false, false);
}
/* Draw all cues and select one. A caret position also puts the cursor in it. */
function render(i, caret) {
  const box = $('cueList'),
    top = box.getBoundingClientRect().top,
    old = cards[idx]?.getClientRects().length ? cards[idx].getBoundingClientRect().top - top : 0;
  flags = [];
  uses = [];
  cards = data.map((x, n) => {
    x.id = n + 1;
    x.uid ??= ++cueUid;
    return makeCard(n);
  });
  box.replaceChildren(...cards);
  idx = Math.max(0, Math.min(i, data.length - 1));
  const empty = !data.length;
  $('reviewActions').hidden = !data.some((x) => x.ja.trim());
  $('lastCue').max = $('firstCue').max = data.length;
  refreshFlags();
  filter(true);
  if (empty) {
    paint();
    return;
  }
  choose(idx, false, false);
  // Keep the edited cue where the eye already is.
  if (box.scrollHeight > box.clientHeight && cards[idx].getClientRects().length) {
    const keep = Math.max(0, Math.min(old, box.clientHeight - 170));
    box.scrollTop += cards[idx].getBoundingClientRect().top - top - keep;
  }
  if (caret != null) focusCue(idx, caret);
}
/* Show a newly opened set of cues. */
function build() {
  undoStack.length = redoStack.length = 0;
  openFull.clear();
  openSource.clear();
  typing = '';
  used = null;
  historyState();
  cards = [];
  idx = 0;
  $('firstCue').value = 1;
  $('lastCue').value = data.length;
  $('search').value = '';
  $('only').checked = false;
  sourceOnly = data.some((x) => x.ja.trim()) && !data.some((x) => x.vi.trim() || x.full.trim());
  window.dispatchEvent(new Event('dataset'));
  render(0);
  $('cueList').scrollTop = 0;
}
function filter(stay = false) {
  const term = $('search').value.toLocaleLowerCase('vi').trim(),
    only = $('only').checked;
  found = 0;
  data.forEach((x, i) => {
    const ok =
      (!only || !!flags[i].textContent) &&
      [x.ja, x.full, x.vi].join(' ').toLocaleLowerCase('vi').includes(term);
    // A cue that was just fixed stays visible until the filter is applied again.
    cards[i].hidden = !ok && !(stay && i === idx);
    if (ok) found++;
  });
  tally();
  updateTools();
}

/* Tools for the selected cue */
function updateTools() {
  const x = data[idx];
  $('cueTools').hidden = !x;
  if (!x) return;
  $('cueNo').textContent = 'Câu ' + (idx + 1);
  for (const [id, t] of [
    ['cueStart', x.a],
    ['cueEnd', x.b],
  ])
    if (document.activeElement !== $(id)) $(id).value = stamp(t);
  $('cueLength').textContent = seconds(x.b - x.a) + ' giây';
  $('mergeCue').disabled = idx >= data.length - 1;
  $('redoCue').disabled = !x.ja.trim() || redoLocked;
}
function setTimes(a, b) {
  const x = data[idx];
  if (!x || (x.a === a && x.b === b)) return;
  if (!(a >= 0 && a < b)) {
    say('Lúc bắt đầu phải trước lúc kết thúc.');
    return;
  }
  remember();
  x.a = a;
  x.b = b;
  if (data[idx - 1]?.a > a || data[idx + 1]?.a < a) {
    data.sort((m, n) => m.a - n.a);
    render(data.indexOf(x));
  } else {
    cards[idx].querySelector('.time').textContent = cueLabel(x, idx);
    refreshFlags();
    updateTools();
    paint();
  }
  touch('Đã đổi thời gian câu ' + (idx + 1));
}
function readTime(text) {
  const m = /^(?:(\d{1,3}):)?([0-5]?\d):([0-5]?\d)(?:[.,](\d{1,3}))?$/.exec(text.trim());
  return m ? (+(m[1] || 0) * 3600 + +m[2] * 60 + +m[3]) * 1000 + +(m[4] || '0').padEnd(3, '0') : NaN;
}
for (const [id, key] of [
  ['cueStart', 'a'],
  ['cueEnd', 'b'],
]) {
  const input = $(id);
  const apply = (t) => {
    if (Number.isNaN(t)) say('Nhập thời gian dạng 00:01:25,500.');
    else if (key === 'a') setTimes(t, data[idx].b);
    else setTimes(data[idx].a, t);
    input.value = stamp(data[idx][key]);
  };
  input.onchange = () => apply(readTime(input.value));
  input.onkeydown = (e) => {
    const step = { ArrowUp: 100, ArrowDown: -100 }[e.key];
    if (e.altKey || e.ctrlKey || (!step && e.key !== 'Enter')) return;
    e.preventDefault();
    const t = readTime(input.value);
    apply(step ? Math.max(0, t + step) : t);
  };
}
function startHere() {
  if (ready() && data[idx]) setTimes(now(), data[idx].b);
}
function endHere() {
  if (ready() && data[idx]) setTimes(data[idx].a, now());
}

/* Cut text near a ratio, at a space or punctuation mark when there is one. */
function cut(text, ratio) {
  const want = text.length * ratio;
  let at = -1;
  for (const m of text.matchAll(/[\s、。，．！？!?…]+/g)) {
    const end = m.index + m[0].length;
    if (end < text.length && (at < 0 || Math.abs(end - want) < Math.abs(at - want))) at = end;
  }
  if (at < 0) at = /[\u3040-\u30ff\u3400-\u9fff]/.test(text) ? Math.round(want) : text.length;
  return [text.slice(0, at).trim(), text.slice(at).trim()];
}
/* Split at the caret when the Vietnamese text has one, and at the playhead when it is inside. */
function splitCue() {
  const x = data[idx];
  if (!x) return;
  if (x.b - x.a < 400) {
    say('Câu quá ngắn để tách.');
    return;
  }
  const input = document.activeElement,
    key = cards[idx].contains(input) && input.dataset.k === (sourceOnly ? 'ja' : 'vi') && input.dataset.k,
    caret = key ? input.selectionStart : 0,
    byCaret = caret > 0 && caret < x[key].length,
    inside = ready() && now() >= x.a + 200 && now() <= x.b - 200,
    length = x.b - x.a;
  const ratio = byCaret ? caret / x[key].length : inside ? (now() - x.a) / length : 0.5;
  const at = inside
    ? now()
    : Math.round(Math.min(x.b - 200, Math.max(x.a + 200, x.a + length * ratio)));
  const part = (k) =>
    byCaret && k === key ? [x[k].slice(0, caret).trim(), x[k].slice(caret).trim()] : cut(x[k], ratio);
  const vi = part('vi'),
    full = x.full === x.vi ? vi : part('full'),
    ja = part('ja'),
    locked = x.locked || !sourceOnly; // A locked line is not translated, and these still have to be.
  remember();
  const second = { ...x, uid: ++cueUid, a: at, ja: ja[1], vi: vi[1], full: full[1], locked };
  Object.assign(x, { b: at, ja: ja[0], vi: vi[0], full: full[0], locked });
  if (used.has(x.uid)) used.add(second.uid);
  data.splice(idx + 1, 0, second);
  render(idx + 1, 0);
  touch('Đã tách câu ' + idx);
}
function mergeCue() {
  const x = data[idx],
    y = data[idx + 1];
  if (!x || !y) return;
  remember();
  if (used.has(y.uid)) used.add(x.uid);
  const join = (k) => [x[k].trim(), y[k].trim()].filter(Boolean).join(' '),
    caret = x[sourceOnly ? 'ja' : 'vi'].trim().length;
  Object.assign(x, {
    b: Math.max(x.b, y.b),
    ja: join('ja'),
    full: join('full'),
    vi: join('vi'),
    warning: x.warning || y.warning,
    locked: !sourceOnly || (x.locked && y.locked),
  });
  data.splice(idx + 1, 1);
  render(idx, caret);
  touch('Đã gộp hai câu thành câu ' + (idx + 1));
}
/* Add a cue at the playhead when nothing is shown there, otherwise after the selected cue. */
function insertCue() {
  const x = data[idx];
  if (!x) return;
  let t = ready() ? now() : -1;
  if (t < 0 || data.some((c) => c.a <= t && c.b > t)) t = x.b;
  const after = data.findIndex((c) => c.a >= t && c !== x),
    at = after < 0 ? data.length : after,
    end = Math.min(t + 2000, data[at]?.a ?? Infinity);
  if (end - t < 300) {
    say('Không đủ chỗ trống sau câu này. Hãy rút ngắn câu hoặc tua tới chỗ trống.');
    return;
  }
  remember();
  data.splice(at, 0, {
    uid: ++cueUid,
    a: t,
    b: end,
    ja: '',
    vi: '',
    full: '',
    locked: false,
    keep: true,
    warning: '',
    conf: null,
  });
  render(at, 0);
  touch('Đã thêm câu ' + (at + 1));
}
function removeCue() {
  if (!data[idx]) return;
  const n = idx + 1;
  remember();
  stopAt = null;
  data.splice(idx, 1);
  render(idx);
  touch('Đã xóa câu ' + n);
}
function editSource(i) {
  openSource.add(data[i].uid);
  redraw(i);
  cards[i].querySelector('[data-k=ja]').focus();
}
function toggleFull() {
  const x = data[idx];
  if (!x || sourceOnly) return;
  if (openFull.delete(x.uid)) {
    if (x.full !== x.vi) {
      remember();
      x.full = x.vi;
      touch('Đã dùng chữ trên phim cho cả hai bản');
    }
  } else openFull.add(x.uid);
  redraw(idx);
}
function go(step, focus = false) {
  const i = beside(step);
  if (i < 0) return;
  const typed = focus || !!document.activeElement?.matches('#cueList textarea');
  choose(i, !typed || p.paused);
  if (typed) focusCue(i, data[i][sourceOnly ? 'ja' : 'vi'].length);
}
for (const [id, fn] of Object.entries({
  undo,
  redo,
  splitCue,
  mergeCue,
  insertCue,
  removeCue,
}))
  $(id).onclick = () => fn();
// Keep the caret in the cue while its tools are used.
$('cueTools').onmousedown = (e) => {
  if (e.target.closest('button') && document.activeElement?.matches('#cueList textarea'))
    e.preventDefault();
};
// A mouse click should not leave focus on a button, where Space would press it again.
document.addEventListener('click', (e) => {
  if (e.detail) e.target.closest('button')?.blur();
});
document.addEventListener('keydown', (e) => {
  if (e.isComposing || document.querySelector('dialog[open]')) return;
  const active = document.activeElement,
    typed = !!active?.matches('textarea, input, select, button, summary, video'),
    ctrl = e.ctrlKey && !e.altKey && !e.metaKey,
    alt = e.altKey && !e.ctrlKey && !e.metaKey && !e.shiftKey;
  let fn;
  if (ctrl && e.code === 'Space') fn = playPause;
  else if (ctrl && e.code === 'KeyS') fn = () => window.dispatchEvent(new Event('savenow'));
  else if (ctrl && e.code === 'Enter' && editing()) fn = () => go(1, true);
  else if (ctrl && !typed && e.code === 'KeyZ') fn = e.shiftKey ? redo : undo;
  else if (ctrl && !typed && e.code === 'KeyY') fn = redo;
  else if (alt)
    fn = {
      ArrowUp: () => go(-1),
      ArrowDown: () => go(1),
      KeyR: replay,
      KeyS: splitCue,
      KeyM: mergeCue,
      KeyN: insertCue,
      KeyF: toggleFull,
      BracketLeft: startHere,
      BracketRight: endHere,
    }[e.code];
  else if (!typed && !e.ctrlKey && !e.metaKey && e.code === 'Space') fn = playPause;
  if (!fn) return;
  e.preventDefault();
  // The lines are out of sight while the machine works on them.
  if (['busy', 'stopped'].includes(document.body.dataset.step) && fn !== playPause) return;
  if (e.repeat && !e.code.startsWith('Arrow')) return;
  // Apply a half-typed time to its own cue before anything moves.
  if (active?.matches('#cueTools input') && fn !== playPause) active.blur();
  fn();
});
$('only').onchange = () => filter();
$('search').oninput = () => filter();
build();
