'use strict';
/* The box with the film sheet. */
const promptBox = $('systemPrompt'),
  feedback = $('styleHint');
let previousPrompt = '';
function updatePrompt(message = '') {
  $('undoPrompt').hidden = !previousPrompt;
  feedback.textContent = message;
  // One line for when the sheet is folded: the people and their pronouns, or how it begins.
  const people = promptBox.value.match(/^- .+$/gm);
  $('sheetBrief').textContent = people
    ? people.map((x) => x.slice(2).replace(/ \([^)]*\)/, '')).join(' ')
    : promptBox.value.trim().split('\n')[0];
}
// The whole card is the place to write, not only the lines already there.
$('sheetCard').onclick = (e) => {
  if (e.target === $('sheetCard')) promptBox.focus();
};
/* A question with a button for every line it mentions: "[130]", "câu 130" or "17:46". */
const MENTION =
  /\[(\d+)\]|(?<![\d:])(\d{1,3}):([0-5]\d)(?::([0-5]\d))?(?![\d:])|(?<=(?:câu|đoạn|dòng)\s+(?:số\s+)?|\[[\d\s,–-]*)\d+(?![\d:])/giu;
function question(text, starts) {
  const row = el('li');
  let end = 0;
  for (const m of text.matchAll(MENTION)) {
    const clock = m[2] != null,
      [x, y, z] = [m[2], m[3], m[4]].map(Number),
      t = clock ? (m[4] ? x * 3600 + y * 60 + z : x * 60 + y) * 1000 : starts[(m[1] ?? m[0]) - 1];
    if (t == null || t > data.at(-1).b) continue;
    const go = el('button', 'time', '▶ ' + (m[1] ?? m[0]));
    go.title = 'Tới câu này và phát';
    go.onclick = () => visit(t, clock);
    row.append(text.slice(end, m.index), go);
    end = m.index + m[0].length;
  }
  row.append(text.slice(end));
  return row;
}
/* Lines may have been split, joined or moved since, so a line is found by its time. */
function visit(t, wholeSecond) {
  const near = (x) => Math.abs(x.a - t);
  let i = data.findIndex((x) => (wholeSecond ? Math.floor(x.a / 1000) * 1000 : x.a) === t);
  if (i < 0) i = data.findIndex((x) => x.a <= t && x.b > t);
  if (i < 0) i = data.reduce((best, x, n) => (near(x) < near(data[best]) ? n : best), 0);
  if (!cards[i]) return;
  if (cards[i].hidden) {
    $('search').value = '';
    $('only').checked = false;
    filter();
  }
  choose(i);
  // In one column the list may be far below the question.
  if (innerWidth <= 1100) cards[i].scrollIntoView({ block: 'center' });
  replay();
}
const sheetEdited = () => window.dispatchEvent(new Event('sheet'));
promptBox.oninput = () => {
  previousPrompt = '';
  updatePrompt();
  sheetEdited();
};
$('undoPrompt').onclick = () => {
  promptBox.value = previousPrompt;
  previousPrompt = '';
  updatePrompt('Đã khôi phục hồ sơ trước.');
  sheetEdited();
};
updatePrompt();
