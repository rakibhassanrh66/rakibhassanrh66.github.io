// Panel motion: binary rain, pointer light on glass, counting numbers, phone menu.
(() => {
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const nav = document.querySelector('.menu'), page = document.querySelector('.main > .content');
  const slide = (open) => {
    document.body.classList.toggle('menu-open', open);
    nav.setAttribute('aria-expanded', open);
    nav.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
    if (page) page.inert = open;
  };
  nav?.addEventListener('click', () => slide(!document.body.classList.contains('menu-open')));
  document.querySelector('.main')?.addEventListener('click', (e) => { if (document.body.classList.contains('menu-open') && !e.target.closest('#nav-sidebar')) slide(false); });
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && nav && document.body.classList.contains('menu-open')) { slide(false); nav.focus(); } });
  matchMedia('(min-width: 768px)').addEventListener('change', () => nav && slide(false));
  document.querySelector('.dock [aria-current]')?.scrollIntoView({ block: 'nearest' });

  // Long forms become tabs, one per section. A section with an error opens first.
  const form = document.querySelector('.change-form #content-main form');
  const parts = form ? [...form.querySelectorAll(':scope > div > fieldset.module, :scope > div > .inline-group')] : [];
  if (parts.length > 2) {
    const bar = Object.assign(document.createElement('div'), { className: 'tabs' });
    bar.setAttribute('role', 'tablist');
    const key = `tab:${location.pathname}`;
    const open = (n) => { parts.forEach((p, i) => { p.hidden = i !== n; bar.children[i].setAttribute('aria-selected', i === n); }); sessionStorage.setItem(key, n); bar.children[n].scrollIntoView({ block: 'nearest', inline: 'center' }); };
    parts.forEach((p, i) => {
      const name = p.querySelector('h2')?.textContent.trim() || 'Summary';
      const b = Object.assign(document.createElement('button'), { type: 'button', textContent: name[0].toUpperCase() + name.slice(1) });
      b.setAttribute('role', 'tab');
      if (p.querySelector('.errors, .errorlist')) b.classList.add('wrong');
      b.addEventListener('click', () => open(i));
      bar.append(b);
    });
    parts[0].before(bar);
    const wrong = [...bar.children].findIndex((b) => b.classList.contains('wrong'));
    open(wrong >= 0 ? wrong : Math.min(Number(sessionStorage.getItem(key)) || 0, parts.length - 1));
  }
  // CV entries fold to one line; a new one starts open.
  document.querySelectorAll('.inline-group .inline-related:not(.tabular, .empty-form)').forEach((r) => {
    const title = r.querySelector('h3');
    if (!title) return;
    if (!r.querySelector('.errors')) r.classList.add('folded');
    title.tabIndex = 0;
    title.setAttribute('role', 'button');
    const flip = (e) => { if (e.target.closest('.delete, a')) return; r.classList.toggle('folded'); };
    title.addEventListener('click', flip);
    title.addEventListener('keydown', (e) => { if (['Enter', ' '].includes(e.key)) { e.preventDefault(); flip(e); } });
  });
  document.querySelectorAll('.inline-group .tabular').forEach((t) => { const names = [...t.querySelectorAll('thead th')].map((h) => h.textContent.trim()); t.querySelectorAll('tbody tr').forEach((r) => [...r.children].filter((c) => !c.matches('.original')).forEach((c, i) => { c.dataset.name = names[i] ?? ''; })); });
  // Plain words and icons in lists become small status chips.
  document.querySelectorAll('#result_list td img[alt]').forEach((i) => {
    const yes = i.alt === 'True', bad = i.closest('.field-masked, .field-probe');
    i.replaceWith(Object.assign(document.createElement('span'), { className: 'chip', textContent: yes ? 'Yes' : 'No' }));
    const chip = document.querySelector('#result_list td .chip:not([data-state])');
    if (chip) chip.dataset.state = yes ? (bad ? 'suspicious' : 'ok') : 'none';
  });
  document.querySelectorAll('#result_list :is(.field-verdict, .field-email_check)').forEach((c) => {
    const t = c.textContent.trim();
    if (t && t !== '-') { const chip = Object.assign(document.createElement('span'), { className: 'chip', textContent: t }); chip.dataset.state = t; c.replaceChildren(chip); }
  });
  document.querySelectorAll('#result_list .field-read .chip').forEach((c) => { if (c.textContent === 'No') c.closest('tr').classList.add('unread'); });
  const papers = document.querySelector('.papers');
  if (papers) {
    papers.querySelectorAll('[data-kind]').forEach((b) => b.addEventListener('click', () => {
      papers.querySelectorAll('[data-kind]').forEach((x) => x.setAttribute('aria-selected', x === b));
      papers.querySelectorAll('[data-sheets]').forEach((x) => { x.hidden = x.dataset.sheets !== b.dataset.kind; });
    }));
  }
  addEventListener('pointermove', (e) => {
    const g = e.target.closest?.('.glass');
    if (!g) return;
    const r = g.getBoundingClientRect();
    g.style.setProperty('--mx', `${e.clientX - r.left}px`);
    g.style.setProperty('--my', `${e.clientY - r.top}px`);
    if (!calm && g.matches('.tile')) { g.style.setProperty('--ry', `${((e.clientX - r.left) / r.width - 0.5) * 14}deg`); g.style.setProperty('--rx', `${(0.5 - (e.clientY - r.top) / r.height) * 12}deg`); }
  }, { passive: true });
  const heads = [...document.querySelectorAll('#result_list thead th')].map((h) => h.textContent.trim());
  document.querySelectorAll('#result_list tbody tr').forEach((row, i) => {
    row.style.setProperty('--i', Math.min(i, 20));
    [...row.children].forEach((cell, k) => {
      if (heads[k] && !cell.matches('.action-checkbox, th')) cell.dataset.label = heads[k];
      if (['-', ''].includes(cell.textContent.trim()) && !cell.querySelector('img, input')) cell.classList.add('blank');
    });
  });
  if (calm) return;

  document.querySelectorAll('[data-count]').forEach((el) => {
    const end = Number(el.dataset.count), start = performance.now();
    const step = (t) => {
      const k = Math.min(1, (t - start) / 900);
      el.textContent = Math.round(end * (1 - (1 - k) ** 4));
      if (k < 1) requestAnimationFrame(step);
    };
    if (end) requestAnimationFrame(step);
  });

  const c = Object.assign(document.createElement('canvas'), { id: 'rain' });
  c.setAttribute('aria-hidden', 'true');
  document.body.prepend(c);
  const x = c.getContext('2d'), size = 18;
  let drops = [];
  const fit = () => { c.width = innerWidth; c.height = innerHeight; drops = Array.from({ length: Math.ceil(innerWidth / size) }, () => Math.random() * -60); };
  addEventListener('resize', fit);
  fit();
  let last = 0;
  const rain = (t) => {
    requestAnimationFrame(rain);
    if (document.hidden || t - last < 70) return; // about 14 steps a second is enough for rain
    last = t;
    x.globalCompositeOperation = 'destination-out';
    x.fillStyle = 'rgb(0 0 0 / .09)';
    x.fillRect(0, 0, c.width, c.height);
    x.globalCompositeOperation = 'source-over';
    x.font = `${size - 3}px ShareMono, monospace`;
    x.fillStyle = '#4fe9f1';
    drops.forEach((y, i) => {
      x.fillText(Math.random() > 0.5 ? '1' : '0', i * size, y * size);
      drops[i] = y * size > c.height && Math.random() > 0.96 ? 0 : y + 1;
    });
  };
  requestAnimationFrame(rain);
})();
