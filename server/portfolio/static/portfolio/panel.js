// Panel motion: binary rain, pointer light on glass, counting numbers, phone menu.
(() => {
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const nav = document.querySelector('.menu');
  nav?.addEventListener('click', () => nav.setAttribute('aria-expanded', document.body.classList.toggle('menu-open')));
  addEventListener('pointermove', (e) => {
    const g = e.target.closest?.('.glass');
    if (!g) return;
    const r = g.getBoundingClientRect();
    g.style.setProperty('--mx', `${e.clientX - r.left}px`);
    g.style.setProperty('--my', `${e.clientY - r.top}px`);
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
