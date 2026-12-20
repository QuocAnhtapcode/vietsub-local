'use strict';
/* Compare what several speech models heard in one film. */
(() => {
  const { api } = localSession,
    dialog = $('evaluation');
  const clock = (ms) => stamp(ms).slice(0, -4);
  const fileName = (path) => path.split(/[\\/]/).pop();
  const tell = (text) => ($('evalMessage').textContent = text);
  let film = '',
    serial = 0;

  const versions = () =>
    localJobs.all().filter((j) => j.path === film && j.cues && !['queued', 'running'].includes(j.state));
  const title = (j) =>
    [options.label(j.asr) || 'Model không rõ', j.cues + ' câu', j.created, j.auto ? 'bản tự lưu' : '']
      .filter(Boolean)
      .join(' · ');

  function open() {
    const chosen = localJobs.current(),
      movie = localSession.movie;
    const own = movie && localJobs.all().find((j) => j.path && fileName(j.path) === movie.name);
    film = own?.path || chosen?.path || '';
    $('evalFilm').textContent = film ? fileName(film) : '';
    const rows = versions(),
      seen = new Set();
    $('evalVersions').replaceChildren(
      ...rows.map((j) => {
        const label = el('label', 'check'),
          box = el('input');
        box.type = 'checkbox';
        box.value = j.id;
        // Start with the newest transcript of every model.
        box.checked = !!j.asr && !j.auto && !seen.has(j.asr) && seen.size < 8;
        if (box.checked) seen.add(j.asr);
        label.append(box, title(j));
        return label;
      }),
    );
    $('evalAnswer').replaceChildren(
      new Option('Chưa có, chỉ đo mức đồng thuận', ''),
      ...rows.map((j) => new Option(title(j), j.id)),
    );
    $('evalResult').replaceChildren();
    $('evalScenes').replaceChildren();
    tell(rows.length < 2 ? 'Phim này cần ít nhất hai bản chép lời. Hãy chép bằng nhiều model ở bước 1.' : '');
    $('evalRun').disabled = rows.length < 2;
    dialog.showModal();
  }
  function range(id) {
    const text = $(id).value.trim();
    if (!text) return null;
    const t = readTime(text);
    if (Number.isNaN(t)) throw Error('Nhập khoảng thời gian dạng 00:10:00.');
    return t;
  }
  const share = (x) => (x == null ? '–' : x.toLocaleString('vi-VN') + '%');
  function table(rows, scored) {
    const head = [
      'Model',
      ...(scored ? ['Sai ký tự', 'Nhầm', 'Sót', 'Thừa'] : []),
      'Được model khác xác nhận',
      'Bắt được phần chung',
      'Câu',
      'Ký tự',
      'Nghe không chắc',
      'Thời gian chép',
    ];
    const best = scored && Math.min(...rows.map((r) => r.cer ?? Infinity));
    const grid = el('table'),
      top = el('tr');
    top.append(...head.map((h) => el('th', '', h)));
    grid.append(top);
    for (const r of rows) {
      const line = el('tr', scored && r.cer === best ? 'best' : '');
      line.append(
        el('th', '', options.label(r.asr) || 'Model không rõ'),
        ...[
          ...(scored ? [r.cer, r.wrong, r.missing, r.extra].map(share) : []),
          share(r.backed),
          share(r.caught),
          r.cues.toLocaleString('vi-VN'),
          r.chars.toLocaleString('vi-VN'),
          r.doubtful,
          r.seconds == null ? '–' : clock(r.seconds * 1000).slice(3),
        ].map((x) => el('td', '', String(x))),
      );
      grid.append(line);
    }
    return grid;
  }
  function scene(s, rows) {
    const box = el('article'),
      play = el('button', 'time', '▶ ' + clock(s.a) + ' – ' + clock(s.b));
    const here = localSession.movie?.name === fileName(film) && ready();
    play.disabled = !here;
    play.title = here ? 'Nghe đoạn này' : 'Mở đúng phim để nghe';
    play.onclick = () => {
      stopAt = s.b + 300;
      p.currentTime = Math.max(0, s.a / 1000 - 0.3);
      p.play().catch(() => tell('Không phát được đoạn này.'));
    };
    const list = el('dl');
    if (s.answer != null) list.append(el('dt', '', 'Đáp án'), el('dd', 'answer', s.answer || '(không có lời)'));
    rows.forEach((r, i) =>
      list.append(el('dt', '', options.label(r.asr) || 'Model không rõ'), el('dd', '', s.texts[i] || '–')),
    );
    list.lang = spokenLanguage();
    box.append(play, list);
    return box;
  }
  async function run() {
    const ticket = ++serial,
      ids = [...$('evalVersions').querySelectorAll('input:checked')].map((x) => x.value),
      answer = $('evalAnswer').value || null;
    try {
      const start = range('evalFrom') ?? 0,
        end = range('evalTo');
      $('evalRun').disabled = true;
      tell('Đang so sánh…');
      const result = await api('evaluate', { ids: ids.filter((x) => x !== answer), answer, start, end });
      if (ticket !== serial) return;
      $('evalResult').replaceChildren(table(result.rows, !!answer));
      $('evalScenes').replaceChildren(
        el('h3', '', 'Những đoạn các model nghe khác nhau nhiều nhất'),
        ...result.scenes.map((s) => scene(s, result.rows)),
      );
      tell(
        answer
          ? 'Sai ký tự càng thấp càng tốt. Số đo chỉ đúng trong khoảng bạn đã nghe và sửa.'
          : 'Chưa có đáp án nên đây chỉ là mức các model giống nhau, không phải độ chính xác.',
      );
    } catch (err) {
      if (ticket === serial) tell(err.message);
    } finally {
      if (ticket === serial) $('evalRun').disabled = false;
    }
  }
  $('openEvaluation').onclick = open;
  $('evalRun').onclick = run;
  $('evalClose').onclick = () => dialog.close();
  dialog.onclose = () => {
    serial++;
    p.pause();
    stopAt = null;
  };
})();
