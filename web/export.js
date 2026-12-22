'use strict';
/* The export dialog. The server packs films, the page itself writes subtitle files. */
(() => {
  const dlg = $('studio'),
    player = $('expPlayer'),
    clip = $('clip'),
    layer = $('liveText');

  let movie = localSession.movie,
    mode = 'mp4',
    stage = 'live',
    busy = false;
  let startTime = 0,
    fakeTime = 0,
    fakeTick = 0,
    lastName = '',
    currentMedia = '',
    changedName = false;
  const show = (id, yes) => {
    $(id).hidden = !yes;
  };
  const tell = (text, error = false) => {
    $('jobMessage').textContent = text;
    $('jobMessage').classList.toggle('problem', error);
  };
  const clock = (t) => stamp(Math.floor(Math.max(0, t || 0) * 1000)).slice(0, -4);
  const duration = () =>
    movie?.duration ||
    (Number.isFinite(p.duration) ? p.duration : Math.max(30, ...data.map((c) => c.b / 1000)));
  const playing = () => (stage === 'clip' ? clip : player);
  const hasMovie = () => !!(currentMedia && player.readyState >= 1 && !player.error);
  const time = () => (stage === 'clip' ? clip.currentTime : hasMovie() ? player.currentTime : fakeTime);
  const absolute = () => (stage === 'clip' ? startTime + clip.currentTime : time());
  const limit = () => (stage === 'clip' ? clip.duration : duration());
  const getNum = (id) => $(id).valueAsNumber;
  /* A trial starts where the player stands, and never past the last second. */
  const trialStart = () => Math.max(0, Math.min(absolute(), duration() - 1));
  function requestData() {
    const settings = {
      mode,
      lang: $('expLang').value,
      defaultTrack: $('defaultTrack').value,
      start: trialStart(),
      font: $('font').value,
      size: getNum('fontSize'),
      bold: $('bold').checked,
      italic: $('italic').checked,
      color: $('color').value,
      borderColor: $('borderColor').value,
      border: getNum('border'),
      shadow: getNum('shadow'),
      position: $('position').value,
      align: $('align').value,
      margin: getNum('margin'),
      offset: getNum('offset'),
      name: $('resultName').value.trim(),
    };
    return { sourceId: movie?.id, settings, cues: inFilm().map(({ a, b, ja, vi }) => ({ a, b, ja, vi })) };
  }
  function check() {
    for (const input of document.querySelectorAll('#exportFields input[type=number]')) {
      if (input.closest('[hidden]')) continue;
      if (!input.value || !input.checkValidity()) {
        input.closest('details')?.setAttribute('open', '');
        input.focus();
        throw Error(
          'Kiểm tra ' +
            input.parentElement.textContent.trim().toLowerCase() +
            ' (' +
            input.min +
            '–' +
            input.max +
            ').',
        );
      }
    }
  }
  const action = (fn) => async () => {
    try {
      await fn();
    } catch (e) {
      tell(e.message, true);
    }
  };
  function hideTrial() {
    if (stage === 'clip') {
      const old = absolute();
      clip.pause();
      clip.removeAttribute('src');
      clip.load();
      stage = 'live';
      show('clip', false);
      show('closeTrial', false);
      seek(old);
      show('liveText', true);
    }
    show('revealFile', false);
  }
  const { api, loadLocal } = localSession;
  window.addEventListener('sourcechange', () => {
    movie = localSession.movie;
    if (movie && mode === 'sub') mode = 'mp4';
    changedName = false;
    if (dlg.open) setMedia();
  });
  function setMedia() {
    pause();
    hideTrial();
    tell('');
    const name = movie?.name || base;
    if (lastName !== name) changedName = false;
    lastName = name;
    $('sourceName').textContent =
      (src ? name : 'Cảnh minh họa') +
      ' · ' +
      clock(duration()) +
      (movie?.hdr ? ' · HDR' : '') +
      ' · ' +
      inFilm().length +
      ' câu';
    const ratio = (movie?.width || p.videoWidth || 16) / (movie?.height || p.videoHeight || 9);
    $('stage').style.aspectRatio = String(ratio);
    $('stage').style.setProperty('--ratio', String(ratio));
    if (currentMedia !== src) {
      currentMedia = src;
      if (src) player.src = src;
      else {
        player.removeAttribute('src');
        player.load();
      }
    }
    const both = data.some(c=>c.ja.trim());
    for (const opt of $('expLang').options) opt.disabled = !both && opt.value !== 'vi';
    if (!both) $('expLang').value = 'vi';
    const at = Math.min(
      Math.max(0, duration() - 0.01),
      p.readyState >= 1 ? p.currentTime : data[idx].a / 1000,
    );
    fakeTime = at;
    seek(at);
    refresh();
  }
  function changeMode(next) {
    const previous = mode;
    mode = next;
    if (next !== previous) changedName = false;
    invalidate();
  }
  function buttonState() {
    const rows = inFilm(),
      canEncode = !!movie && rows.length > 0 && mode !== 'sub';
    $('finish').disabled = busy || (mode !== 'sub' && !canEncode);
    $('finishNote').textContent = [
      rows.length < data.length ? 'Đang bỏ ' + (data.length - rows.length) + ' câu cần kiểm tra.' : '',
      rows.some((x) => !x.vi.trim()) ? 'Câu chưa dịch sẽ được bỏ qua.' : '',
    ]
      .filter(Boolean)
      .join(' ');
  }
  function refresh() {
    const source = spokenLanguage(),
      mp4 = mode === 'mp4',
      soft = mode === 'soft',
      side = mode === 'sub',
      lang = $('expLang').value;
    for (const b of document.querySelectorAll('#formats button')) {
      b.setAttribute('aria-pressed', String(mode === b.dataset.mode));
      b.disabled = !movie && b.dataset.mode !== 'sub';
    }
    for (const o of $('defaultTrack').options)
      o.disabled = lang !== 'both' && o.value !== 'off' && o.value !== lang;
    if ($('defaultTrack').selectedOptions[0].disabled) $('defaultTrack').value = lang;
    $('margin').disabled = $('position').value === 'middle';
    show('defaultLabel', !side && lang === 'both');
    show('preview30', !side && !!movie && stage !== 'clip');
    show('sideLabel', side);
    show('stylePanel', soft || (side && $('subFormat').value === 'ass'));
    show('nameRow', !side);
    show('destRow', localSession.ready && !side);
    $('modeHelp').textContent = side
      ? lang === 'both'
        ? 'Hai ngôn ngữ hiện cùng lúc, lời gốc ở trên.'
        : ''
      : 'Hình và tiếng giữ nguyên như phim gốc. ' +
        (lang === 'both'
          ? 'Hai ngôn ngữ là hai phụ đề riêng, đổi trong trình phát.'
          : mp4
            ? 'Phụ đề bật tắt được, kiểu chữ do trình phát chọn.'
            : 'Phụ đề bật tắt được.');
    $('finish').textContent = side
      ? 'Tải ' + $('subFormat').value.toUpperCase()
      : soft
        ? 'Xuất MKV'
        : 'Xuất MP4';
    $('extension').textContent = soft ? '.mkv' : '.mp4';
    if (!changedName)
      $('resultName').value =
        lastName.replace(/\.[^.]+$/, '').slice(0, 130) +
        '.' +
        { vi: 'vi', ja: source, both: 'vi-' + source }[lang];
    show('launchHint', !movie);
    if (stage === 'live') $('stageTitle').textContent = hasMovie() ? '' : 'Nền minh họa';
    buttonState();
    draw();
  }
  function invalidate() {
    pause();
    hideTrial();
    tell('');
    refresh();
  }
  function pause() {
    player.pause();
    clip.pause();
    cancelAnimationFrame(fakeTick);
    fakeTick = 0;
    $('playPause').textContent = 'Phát';
  }
  function seek(at) {
    const t = Math.min(Math.max(at, 0), limit() || 0);
    if (stage === 'clip' || hasMovie()) playing().currentTime = t;
    else fakeTime = t;
    draw();
  }
  function draw() {
    const t = time(),
      max = limit() || 0;
    $('scrub').max = max || 1;
    $('scrub').value = t;
    $('timeRead').textContent = clock(t) + ' / ' + clock(max);
    if (stage === 'clip') return;
    const offset = getNum('offset') || 0;
    const at = t * 1000 - offset + 0.1;
    let lang = $('expLang').value;
    if (mode !== 'sub' && lang === 'both') lang = $('defaultTrack').value === 'ja' ? 'ja' : 'vi';
    const text = data
      .filter((x, i) => x.a <= at && x.b > at && !leftOut(i))
      .map((x) => (lang === 'both' ? x.ja + '\n' + x.vi : x[lang]))
      .join('\n');
    layer.textContent = plain(text);
    const scale = $('stage').clientHeight / 1080,
      style = layer.style;
    const simple = mode === 'mp4' || (mode === 'sub' && $('subFormat').value === 'srt');
    const align = simple ? 'bottom' : $('position').value;
    style.fontFamily = simple ? 'Arial' : $('font').value;
    style.fontSize = (simple ? 54 : getNum('fontSize')) * scale + 'px';
    style.color = simple ? 'white' : $('color').value;
    style.fontWeight = $('bold').checked && !simple ? 'bold' : 'normal';
    style.fontStyle = $('italic').checked && !simple ? 'italic' : 'normal';
    style.webkitTextStroke =
      2 * scale * (simple ? 3 : getNum('border')) + 'px ' + (simple ? 'black' : $('borderColor').value);
    const shadow = scale * (simple ? 1 : getNum('shadow'));
    style.textShadow = shadow ? shadow + 'px ' + shadow + 'px 1px #000b' : 'none';
    style.textAlign = simple ? 'center' : $('align').value;
    const m = (simple ? 6 : getNum('margin')) + '%';
    style.bottom = align === 'bottom' ? m : 'auto';
    style.top = align === 'top' ? m : align === 'middle' ? '50%' : 'auto';
    style.transform = align === 'middle' ? 'translateY(-50%)' : 'none';
  }
  function play() {
    if (stage === 'clip' || hasMovie()) {
      playing()
        .play()
        .catch(() =>
          tell(
            'Không phát được trong trình duyệt. Bạn vẫn xuất phim được.',
            true,
          ),
        );
    } else {
      if (fakeTime >= duration()) fakeTime = 0;
      const since = performance.now() - fakeTime * 1000;
      const tick = (now) => {
        fakeTime = Math.min(duration(), (now - since) / 1000);
        draw();
        if (fakeTime >= duration()) {
          pause();
          return;
        }
        fakeTick = requestAnimationFrame(tick);
      };
      fakeTick = requestAnimationFrame(tick);
      $('playPause').textContent = 'Dừng';
    }
  }
  for (const media of [player, clip]) {
    media.ontimeupdate = () => {
      if (playing() === media) {
        draw();
      }
    };
    media.onplay = () => {
      $('playPause').textContent = 'Dừng';
    };
    media.onpause = () => {
      if (playing() === media) $('playPause').textContent = 'Phát';
    };
  }
  player.onloadedmetadata = () => {
    player.currentTime = Math.min(fakeTime, player.duration);
    if (!movie && player.videoHeight) {
      const ratio = player.videoWidth / player.videoHeight;
      $('stage').style.aspectRatio = String(ratio);
      $('stage').style.setProperty('--ratio', String(ratio));
    }
    show('sampleBackground', false);
    show('expPlayer', true);
    refresh();
  };
  player.onerror = () => {
    show('expPlayer', false);
    show('sampleBackground', true);
    $('stageTitle').textContent = 'Nền minh họa';
    if (src) tell('Trình duyệt không phát được phim này. Kéo thanh thời gian rồi bấm Xem thử.', true);
  };
  clip.onloadedmetadata = draw;
  clip.onerror = () => {
    if (stage === 'clip')
      tell('Trình duyệt không đọc được đoạn thử. Bạn vẫn xuất phim được.', true);
  };
  $('playPause').onclick = () => (fakeTick || !playing().paused ? pause() : play());
  $('scrub').oninput = () => seek(getNum('scrub'));
  $('pickDir').onclick = action(async () => {
    loadLocal(await api('pickDir', {}));
  });
  $('revealFile').onclick = action(() => api('reveal', {}));
  $('cancelJob').onclick = action(() => api('cancel', {}));
  $('exportFields').oninput = (e) => {
    if (e.target.id === 'resultName') changedName = true;
    invalidate();
  };
  for (const b of document.querySelectorAll('#formats button'))
    b.onclick = () => changeMode(b.dataset.mode);
  new ResizeObserver(draw).observe($('stage'));

  function lock(on) {
    busy = on;
    for (const id of [
      'closeStudio',
      'preview30',
      'exportFields',
    ])
      $(id).disabled = on;
    show('processing', on);
    buttonState();
  }
  async function render(kind) {
    pause();
    if (kind === 'preview') hideTrial();
    check();
    const payload = requestData();
    if (kind === 'export') payload.settings.start = 0;
    lock(true);
    $('renderProgress').value = 0;
    show('revealFile', false);
    try {
      tell(kind === 'preview' ? 'Đang tạo đoạn thử…' : 'Đang xuất phim…');
      let obj = await api(kind, payload);
      const id = obj.job.id;
      while (obj.job.state === 'running') {
        $('renderProgress').value = obj.job.progress;
        tell(obj.job.message + ' ' + Math.round(obj.job.progress) + '%');
        await new Promise((r) => setTimeout(r, 380));
        obj = await api('status');
        if (id !== obj.job.id) throw Error('Phiên xuất đã thay đổi. Hãy xem thử lại.');
      }
      if (obj.job.state !== 'done') throw Error(obj.job.message);
      if (kind === 'preview') {
        stage = 'clip';
        startTime = payload.settings.start;
        $('stageTitle').textContent = 'Bản thử từ ' + clock(startTime);
        show('preview30', false);
        show('liveText', false);
        show('clip', true);
        show('closeTrial', true);
        clip.src = 'preview?id=' + encodeURIComponent(id);
        tell('Bản thử đã sẵn sàng.');
        play();
      } else {
        tell('Đã xuất phim. ' + obj.job.path);
        show('revealFile', true);
      }
    } finally {
      lock(false);
    }
  }
  $('preview30').onclick = action(() => render('preview'));
  $('closeTrial').onclick = invalidate;
  function saveSide() {
    check();
    const s = requestData().settings,
      ass = $('subFormat').value === 'ass',
      width = Math.round(
        (1080 * (movie?.width || p.videoWidth || 16)) / (movie?.height || p.videoHeight || 9),
      );
    const filename = base + '.' + { vi: 'vi', ja: spokenLanguage(), both: spokenLanguage() + '-vi' }[s.lang] + (ass ? '.ass' : '.srt');
    download(filename, subtitleFile(s, ass, width));
    tell('Đã yêu cầu tải ' + filename);
  }
  $('finish').onclick = action(() => (mode === 'sub' ? saveSide() : render('export')));
  function openStudio() {
    p.pause();
    if (!movie) mode = 'sub';
    dlg.showModal();
    setMedia();
    show('expPlayer', hasMovie());
    show('sampleBackground', !hasMovie());
    dlg.querySelector('.monitor').scrollTop = 0;
    dlg.querySelector('.settings').scrollTop = 0;
  }
  $('exportOpen').onclick = openStudio;
  $('closeStudio').onclick = () => dlg.close();
  dlg.oncancel = (e) => {
    if (busy) e.preventDefault();
  };
  // A second Esc would close the dialog without asking. No control in it may have the focus.
  document.addEventListener('keydown', (e) => {
    if (busy && e.key === 'Escape') e.preventDefault();
  });
  dlg.onclose = () => {
    pause();
    hideTrial();
  };
  window.addEventListener('beforeunload', (e) => {
    if (busy) {
      e.preventDefault();
      e.returnValue = '';
    }
  });
})();
