'use strict';
/* The film on the page, and the words drawn over it. */
function paint() {
  if (!data.length) {
    $('caps').textContent = '';
    return;
  }
  const mode = $('display').value;
  const list =
    src && p.readyState >= 1
      ? data.filter(
          (x, i) =>
            x.a <= p.currentTime * 1000 + 0.01 && x.b > p.currentTime * 1000 + 0.01 && !leftOut(i),
        )
      : leftOut(idx)
        ? []
        : [data[idx]];
  $('caps').textContent = list
    .map((x) =>
      mode === 'off'
        ? ''
        : mode === 'ja'
          ? x.ja
          : mode === 'both'
            ? [x.ja, x.vi].filter(Boolean).join('\n')
            : x.vi,
    )
    .join('\n')
    .replace(/<\/?(i|b|u|font)(\s+[^>]*)?>/gi, '');
}
const ready = () => !!src && p.readyState >= 1;
const now = () => Math.round(p.currentTime * 1000);
function replay() {
  if (!ready() || !data[idx]) return;
  stopAt = data[idx].b + 200;
  p.currentTime = Math.max(0, data[idx].a / 1000 - 0.15);
  $('mediaError').textContent = '';
  p.play().catch((e) => {
    // Going to another line while this one starts is not a failure.
    if (e.name !== 'AbortError') $('mediaError').textContent = 'Không phát được đoạn đã chọn.';
  });
}
function playPause() {
  if (!ready()) return;
  stopAt = null;
  if (p.paused) p.play().catch(() => {});
  else p.pause();
}
function detach() {
  p.pause();
  p.removeAttribute('src');
  p.load();
  src = '';
  stopAt = null;
  p.hidden = true;
  $('still').style.display = '';
  $('screen').classList.remove('live');
  $('detach').hidden = true;
  $('mediaError').textContent = '';
  updateTools();
  paint();
}
p.onloadedmetadata = () => {
  if (!src || !data.length) {
    paint();
    return;
  }
  p.currentTime = data[idx].a / 1000;
  updateTools();
  paint();
};
p.onerror = () => {
  if (!src) return;
  p.hidden = true;
  $('still').style.display = '';
  $('screen').classList.remove('live');
  $('mediaError').textContent =
    'Trình duyệt không phát trực tiếp được phim này. Bạn vẫn có thể chép lời hoặc tạo đoạn xem thử trong Xuất phim.';
};
p.ontimeupdate = () => {
  if (!src) return;
  const t = p.currentTime * 1000;
  if (stopAt !== null && t >= stopAt) {
    p.pause();
    stopAt = null;
  }
  const i = data.findIndex((x) => x.a <= t + 0.01 && x.b > t + 0.01);
  if (i >= 0 && i !== idx && stopAt === null && !editing()) choose(i, false, true);
  else paint();
};
p.onseeked = paint;
$('display').onchange = paint;
