'use strict';
/* Reading subtitle files into the page, and writing them out of it. */
function parse(text) {
  const chunks = text
    .replace(/^\uFEFF/, '')
    .replace(/\r\n?/g, '\n')
    .trim()
    .split(/\n[ \t]*\n+/);
  return chunks.map((block, i) => {
    const rows = block.trim().split('\n');
    if (/^\d+$/.test(rows[0])) rows.shift();
    const m = rows
      .shift()
      ?.trim()
      .match(/^(\d{2,}:[0-5]\d:[0-5]\d[,.]\d{3})\s*-->\s*(\d{2,}:[0-5]\d:[0-5]\d[,.]\d{3})$/);
    if (!m || !rows.join('').trim()) throw Error('Kiểm tra định dạng SRT ở mục ' + (i + 1) + '.');
    const a = parseTime(m[1]),
      b = parseTime(m[2]);
    if (b <= a) throw Error('Thời gian không hợp lệ ở mục ' + (i + 1) + '.');
    return { a, b, t: rows.join('\n') };
  });
}
async function readSrt(file) {
  return parse(new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer()));
}
$('open').onclick = () => {
  $('importError').textContent = '';
  $('loadDialog').showModal();
};
$('cancel').onclick = () => $('loadDialog').close();
$('apply').onclick = async () => {
  try {
    const v = $('viFile').files[0],
      j = $('jaFile').files[0],
      f = v || j;
    if (!f) throw Error('Chọn ít nhất một tệp SRT.');
    const vi = v ? await readSrt(v) : null,
      ja = j ? await readSrt(j) : null;
    const timeline = vi || ja;
    if (ja) {
      if (ja.length !== timeline.length) throw Error('Số câu khác nhau. Hãy căn hai bản trước khi mở.');
      const n = ja.findIndex((x, i) => x.a !== timeline[i].a || x.b !== timeline[i].b);
      if (n >= 0) throw Error('Mốc thời gian khác nhau ở câu ' + (n + 1) + '. Hãy đồng bộ trước khi ghép.');
    }
    if (dirty && !confirm('Bỏ các sửa đổi chưa lưu và mở SRT?')) return;
    data = timeline.map((x, i) => ({
      id: i + 1,
      a: x.a,
      b: x.b,
      ja: ja?.[i].t || '',
      vi: vi?.[i].t || '',
      full: vi?.[i].t || '',
      keep: true, // Lines from a file were chosen by a person, whatever a check may say.
    }));
    dirty = false;
    base = f.name.replace(/(\.vi|\.ja|\.en)?\.srt$/i, '');
    $('name').textContent = base;
    $('state').textContent = '';
    $('display').value = v ? 'vi' : 'ja';
    $('loadDialog').close();
    build();
    choose(0);
    for (const id of ['jaFile', 'viFile']) $(id).value = '';
  } catch (e) {
    $('importError').textContent =
      e instanceof TypeError ? 'Kiểm tra mã hóa UTF-8 của các file.' : e.message;
  }
};

/* An SRT or ASS file of the open cues. `s` holds the settings of the export dialog. */
const plain = (text) => text.replace(/<\/?(i|b|u|font)(\s+[^>]*)?>/gi, '');
function subtitleFile(s, ass, width) {
  const color = (t) => '&H00' + (t.slice(5) + t.slice(3, 5) + t.slice(1, 3)).toUpperCase();
  const assTime = (t) =>
    stamp(Math.round(t / 10) * 10)
      .replace(/^0/, '')
      .replace(',', '.')
      .slice(0, -1);
  const align =
    { bottom: 0, middle: 3, top: 6 }[s.position] + { left: 1, center: 2, right: 3 }[s.align];
  const edge = Math.round(0.04 * width);
  const output = ass
    ? [
        '[Script Info]',
        'ScriptType: v4.00+',
        'PlayResX: ' + width,
        'PlayResY: 1080',
        'ScaledBorderAndShadow: yes',
        'WrapStyle: 0',
        '',
        '[V4+ Styles]',
        'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
        'Style: ' +
          [
            'Default',
            s.font,
            s.size,
            color(s.color),
            '&H000000FF',
            color(s.borderColor),
            '&H80000000',
            -Number(s.bold),
            -Number(s.italic),
            0,
            0,
            100,
            100,
            0,
            0,
            1,
            s.border,
            s.shadow,
            align,
            edge,
            edge,
            Math.round(s.margin * 10.8),
            1,
          ].join(','),
        '',
        '[Events]',
        'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text',
      ]
    : [];
  let count = 0;
  for (const x of inFilm()) {
    const a = Math.max(0, x.a + s.offset),
      b = x.b + s.offset;
    if (b <= a) continue;
    const val = (s.lang === 'both' ? [x.ja,x.vi].filter(t=>t.trim()).join('\n') : x[s.lang]).trim();
    if(!plain(val).trim())continue;
    count++;
    if (!ass) output.push(count, stamp(a) + ' --> ' + stamp(b), val, '');
    else
      output.push(
        'Dialogue: 0,' +
          assTime(a) +
          ',' +
          assTime(b) +
          ',Default,,0,0,0,,' +
          plain(val)
            .replaceAll('\\', '\\\u200b')
            .replaceAll('{', '｛')
            .replaceAll('}', '｝')
            .replaceAll('\n', '\\N'),
      );
  }
  if (!count) throw Error('Không còn câu nào sau khi điều chỉnh thời gian.');
  return output.join('\n') + '\n';
}
