'use strict';
/* The connection to the local server, and the film it has open. */
const localSession = (() => {
  let keeping = false,
    movie = null,
    picking = false,
    ready = false;
  async function api(path, payload) {
    const response = await fetch(
      path,
      payload === undefined
        ? { cache: 'no-store' }
        : {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
          },
    );
    if (!response.headers.get('content-type')?.includes('application/json'))
      throw Error('Hãy mở lại run.cmd để kết nối.');
    const obj = await response.json();
    if (!response.ok) throw Error(obj.error || 'Không hoàn tất được yêu cầu.');
    return obj;
  }

  function loadLocal(obj) {
    ready = true;
    $('folder').textContent = obj.outputDir;
    $('aiDevice').textContent = obj.gpu || 'CPU';
    if (!obj.source) {
      if (movie) {
        detach();
        movie = null;
        $('pickVideo').textContent = 'Chọn phim';
        $('modeNote').textContent = '';
      }
      window.dispatchEvent(new Event('sourcechange'));
      return;
    }
    if (movie?.id === obj.source.id) return;
    movie = obj.source;
    detach();
    src = 'source?id=' + encodeURIComponent(movie.id);
    $('pickVideo').textContent = 'Đổi phim';
    $('mediaError').textContent = '';
    $('still').style.display = 'none';
    $('screen').classList.add('live');
    p.hidden = false;
    $('detach').hidden = false;
    p.src = src;
    $('modeNote').textContent =
      movie.width +
      ' × ' +
      movie.height +
      ' · ' +
      stamp(Math.floor(movie.duration * 1000)).slice(0, -4);
    window.dispatchEvent(new Event('sourcechange'));
  }

  async function pickSource() {
    if (picking) return;
    picking = true;
    try {
      await changeFilm();
    } finally {
      picking = false;
    }
  }
  async function changeFilm() {
    const before = movie?.id;
    const clear = !!movie && data.length > 0;
    if (clear && dirty && !confirm('Đổi phim sẽ đóng phụ đề chưa lưu. Tiếp tục?')) return;
    const obj = await api('pick', {});
    if (before === obj.source?.id) return;
    if (clear) {
      data = [];
      dirty = false;
      base = 'subtitles';
      $('name').textContent = '';
      $('state').textContent = '';
      build();
    }
    // Subtitles opened without a film stay, and so does their sheet.
    keeping = data.length > 0;
    try {
      loadLocal(obj);
    } finally {
      keeping = false;
    }
  }
  function error(e) {
    $('jobAlert').textContent = e.message;
  }
  $('detach').onclick = () => api('detach', {}).then(loadLocal).catch(error);
  $('pickVideo').disabled = $('start').disabled = true;
  $('start').onclick = () => $('pickVideo').click();
  api('status')
    .then((obj) => {
      $('pickVideo').onclick = () => pickSource().catch(error);
      loadLocal(obj);
      window.dispatchEvent(new Event('ready'));
    })
    .catch((e) => error(Error('Không kết nối được máy chủ. Hãy mở lại run.cmd. ' + e.message)));
  return {
    api,
    loadLocal,
    get ready() {
      return ready;
    },
    /* The film file changes but the open subtitles stay. */
    get keeping() {
      return keeping;
    },
    get movie() {
      return movie;
    },
  };
})();
