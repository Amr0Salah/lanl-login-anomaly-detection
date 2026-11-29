'use strict';

/* ---------- Left menu ---------- */
(() => {
  const sidebar = document.querySelector('.sidebar');
  const menu = document.getElementById('menu');
  const button = document.querySelector('.menu-button');
  const links = [...menu.querySelectorAll('.sub a')];
  const targets = links.map(a => document.getElementById(a.hash.slice(1)));
  const isMobile = () => getComputedStyle(button).display !== 'none';

  // Scroll only the menu, never the page, so the current link stays visible
  function keepVisible(link) {
    if (!link || !menu.clientHeight) return;
    const l = link.getBoundingClientRect(), m = menu.getBoundingClientRect();
    if (l.top < m.top + 40) menu.scrollTop -= m.top + 40 - l.top;
    else if (l.bottom > m.bottom - 40) menu.scrollTop += l.bottom - m.bottom + 40;
  }

  let active = -1;
  function setActive(i) {
    if (i === active) return;
    if (links[active]) links[active].removeAttribute('aria-current');
    active = i;
    if (links[i]) { links[i].setAttribute('aria-current', 'location'); keepVisible(links[i]); }
  }

  // Highlight the last heading that has passed the top part of the screen
  function update() {
    const line = Math.min(180, innerHeight * 0.3);
    let current = -1;
    targets.forEach((t, i) => { if (t && t.getBoundingClientRect().top <= line) current = i; });
    const atBottom = scrollY > 0 && scrollY + innerHeight >= document.documentElement.scrollHeight - 2;
    setActive(atBottom ? links.length - 1 : current);
  }

  // After a menu click, keep that link highlighted until the reader scrolls
  let pinned = false, queued = false;
  const pin = () => {
    const i = links.findIndex(a => a.hash === location.hash);
    pinned = i >= 0;
    if (pinned) setActive(i); else update();
  };
  const unpin = () => { pinned = false; };
  ['wheel', 'touchmove', 'pointerdown'].forEach(e => addEventListener(e, unpin, { passive: true }));
  addEventListener('keydown', e => {
    if (['ArrowUp', 'ArrowDown', 'PageUp', 'PageDown', 'Home', 'End', ' '].includes(e.key)) unpin();
  });
  const refresh = () => {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => { queued = false; if (!pinned) update(); });
  };
  addEventListener('scroll', refresh, { passive: true });
  addEventListener('resize', refresh);
  addEventListener('hashchange', pin);

  // Contents button on small screens
  function setOpen(open) {
    sidebar.classList.toggle('open', open);
    button.setAttribute('aria-expanded', String(open));
    if (open) keepVisible(links[active] || menu.querySelector('[aria-current="page"]'));
  }
  button.addEventListener('click', () => setOpen(!sidebar.classList.contains('open')));
  menu.addEventListener('click', e => {
    const a = e.target.closest('a');
    if (!a) return;
    if (isMobile()) setOpen(false);
    if (a.hash && a.hash === location.hash) pin();
  });
  addEventListener('keydown', e => {
    if (e.key === 'Escape' && sidebar.classList.contains('open')) { setOpen(false); button.focus(); }
  });
  document.addEventListener('click', e => { if (!sidebar.contains(e.target)) setOpen(false); });

  keepVisible(menu.querySelector('[aria-current="page"]'));
  pin();
})();

/* ---------- Charts ---------- */
(() => {
  const tip = document.getElementById('tip');

  function attachTip(el, text) {
    el.tabIndex = 0;
    el.setAttribute('role', 'img');
    el.setAttribute('aria-label', text);
    const show = () => {
      tip.textContent = text;
      tip.hidden = false;
      const r = el.getBoundingClientRect(), t = tip.getBoundingClientRect();
      tip.style.left = Math.max(8, Math.min(innerWidth - t.width - 8, r.left + r.width / 2 - t.width / 2)) + 'px';
      tip.style.top = Math.max(8, r.top - t.height - 24) + 'px';
    };
    const hide = () => { tip.hidden = true; };
    el.addEventListener('pointerenter', show);
    el.addEventListener('focus', show);
    el.addEventListener('pointerleave', hide);
    el.addEventListener('blur', hide);
  }
  addEventListener('scroll', () => { tip.hidden = true; }, { passive: true });

  function addBar(parent, value, max, cls, text, label) {
    const slot = document.createElement('div');
    const bar = document.createElement('div');
    slot.className = 'slot';
    bar.className = 'bar ' + cls;
    bar.style.height = (value / max * 100) + '%';
    if (label) {
      const e = document.createElement('em');
      e.textContent = label;
      bar.append(e);
    }
    slot.append(bar);
    parent.append(slot);
    attachTip(slot, text);
  }

  function columns(el, { values, start = 0, name, unit, digits = 2, weekend = false, all = false }) {
    const max = Math.max(...values), min = Math.min(...values);
    values.forEach((v, i) => {
      const labelled = all || i === values.indexOf(max) || i === values.indexOf(min);
      addBar(el, v, max, weekend && i % 7 >= 5 ? 'm' : 'c', `${name} ${i + start}: ${v.toFixed(digits)} ${unit}`,
        labelled ? v.toFixed(Math.min(digits, 1)) : '');
    });
  }

  function grouped(el, { categories, names, values, digits = 0 }) {
    const classes = names.length === 1 ? ['c'] : ['a', 'b', 'c'];
    categories.forEach((category, i) => {
      const group = document.createElement('div');
      const cols = document.createElement('div');
      const label = document.createElement('span');
      group.className = 'group';
      cols.className = 'cols';
      label.textContent = category;
      names.forEach((name, j) => addBar(cols, values[j][i], 100, classes[j],
        `${name}, ${category}: ${values[j][i]}%`, values[j][i].toFixed(digits) + '%'));
      group.append(cols, label);
      el.append(group);
    });
  }

  document.querySelectorAll('[data-chart]').forEach(el => {
    const config = JSON.parse(el.dataset.chart);
    (config.type === 'columns' ? columns : grouped)(el, config);
  });
})();
