'use strict';
/* The queue, the versions of each film, autosave, and which step comes next. */
const localJobs = (() => {
  const { api, loadLocal } = localSession;
  const list = $('project');
  let jobs = [],
    held = null, // The unfinished step. Until it ends or is cancelled, no other film opens.
    waiting = 0, // How many steps are unfinished, this one included.
    restored = false,
    reviewId = null,
    sheetFilm = null, // The film that the text in the sheet box belongs to.
    loadedSheet = null, // That text as it came from a version, before any edit.
    openAsr = '',
    openedId = '', // The version on screen, so the list can return to it.
    stage = '',
    watching = false,
    auto = null,
    loading = false,
    serial = 0,
    epoch = 0,
    workId = null,
    savedId = null,
    movieId = null,
    saveTimer = 0,
    saving = null;
  const retries = [];
  function message(text, bad = false) {
    $('jobAlert').textContent = text;
    $('jobAlert').classList.toggle('bad', bad);
  }
  const handle = (fn) => async () => {
    try {
      message('');
      await fn();
    } catch (err) {
      message(err.message, true);
    }
  };
  const current = () => jobs.find((j) => j.id === list.value);
  const busy = (j) => ['queued', 'running'].includes(j.state);
  const atWork = () => ['busy', 'stopped'].includes(stage);
  const GUIDE = {
    start: ['Chọn một phim tiếng Nhật hoặc tiếng Anh', 'Máy tự nghe, soạn hồ sơ phim và dịch sang tiếng Việt. Phim gốc được giữ nguyên.'],
    film: ['', 'Máy chép lời rồi soạn hồ sơ phim để bạn duyệt trước khi dịch.'],
    busy: ['Máy đang làm', 'Chờ xong bước này, hoặc hủy để làm phim khác.'],
    stopped: ['Đang dừng', 'Bấm Tiếp tục để làm nốt, hoặc hủy bước này để làm phim khác.'],
    review: ['Duyệt hồ sơ phim', 'Xem ai là ai và cách xưng hô. Sửa chỗ sai rồi dịch.'],
    source: ['Đã có lời gốc', 'Bấm Dịch sang tiếng Việt. Máy soạn hồ sơ phim để bạn duyệt trước.'],
    edit: ['Xem lại và sửa', 'Bấm vào câu để sửa. Xong thì xuất.'],
  };
  /* Listening and the sheet take the first 40 per cent of a film. Subtitles opened from a file
     start at 0, so there the message tells. */
  const translating = (j) =>
    !!j && (j.progress > 40 || /dịch|\d+\/\d+ câu|Đang nạp (?!model chép)/.test(j.message));
  /* One main button at a time. Which one follows from what is open. */
  function flow() {
    const movie = localSession.movie,
      // A step that did not start from the open lines leaves them on screen.
      large = held && (auto || !data.length),
      translated = data.some((x) => x.vi.trim() || x.full.trim() || !x.ja.trim());
    const next = reviewId
      ? 'review'
      : large
        ? busy(held)
          ? 'busy'
          : 'stopped'
        : data.length
          ? translated
            ? 'edit'
            : 'source'
          : movie
            ? 'film'
            : 'start';
    const [title, hint] = GUIDE[next];
    $('flowTitle').textContent = title || movie.name;
    $('flowHint').textContent = hint;
    for (const [id, when] of [
      ['start', 'start'],
      ['transcribe', 'film'],
      ['translate', 'source'],
      ['approveSheet', 'review'],
      ['exportOpen', 'edit'],
    ])
      $(id).hidden = next !== when;
    $('pickVideo').hidden = next === 'start';
    $('trackCard').hidden = next !== 'film' || movie.audio.length < 2;
    $('retranscribe').hidden = !movie || !(data.length || next === 'stopped');
    $('sheetTitle').textContent = next === 'film' ? 'Ghi chú về phim (không bắt buộc)' : 'Hồ sơ phim';
    $('sheetNote').textContent =
      next === 'film'
        ? 'Biết trước điều gì thì ghi vào đây, máy sẽ dùng làm căn cứ khi soạn hồ sơ.'
        : next === 'review'
          ? 'Xưng hô sai ở đây sẽ sai cả phim'
          : next === 'edit'
            ? 'Sửa xong, dịch lại trong Tùy chọn'
            : '';
    const working = ['busy', 'stopped'].includes(next) ? (held.render ? 3 : translating(held) ? 2 : 1) : 0;
    const at = { start: 0, film: 0, review: 1, source: 1, edit: 2 }[next] ?? working;
    [...$('steps').children].forEach((li, i) => {
      li.className = i < at ? 'past' : '';
      if (i === at) li.setAttribute('aria-current', 'step');
      else li.removeAttribute('aria-current');
    });
    document.body.dataset.step = next;
    document.body.classList.toggle('empty', !data.length);
    const moved = next !== stage;
    stage = next;
    if (moved) arrange();
  }
  /* With two columns there is room for the whole sheet, and the questions about it stand by
     the lines they ask about. In one column the sheet folds, and its questions are in it. */
  const wide = matchMedia('(min-width: 1101px)');
  function arrange() {
    $('sheetCard').open = wide.matches || ['film', 'review'].includes(stage);
    if (wide.matches) $('cueBar').after($('reviewSheet'));
    else promptBox.before($('reviewSheet'));
  }
  wide.onchange = arrange;
  function changeSource() {
    const movie = localSession.movie;
    // Cues kept for another film continue in a draft of their own.
    if (movieId !== (movie?.id ?? null)) workId = null;
    movieId = movie?.id ?? null;
    if (movie && promptBox.value.trim()) {
      if (sheetFilm && sheetFilm !== movie.name && !localSession.keeping) setSheetAside();
      else sheetFilm = movie.name;
    }
    paint();
    const select = $('track');
    select.replaceChildren(
      new Option(
        movie?.audio.length ? 'Chọn luồng tiếng' : 'Phim không có tiếng',
        '',
      ),
    );
    movie?.audio.forEach((name, i) => select.add(new Option(name, String(i))));
    select.value = movie?.track ?? '';
    lock();
    flow();
  }
  function setSheetAside() {
    previousPrompt = promptBox.value;
    promptBox.value = '';
    sheetFilm = loadedSheet = null;
    updatePrompt('Đã cất hồ sơ của phim trước để không lẫn sang phim này.');
  }
  /* What the user wrote about this film. A sheet that a version brought along is not a note:
     sent back as fact, its mistakes would return in every new draft. */
  function notes() {
    const text = promptBox.value;
    return text.trim() === (loadedSheet ?? '').trim() ? '' : text;
  }
  /* Everything that would leave the unfinished step, or start another one beside it. */
  function lock() {
    const on = !!held;
    for (const id of ['project', 'open', 'detach', 'openEvaluation', 'translate', 'rerun'])
      $(id).disabled = on;
    $('pickVideo').disabled = $('start').disabled = on || !localSession.ready;
    for (const id of ['transcribe', 'retranscribe', 'runModels']) $(id).disabled = on || !$('track').value;
    $('watch').disabled = on && !watching;
    list.title = $('pickVideo').title = on ? 'Chờ bước đang dở xong, hoặc hủy bước đó' : '';
    const redo = on && !(held.cue && busy(held));
    if (redo !== redoLocked) {
      redoLocked = redo;
      updateTools();
    }
  }
  $('track').onchange = lock;
  window.addEventListener('ready', lock);
  /* A film that waits for approval is edited in place, sheet and lines alike. */
  function review(project) {
    reviewId = project?.id ?? null;
    $('reviewSheet').hidden = !project?.checks.length;
    $('sheetChecks').replaceChildren(...(project?.checks || []).map((q) => question(q, project.starts ?? data.map((x) => x.a))));
    flow();
  }
  window.addEventListener('sheet', () => {
    sheetFilm = promptBox.value.trim() ? (localSession.movie?.name ?? sheetFilm) : null;
    if (reviewId) touch();
  });
  window.addEventListener('sourcechange', changeSource);
  changeSource();
  function status() {
    flow();
    lock();
    const j = held;
    list.value = atWork() && !j.render ? j.id : openedId;
    $('projectControls').hidden = !j || atWork();
    // One line takes seconds, so it can only be cancelled.
    $('pauseJob').hidden = !j || !!j.render || (busy(j) && j.cue && !atWork());
    $('dropStep').hidden = !j;
    $('jobError').hidden = !(stage === 'stopped' && j.state === 'error');
    if (!j) {
      $('jobStatus').textContent = '';
      return;
    }
    if (atWork()) work(j);
    $('jobStatus').textContent = $('jobStatus').title = j.name + ' · ' + j.message;
    $('jobStatus').classList.toggle('warning', j.state === 'error');
    $('jobProgress').hidden = !busy(j);
    $('jobProgress').value = j.progress;
    $('pauseJob').textContent = busy(j) ? 'Tạm dừng' : 'Tiếp tục';
    $('pauseJob').classList.toggle('primary', stage === 'stopped');
    $('pauseJob').disabled = $('dropStep').disabled = !!j.stopping;
  }
  /* Progress as rows of seats that fill up. */
  const seats = Array.from({ length: 40 }, () => el('i'));
  $('workSeats').append(...seats);
  function work(j) {
    const [, model, done, all] = /^(.*) · (\d+)\/(\d+) câu$/.exec(j.message) || [],
      count = (n) => Number(n).toLocaleString('vi-VN');
    if (j.state === 'error') $('jobError').textContent = j.message;
    $('workTitle').textContent = !busy(j)
      ? 'Đã dừng'
      : j.stopping
        ? 'Đang dừng lại'
        : model
          ? model + ' đang dịch'
          : j.message;
    $('workDetail').textContent =
      (model ? count(done) + ' trên ' + count(all) + ' câu' : j.name) +
      (waiting > 1 ? ' · còn ' + (waiting - 1) + ' việc nữa' : '');
    $('workPercent').textContent = j.progress + '%';
    $('workSeats').setAttribute('aria-valuenow', j.progress);
    $('workSeats').classList.toggle('bad', j.state === 'error');
    seats.forEach((seat, i) => seat.classList.toggle('on', (i + 1) * 2.5 <= j.progress));
  }
  list.onchange = handle(async () => {
    const id = list.value;
    list.value = openedId;
    if (id && id !== openedId) await openProject(id);
  });
  /* A reload comes back to the version that was open. */
  function remembered(id) {
    openedId = id;
    if (id) sessionStorage.setItem('open', id);
    else sessionStorage.removeItem('open');
  }
  async function refresh() {
    const ticket = ++serial;
    const result = await api('projects');
    if (ticket !== serial) return;
    watching = !!result.watch;
    options.offer(result.models, result.translators);
    $('watchLabel').textContent = watching ? 'Dừng làm cả thư mục' : 'Làm cả thư mục';
    $('watchInfo').textContent =
      [result.watch, result.notice].filter(Boolean).join(' · ') || 'Tự xếp hàng mọi phim MP4 chưa có phụ đề';
    const labels = {
      queued: 'Chờ',
      running: 'Đang chạy',
      done: 'Xong',
      review: 'Chờ duyệt hồ sơ',
      error: 'Lỗi',
      paused: 'Đã dừng',
    };
    // Two translations of one film differ in who made them.
    const by = (j) => j.state === 'done' && j.translated && options.translator(j.mt);
    const changed =
      jobs.length !== result.jobs.length ||
      result.jobs.some((j, i) => j.id !== jobs[i]?.id || j.state !== jobs[i]?.state);
    const first = !list.options.length;
    jobs = result.jobs;
    const exporting = held?.render;
    // The export dialog shows its own progress. This is for a page that was loaded again.
    held =
      result.render && !$('studio').open
        ? { name: localSession.movie?.name || '', ...result.render, render: true }
        : jobs.find((j) => j.id === result.step) || null;
    waiting = result.waiting;
    if ($('dropDialog').open && held?.id !== dropId) $('dropDialog').close();
    list.hidden = !jobs.length;
    if (changed || first)
      list.replaceChildren(
        new Option('Phim đã làm', ''),
        ...jobs.map(
          (j) =>
            new Option(
              [j.name, j.auto ? 'Bản đang sửa' : by(j) || labels[j.state], j.created]
                .filter(Boolean)
                .join(' · '),
              j.id,
            ),
        ),
      );
    // After a reload, pick up the film that is still being worked on.
    const left = auto && !jobs.some((j) => j.id === auto.id && (busy(j) || ['paused', 'error'].includes(j.state)));
    // With several steps left, follow the next one when the first has ended.
    if ((first || left) && held && !held.render && !data.length) auto = { id: held.id, snapshot: '' };
    if (reviewId && !auto && !loading) {
      const j = jobs.find((x) => x.id === reviewId);
      if (j?.state !== 'review') {
        // Approved or removed from another tab. This one follows.
        clearTimeout(saveTimer);
        dirty = false;
        auto = { id: reviewId, snapshot: snapshot() };
        review(null);
      }
    }
    status();
    if (exporting && !held && !$('studio').open) {
      const { job } = await api('status');
      message(job.state === 'done' ? 'Đã xuất phim. ' + job.path : job.message, job.state === 'error');
    }
    if (!held && !loading && !$('studio').open && !$('loadDialog').open && localSession.ready) {
      if (auto) await arrive();
      else if (!restored && !data.length) {
        const id = sessionStorage.getItem('open');
        if (jobs.some((j) => j.id === id)) await openProject(id);
      }
      restored = true;
    }
    for (const r of [...retries]) {
      const j = jobs.find((x) => x.id === r.id);
      if (loading || (j && j.state !== 'done')) continue;
      retries.splice(retries.indexOf(r), 1);
      if (j) await applyRetry(r);
      else say('Đã hủy dịch lại câu ' + (r.at + 1));
    }
  }
  /* The step this page was waiting for has ended, or was cancelled. */
  async function arrive() {
    const { id, snapshot: before, compare, dropped } = auto,
      j = jobs.find((x) => x.id === id),
      same = before === snapshot() || (!data.length && !promptBox.value.trim());
    auto = null;
    if (dropped) message('Đã hủy bước đang dở.');
    if (!j || (dropped && data.length && j.state !== 'review')) {
      // Back to what was open when the step began.
      const back = sessionStorage.getItem('open');
      if (!data.length && jobs.some((x) => x.id === back)) await openProject(back);
      else status();
    } else if (same) await openProject(id, true, compare);
    else {
      status();
      message('Đã có bản mới. Chọn phim trong danh sách Phim đã làm để mở. Phần bạn đang sửa vẫn được giữ.');
    }
  }
  /* Put one retranslated cue into the open set without reloading it. */
  async function applyRetry(r) {
    const cue = (await api('cues', { id: r.id })).cues[r.at],
      i = data.findIndex((x) => x.uid === r.uid),
      x = data[i];
    if (!x || x.vi !== r.vi || x.full !== r.full || x.ja !== r.ja) {
      message('Câu đã thay đổi trong lúc dịch. Bản dịch mới nằm trong danh sách phiên bản.');
      return;
    }
    if (cue.warning) {
      say('');
      message('Câu ' + (i + 1) + ': ' + cue.warning);
      return;
    }
    if (cue.vi === x.vi && cue.full === x.full) {
      say('Bản dịch lại câu ' + (i + 1) + ' giống bản cũ');
      return;
    }
    const focused = document.activeElement,
      typed = cards[i].contains(focused) && focused.dataset.k;
    remember();
    Object.assign(x, { vi: cue.vi, full: cue.full, warning: '', locked: false });
    // The new words may need the line to stay up longer, as long as it does not meet the next one.
    if (cue.a === x.a) x.b = Math.max(x.b, Math.min(cue.b, (data[i + 1]?.a ?? Infinity) - 100));
    if (x.vi === x.full) openFull.delete(x.uid);
    redraw(i);
    if (typed) cards[i].querySelector('[data-k=' + typed + ']')?.focus({ preventScroll: true });
    touch('Đã dịch lại câu ' + (i + 1));
  }
  /* Edits go to one draft per opened set. Every other version stays as it was. */
  function schedule(ms) {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => save().catch(() => {}), ms);
  }
  async function save() {
    while (saving) await saving.catch(() => {});
    if (!dirty || !data.length) return;
    clearTimeout(saveTimer);
    saving = writeDraft().finally(() => (saving = null));
    return saving;
  }
  async function writeDraft() {
    const ticket = epoch,
      mark = revision,
      film = localSession.movie?.id,
      body = { prompt: promptBox.value, name: base, cues: data };
    try {
      let id = workId;
      if (id) await api('saveDraft', { ...body, id });
      else
        ({ id } = await api('enqueue', {
          ...body,
          mode: 'draft',
          asr: openAsr,
          auto: true,
          sourceId: film,
          track: $('track').value === '' ? null : Number($('track').value),
        }));
      if (ticket !== epoch) return;
      if (!workId && film === localSession.movie?.id) {
        workId = id;
        remembered(id);
        refresh().catch(() => {});
      }
      if (mark === revision) {
        dirty = false;
        savedId = id;
        say('Đã tự lưu ' + new Date().toLocaleTimeString('vi-VN'));
      } else schedule(1500);
    } catch (err) {
      if (ticket === epoch) {
        say('Chưa lưu được · ' + err.message);
        schedule(8000);
      }
      throw err;
    }
  }
  window.addEventListener('edited', () => {
    savedId = null;
    schedule(1500);
  });
  window.addEventListener('savenow', () => save().catch(() => {}));
  window.addEventListener('dataset', () => {
    epoch++;
    workId = savedId = null;
    openAsr = '';
    if (!loading) {
      remembered('');
      list.value = '';
    }
    review(null);
    if (!loading && !localSession.movie && sheetFilm) setSheetAside();
    clearTimeout(saveTimer);
  });
  function snapshot() {
    return JSON.stringify([localSession.movie?.id, base, promptBox.value, data]);
  }
  async function acceptChanges(next) {
    const dialog = $('compare'),
      changes = $('changes');
    changes.replaceChildren();
    for (const [i, c] of next.entries()) {
      const old = data[i];
      if (old.full === c.full && old.vi === c.vi && old.warning === c.warning) continue;
      const row = el('article'),
        pair = el('div', 'fields');
      row.append(el('p', 'original', c.id + ' · ' + c.ja));
      for (const [title, cue] of [
        ['Bản cũ', old],
        ['Bản mới', c],
      ]) {
        const panel = el('div');
        panel.append(el('small', '', title), el('p', '', cue.full));
        if (cue.vi !== cue.full) panel.append(el('small', '', 'Hiện trên phim'), el('p', '', cue.vi));
        if (cue.warning) panel.append(el('small', 'warning', cue.warning));
        pair.append(panel);
      }
      row.append(pair);
      changes.append(row);
    }
    if (!changes.childElementCount) {
      message('Bản dịch lại giống bản đang mở.');
      return false;
    }
    dialog.returnValue = 'old';
    dialog.showModal();
    return new Promise((resolve) =>
      dialog.addEventListener('close', () => resolve(dialog.returnValue === 'new'), { once: true }),
    );
  }
  async function openProject(id, automatic = false, compare = false) {
    if (loading) return;
    loading = true;
    try {
      if (!automatic && dirty) await save().catch(() => {});
      if (!automatic && dirty && !confirm('Bỏ thay đổi chưa lưu và mở phim đã chọn?')) return;
      const { project, session, warning } = await api('openProject', { id });
      const translated = compare && data.some((c) => c.vi || c.full);
      if (translated && !(await acceptChanges(project.cues))) return;
      loadLocal(session);
      if (project.track != null && session.source) {
        $('track').value = String(project.track);
        $('track').onchange();
      }
      data = project.cues;
      base = project.name;
      dirty = false;
      if (promptBox.value !== project.prompt) {
        if (promptBox.value) previousPrompt = promptBox.value;
        promptBox.value = project.prompt;
      }
      loadedSheet = project.notes ? null : project.prompt;
      sheetFilm = project.prompt.trim() ? (localSession.movie?.name ?? 'project ' + project.id) : null;
      updatePrompt();
      $('name').textContent = base;
      const [m, s] = [Math.floor(project.took / 60), project.took % 60];
      $('state').textContent = project.took
        ? options.translator(project.mt) + ' dịch trong ' + (m ? m + ' phút ' : '') + s + ' giây'
        : 'Đã lưu trên máy';
      $('display').value = data.some((x) => x.vi.trim()) ? 'vi' : 'ja';
      const at = automatic && data.length === cards.length ? idx : 0;
      build();
      choose(at);
      savedId = project.id;
      remembered(project.id);
      openAsr = project.asr;
      if (project.auto || project.review) workId = project.id;
      options.recall(project.mt, project.temperature);
      if (project.review) review(project);
      if (warning || !automatic) message(warning);
    } finally {
      loading = false;
      status();
    }
  }
  $('pauseJob').onclick = handle(async () => {
    const j = held;
    if (!j) return;
    try {
      await api(busy(j) ? 'pause' : 'resume', { id: j.id });
      if (!auto && !data.length) auto = { id: j.id, snapshot: snapshot() };
    } finally {
      await refresh();
    }
  });
  /* Cancelling loses work, so the dialog says what goes and what stays. */
  let dropId = '';
  $('dropStep').onclick = () => {
    const j = held;
    if (!j) return;
    dropId = j.id;
    $('dropNote').textContent = j.render
      ? 'Tệp đang xuất dở sẽ bị xóa. Phụ đề vẫn còn nguyên.'
      : j.after === 'review'
        ? 'Các câu vừa dịch sẽ bị xóa. Phim quay về bước duyệt hồ sơ, hồ sơ bạn đã duyệt vẫn còn.'
        : j.after === 'source'
          ? 'Hồ sơ đang soạn sẽ bị bỏ. Lời đã chép vẫn còn.'
          : j.cues
            ? 'Bản đang làm dở sẽ bị xóa. Bản bạn mở trước đó vẫn còn.'
            : 'Phần lời đã chép sẽ bị xóa. Phim gốc được giữ nguyên.';
    $('dropAll').hidden = waiting < 2 || !!j.render;
    $('dropAll').textContent = 'Hủy cả ' + waiting + ' việc';
    $('dropDialog').showModal();
  };
  $('dropDialog').onsubmit = (e) => drop(e.submitter.value);
  const drop = (action) => handle(async () => {
    if (!action || held?.id !== dropId) return;
    if (auto) auto.dropped = true;
    try {
      await api(held.render ? 'cancel' : action, { id: dropId });
    } finally {
      await refresh();
    }
  })();
  $('watch').onclick = handle(async () => {
    await api('watch', { stop: watching, prompt: sheetFilm ? '' : notes(), ...options.speech(), ...options.translation() });
    await refresh();
  });
  async function submit(mode, selection = null, cue = null) {
    if (loading || (held && !cue)) return;
    loading = true;
    const body = {
      mode,
      prompt: ['movie', 'sheet'].includes(mode) ? notes() : promptBox.value,
      name: base,
      sourceId: localSession.movie?.id,
      track: $('track').value === '' ? null : Number($('track').value),
      selection,
      cue: !!cue,
      ...(mode === 'movie' ? options.speech() : { asr: openAsr }),
      ...options.translation(),
    };
    if (mode !== 'movie') body.cues = data;
    if (cue) {
      body.name = (base + ' · câu ' + (idx + 1)).slice(-240);
      body.cues = data.map((x) => (x === cue ? { ...x, locked: false } : x));
    }
    const initial = snapshot();
    try {
      // What is on screen stays a version of its own, to come back to when the step is cancelled.
      if (!cue && !savedId && data.length) {
        dirty = true;
        await save();
      }
      const retry = cue && {
        uid: cue.uid,
        at: idx,
        ja: cue.ja,
        vi: cue.vi,
        full: cue.full,
      };
      const result = await api('enqueue', body);
      if (retry) {
        retries.push({ ...retry, id: result.id });
        say('Đang dịch lại câu ' + (retry.at + 1) + '…');
        await refresh();
        return;
      }
      auto = { id: result.id, snapshot: initial, compare: mode === 'translate' };
      await refresh();
    } finally {
      loading = false;
    }
  }
  $('transcribe').onclick = $('retranscribe').onclick = handle(() => submit('movie'));
  $('translate').onclick = handle(() => submit('sheet'));
  $('approveSheet').onclick = handle(approve);
  async function approve() {
    const id = reviewId;
    if (!id || loading) return;
    loading = true;
    try {
      clearTimeout(saveTimer);
      while (saving) await saving.catch(() => {});
      await api('approve', {
        id,
        prompt: promptBox.value,
        name: base,
        cues: data,
        ...options.translation(),
      });
      dirty = false;
      savedId = id;
      workId = null;
      review(null);
      auto = { id, snapshot: snapshot() };
      say('Đã duyệt hồ sơ, đang dịch');
      await refresh();
    } finally {
      loading = false;
    }
  }
  $('runModels').onclick = handle(async () => {
    const chosen = [...$('asrChoices').querySelectorAll('input:checked')].map((x) => x.value);
    if (!chosen.length) throw Error('Chọn ít nhất một model.');
    $('runModels').disabled = true;
    try {
      await api('enqueue', {
        mode: 'movie',
        speech: chosen.map((choice) => options.speech(choice)),
        translate: false,
        prompt: notes(),
        sourceId: localSession.movie?.id,
        track: Number($('track').value),
      });
    } finally {
      await refresh();
    }
    $('evaluation').close();
    message('Đã xếp hàng ' + chosen.length + ' model. Khi xong, mở lại So sánh model chép lời.');
  });
  $('redoCue').onclick = handle(() => submit('translate', [idx + 1], data[idx]));
  $('rerun').onclick = handle(() => {
    const a = $('firstCue').valueAsNumber,
      b = $('lastCue').valueAsNumber;
    if (!Number.isInteger(a) || !Number.isInteger(b) || a < 1 || b > data.length || a > b)
      throw Error('Kiểm tra khoảng câu muốn dịch.');
    return submit(
      'translate',
      Array.from({ length: b - a + 1 }, (_, i) => a + i),
    );
  });
  window.addEventListener('beforeunload', (e) => {
    if (dirty) {
      e.preventDefault();
      e.returnValue = '';
    }
  });
  async function poll() {
    try {
      if (!loading) await refresh();
    } catch (e) {
      message(e.message, true);
    }
    setTimeout(poll, jobs.some(busy) ? 900 : 2600);
  }
  poll();
  return { all: () => jobs, current };
})();
