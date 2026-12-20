'use strict';
/* Light or dark. Loaded before the page is drawn, so it never flashes the other one.
   The port changes with every start, which localStorage would take for another site.
   A cookie does not look at the port. */
const theme = (() => {
  const root = document.documentElement,
    system = matchMedia('(prefers-color-scheme: dark)');
  const saved = /(?:^|; )theme=(light|dark)/.exec(document.cookie)?.[1] || '';
  const dark = () => (root.dataset.theme ? root.dataset.theme === 'dark' : system.matches);
  function show() {
    const label = 'Đổi sang giao diện ' + (dark() ? 'sáng' : 'tối'),
      button = document.getElementById('themeToggle');
    button.setAttribute('aria-label', label);
    button.title = label;
    button.classList.toggle('dark', dark());
    for (const b of document.querySelectorAll('#themeChoice button'))
      b.setAttribute('aria-pressed', String(b.value === (root.dataset.theme || '')));
  }
  /* An empty choice follows Windows. */
  function choose(value) {
    if (value) root.dataset.theme = value;
    else delete root.dataset.theme;
    document.cookie = 'theme=' + value + '; path=/; SameSite=Strict; max-age=' + (value ? 31536000 : 0);
    show();
  }
  if (saved) root.dataset.theme = saved;
  document.addEventListener('DOMContentLoaded', () => {
    document.getElementById('themeToggle').onclick = () => choose(dark() ? 'light' : 'dark');
    for (const b of document.querySelectorAll('#themeChoice button')) b.onclick = () => choose(b.value);
    show();
  });
  system.onchange = show;
  return { choose };
})();
