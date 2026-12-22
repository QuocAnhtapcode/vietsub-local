'use strict';
/* The options dialog: language, models and temperature. */
const options = (() => {
  let models = [],
    translators = [];
  const label = (id) => models.find((m) => m.id === id)?.label || id || '';
  const translator = (id) => translators.find((m) => m.id === id)?.label.split(' · ')[0] || '';
  const LANGUAGES = { ja: 'Nhật', en: 'Anh' };
  /* Every model with every language it hears, Japanese first. */
  const spoken = () =>
    Object.keys(LANGUAGES).flatMap((lang) =>
      models.filter((m) => m.languages.includes(lang)).map((m) => [m, lang]),
    );
  /* What to ask the server for. Nothing chosen means the film itself decides. */
  function speech(value = $('asr').value) {
    const [lang, asr] = value.split(':');
    return { lang, asr: asr || '' };
  }
  const translation = () => ({ mt: $('mt').value, temperature: temperature() });
  /* Go back to the choices a version was made with. */
  function recall(mt, heat) {
    if (!translators.some((m) => m.id === mt)) return;
    $('mt').value = mt;
    setTemperature(heat);
  }
  function offer(speechModels, translationModels) {
    showModels(speechModels);
    showTranslators(translationModels);
  }
  function showModels(found) {
    if (JSON.stringify(found) === JSON.stringify(models)) return;
    const before = $('asr').value;
    models = found;
    $('asr').replaceChildren(
      new Option('Tự nhận biết', ''),
      ...spoken().map(([m, lang]) => {
        const option = new Option(
          'Tiếng ' + LANGUAGES[lang] + ' · ' + m.label + (m.installed ? '' : ' · chưa tải'),
          lang + ':' + m.id,
        );
        option.disabled = !m.installed;
        return option;
      }),
    );
    $('asr').value = before;
    if ($('asr').selectedIndex < 0) $('asr').value = '';
    $('asrChoices').replaceChildren(
      ...spoken().map(([m, lang]) => {
        const label = el('label', 'check'),
          box = el('input');
        box.type = 'checkbox';
        box.value = lang + ':' + m.id;
        box.checked = m.installed && lang === 'ja';
        box.disabled = !m.installed;
        label.append(box, 'Tiếng ' + LANGUAGES[lang] + ' · ' + m.label + (m.installed ? '' : ' · chưa tải'));
        return label;
      }),
    );
  }
  function showTranslators(found) {
    if (JSON.stringify(found) === JSON.stringify(translators)) return;
    const before = $('mt').value;
    translators = found;
    $('mt').replaceChildren(
      ...found.map((m) => {
        const option = new Option(m.label + (m.installed ? '' : ' · chưa tải'), m.id);
        option.disabled = !m.installed;
        return option;
      }),
    );
    if (before) $('mt').value = before;
    else setTemperature();
  }
  const usual = () => translators.find((m) => m.id === $('mt').value)?.temperature ?? 0.2;
  const decimal = (n) => n.toLocaleString('vi-VN', { maximumFractionDigits: 2 });
  function setTemperature(value) {
    $('temperature').value = value ?? usual();
    temperatureHelp();
  }
  function temperatureHelp() {
    const t = $('temperature').valueAsNumber;
    $('temperatureHelp').textContent =
      'Mặc định của model này là ' + decimal(usual()) + '. ' +
      (t > 0.7
        ? 'Mức đang chọn cho câu đa dạng hơn nhưng dễ thêm ý hoặc đổi xưng hô.'
        : 'Tăng lên nếu muốn câu đa dạng hơn, giảm xuống nếu muốn bám câu gốc.');
  }
  function temperature() {
    const input = $('temperature');
    const t = input.valueAsNumber;
    if (Number.isNaN(t)) setTemperature();
    else if (t < 0 || t > 1.5) setTemperature(Math.min(1.5, Math.max(0, t)));
    return input.valueAsNumber;
  }
  $('temperature').onchange = temperature;
  $('mt').onchange = () => setTemperature();
  $('temperature').oninput = temperatureHelp;
  const more = $('more');
  $('moreOpen').onclick = () => more.showModal();
  $('moreClose').onclick = () => more.close();
  // Everything chosen here happens on the page behind it.
  more.addEventListener('click', (e) => {
    if (e.target === more || e.target.closest('.menu button, #rerun')) more.close();
  });
  return { offer, speech, translation, recall, label, translator };
})();
