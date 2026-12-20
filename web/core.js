/* What every script shares: the open subtitles and a few helpers. Times are milliseconds. */
'use strict';
const $ = (id) => document.getElementById(id),
  p = $('player');
let data = [],
  idx = 0,
  src = '',
  base = 'subtitles',
  cards = [],
  stopAt = null,
  dirty = false,
  redoLocked = false; // Another step is unfinished, so no line can be sent to the model.
const stamp = (t) =>
  [Math.floor(t / 3600000), Math.floor(t / 60000) % 60, Math.floor(t / 1000) % 60]
    .map((n) => String(n).padStart(2, '0'))
    .join(':') +
  ',' +
  String(t % 1000).padStart(3, '0');
const parseTime = (t) =>
  t.split(/[:,.]/).reduce((sum, x, i) => sum + [3600000, 60000, 1000, 1][i] * Number(x), 0);
const el = (tag, cls, txt) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (txt != null) e.textContent = txt;
  return e;
};
const seconds = (ms) => (ms / 1000).toLocaleString('vi-VN', { maximumFractionDigits: 1 });
const say = (text) => ($('state').textContent = text);
/* The server decides this the same way, from the text. */
function spokenLanguage() {
  const lines = data.filter((x) => x.ja.trim()),
    japanese = lines.filter((x) => /[\u3040-\u30ff\u3400-\u9fff]/.test(x.ja)).length;
  return japanese * 3 >= lines.length ? 'ja' : 'en';
}
function download(name, text) {
  const body = '\uFEFF' + text.replace(/\r?\n/g, '\r\n');
  const url = URL.createObjectURL(new Blob([body], { type: 'text/plain;charset=utf-8' }));
  const a = el('a');
  a.href = url;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
