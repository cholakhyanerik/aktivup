// Сайт работает и без этого файла. Здесь только удобства.
document.documentElement.classList.add('js');

// ---------- движение ----------
// Само оно описано в site.css, здесь только его начало. Кто просит покоя, тому ничего не прячем и не двигаем
const moves = matchMedia('(prefers-reduced-motion: no-preference)');
const move = (node, frames, options) => {
  if (moves.matches) node.animate(frames, { easing: 'cubic-bezier(.16, 1, .3, 1)', ...options });
};

// то, что ниже экрана, ждёт прокрутки. Прячет только этот код, поэтому без него всё видно сразу
const PARTS = '.hikes > li, .news > li, .how li, .range';
const reveal = (node) => { // сразу и целиком, без движения, даже если оно уже началось
  node.classList.remove('wait', 'go');
  node.getAnimations({ subtree: true }).forEach((motion) => motion.cancel());
  node.querySelectorAll('data').forEach((number) => { number.textContent = number.value; });
};
if (moves.matches) {
  const late = new Set(); // рисунку вершин мало показаться краем: он ждёт, пока видно почти половину
  const seen = new IntersectionObserver((entries) => {
    const together = new Map(); // сколько соседей показалось за этот раз: каждый следующий ждёт предыдущего
    entries.forEach(({ target, isIntersecting, intersectionRatio, boundingClientRect }) => {
      const enough = isIntersecting && intersectionRatio >= (late.has(target) ? 0.4 : 0);
      if (!enough && boundingClientRect.bottom > 0) return; // а мимо чего уже пролистали, то открываем
      seen.unobserve(target);
      const before = together.get(target.parentNode) ?? 0;
      together.set(target.parentNode, before + 1);
      if (before) target.classList.add(`after-${Math.min(before, 5)}`);
      target.classList.replace('wait', 'go');
    });
  }, { rootMargin: '0px 0px -8%', threshold: [0, 0.4] });
  // Пока ничего не нарисовано, спрятать можно и рисунок вершин, который виден сразу: он не мигнёт.
  // Горы растут при открытии, а если виден только пустой верх рисунка, то когда до них дойдёт прокрутка
  const painted = performance.getEntriesByType('paint').length > 0;
  document.querySelectorAll(PARTS).forEach((node) => {
    const { top, height } = node.getBoundingClientRect();
    const picture = node.matches('.range');
    if (top < innerHeight && (painted || !picture)) return;
    if (picture && (innerHeight - top) / height < 0.3) late.add(node);
    node.classList.add('wait');
    seen.observe(node);
  });
  window.addEventListener('beforeprint', () => document.querySelectorAll(PARTS).forEach(reveal));
  document.addEventListener('focusin', (event) => {
    const node = event.target.closest(PARTS);
    if (node && event.target.matches(':focus-visible')) reveal(node);
  });
}

// Пока идёт переход, браузер не отдаёт странице нажатий мышью. Поэтому нажатие заканчивает его и доходит до цели
const passOn = (event) => {
  const target = document.elementFromPoint(event.clientX, event.clientY)?.closest('a, button, summary, input, select, label');
  if (!target || target.contains(event.target)) return; // палец попадает куда надо и сам
  target.focus();
  target.dispatchEvent(new MouseEvent('click', event)); // с теми же Ctrl и Shift
};
document.addEventListener('pointerdown', () => {
  document.removeEventListener('click', passOn); // прошлое нажатие могло кончиться без click
  if (!document.activeViewTransition) return;
  document.activeViewTransition.skipTransition();
  document.addEventListener('click', passOn, { once: true });
});
// браузер постарше переход умеет, а прервать его не даёт: нажатия терялись бы, поэтому там страницы меняются сразу
const passages = 'activeViewTransition' in document;
if (!passages) document.querySelector('[data-passage]')?.remove();

// Фото новости растёт только на пути к ней самой. Между главной и списком новостей оно летело бы отдельно от карточки
window.addEventListener('pageswap', (event) => {
  const next = event.activation?.entry?.url;
  document.querySelectorAll('.news img').forEach((photo) => {
    photo.style.viewTransitionName = photo.closest('li').querySelector('a').href === next ? '' : 'none';
  });
});

// высота вершины досчитывается до своего числа, когда появляется подпись
const count = (number) => {
  const start = performance.now();
  number.classList.add('counting');
  number.style.width = `${number.offsetWidth + 1}px`; // подпись не дрожит, пока цифр меньше
  const tick = (now) => {
    const left = 1 - Math.min(1, Math.max(0, now - start) / 800); // кадр мог начаться раньше, чем мы
    const running = left > 0 && number.closest('.go');
    number.textContent = running ? Math.round(number.value * (1 - left ** 4)) : number.value;
    if (running) { requestAnimationFrame(tick); return; }
    number.classList.remove('counting');
    number.style.width = '';
  };
  tick(start);
};
document.querySelectorAll('.range a').forEach((label) => {
  label.addEventListener('transitionstart', () => count(label.querySelector('data')), { once: true });
});

// новое число приезжает на место старого: при + снизу, при − сверху
const roll = (node, old, sign) => {
  if (!moves.matches) return;
  const ghost = document.createElement('span');
  ghost.className = 'ghost';
  ghost.textContent = old;
  ghost.setAttribute('aria-hidden', 'true');
  node.parentNode.querySelectorAll('.ghost').forEach((other) => other.remove()); // нажимают быстро
  node.after(ghost);
  Object.assign(ghost.style, {
    left: `${node.offsetLeft}px`, top: `${node.offsetTop}px`, width: `${node.offsetWidth}px`, height: `${node.offsetHeight}px`,
  });
  const [above, below] = [{ translate: '0 -100%', clipPath: 'inset(100% 0 0)' }, { translate: '0 100%', clipPath: 'inset(0 0 100%)' }];
  const here = { translate: '0 0', clipPath: 'inset(0)' };
  move(node, [sign > 0 ? below : above, here], { duration: 300 });
  move(ghost, [here, sign > 0 ? above : below], { duration: 300, fill: 'forwards' });
  setTimeout(() => ghost.remove(), 300);
};

// меню на телефоне
const burger = document.querySelector('.burger');
const toggleMenu = (open) => {
  burger.setAttribute('aria-expanded', open);
  document.getElementById('menu').classList.toggle('open', open);
};
burger.addEventListener('click', () => toggleMenu(burger.getAttribute('aria-expanded') !== 'true'));
document.addEventListener('keydown', (event) => {
  if (event.key !== 'Escape') return;
  if (burger.getAttribute('aria-expanded') === 'true') { toggleMenu(false); burger.focus(); }
  document.querySelectorAll('.cal[open]').forEach((menu) => { menu.open = false; });
});

// открыт только один список календарей, нажатие мимо его закрывает
document.addEventListener('click', (event) => {
  document.querySelectorAll('.cal[open]').forEach((menu) => { if (!menu.contains(event.target)) menu.open = false; });
});

// «Что нового»: после обновления открывается само, кому и когда, решает сервер. Старый браузер такого окна не умеет.
// С меню телефона они открываются по очереди, иначе окно закрыло бы его пункты
const changes = document.getElementById('changes');
changes.addEventListener('beforetoggle', (event) => { if (event.newState === 'open') toggleMenu(false); });
burger.addEventListener('click', () => changes.hidePopover?.());
if ('fresh' in changes.dataset) changes.showPopover?.();

// выбор в списке или отметка сразу отправляет форму. Стрелки на клавиатуре меняют закрытый список на каждом
// шаге, поэтому тогда ждём, пока человек уйдёт со списка: показанное и отправленное всегда совпадают
document.querySelectorAll('[data-submit]').forEach((control) => {
  let stepping = false;
  let changed = false;
  control.addEventListener('keydown', (event) => {
    const opens = event.altKey || ['Enter', ' ', 'F4'].includes(event.key);
    stepping = control.matches('select') && !opens;
  });
  control.addEventListener('pointerdown', () => { stepping = false; });
  control.addEventListener('change', () => {
    if (stepping) changed = true;
    else control.form.requestSubmit();
  });
  control.addEventListener('blur', () => { if (changed) control.form.requestSubmit(); });
});

// вопрос перед удалением и отменой
document.querySelectorAll('[data-confirm]').forEach((button) => {
  button.addEventListener('click', (event) => { if (!confirm(button.dataset.confirm)) event.preventDefault(); });
});

// копирование текста заявки; у ссылки на Instagram чат откроется следом
document.querySelectorAll('[data-copy]').forEach((control) => {
  control.addEventListener('click', async () => {
    const source = document.querySelector(control.dataset.copy);
    try {
      await navigator.clipboard.writeText(source.textContent);
      if (control.dataset.copied) control.textContent = control.dataset.copied;
      move(control, { scale: [0.85, 1.08, 1] }, { duration: 450 });
      move(source, { scale: [1, 1.02, 1] }, { duration: 450 });
    } catch {
      getSelection().selectAllChildren(source); // буфер недоступен: выделяем, чтобы скопировали вручную
    }
  });
});

document.querySelectorAll('[data-print]').forEach((button) => {
  button.addEventListener('click', () => print());
});

// Фото уменьшаем до отправки: из гор по слабой связи десять мегабайт не дошли бы. Место съёмки при этом тоже
// остаётся в телефоне. Что браузер не умеет открыть, уходит как есть
const lighter = async (file) => {
  if (file.size < 500_000) return file;
  try {
    const source = await createImageBitmap(file, { imageOrientation: 'from-image' });
    const scale = Math.min(1, 2000 / Math.max(source.width, source.height));
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(source.width * scale);
    canvas.height = Math.round(source.height * scale);
    const pen = canvas.getContext('2d');
    pen.fillStyle = '#fff'; // прозрачное иначе стало бы чёрным
    pen.fillRect(0, 0, canvas.width, canvas.height);
    pen.imageSmoothingQuality = 'high';
    pen.drawImage(source, 0, 0, canvas.width, canvas.height);
    source.close(); // память телефона нужна следующему фото
    const small = await new Promise((done) => { canvas.toBlob(done, 'image/jpeg', 0.85); });
    return small && small.size < file.size ? new File([small], 'photo.jpg', { type: small.type }) : file;
  } catch {
    return file;
  }
};
document.querySelectorAll('[data-photos]').forEach((input) => {
  const status = document.createElement('p');
  status.className = 'note';
  status.setAttribute('role', 'status');
  input.after(status);
  let choice = 0; // какой по счёту выбор: пока готовим одни фото, человек мог взять другие
  let work = null;
  let waiting = false;
  let sent = 0; // когда форма ушла: второе нажатие за полминуты добавило бы те же фото ещё раз
  const refuse = (reason) => { // пусто: всё в порядке, форму можно отправить
    input.setCustomValidity(reason);
    status.textContent = reason;
  };
  const prepare = async (files, mine) => {
    const ready = new DataTransfer();
    for (const [index, file] of files.entries()) {
      status.textContent = input.dataset.shrinking.replace('{n}', index + 1).replace('{all}', files.length);
      ready.items.add(await lighter(file));
      if (mine !== choice) return;
    }
    input.files = ready.files;
    const size = [...ready.files].reduce((sum, file) => sum + file.size, 0);
    refuse(size > Number(input.dataset.mb) * 1024 ** 2 ? input.dataset.heavy : '');
    work = null;
  };
  input.addEventListener('change', () => {
    const files = [...input.files];
    const tooMany = files.length > Number(input.dataset.photos);
    refuse(tooMany ? input.dataset.many : '');
    choice += 1;
    work = tooMany || !files.length ? null : prepare(files, choice);
  });
  input.form.addEventListener('submit', async (event) => {
    if (!work) {
      if (!input.files.length) return;
      if (Date.now() - sent < 30_000) event.preventDefault();
      else sent = Date.now();
      status.textContent = input.dataset.sending;
      return;
    }
    event.preventDefault();
    if (waiting) return;
    waiting = true;
    while (work) await work;
    waiting = false;
    input.form.requestSubmit(event.submitter);
  });
  window.addEventListener('pageshow', (event) => {
    if (event.persisted) { status.textContent = ''; sent = 0; }
  }); // вернулись кнопкой «Назад»
});

// кнопки − и + у числа мест, сумма считается на ходу
document.querySelectorAll('[data-stepper]').forEach((input) => {
  const total = input.form.querySelector('[data-total]');
  const price = Number(input.form.dataset.price);
  const box = document.createElement('div');
  box.className = 'stepper';
  const spoken = document.createElement('span'); // новое число для тех, кто слушает страницу
  spoken.className = 'trap';
  spoken.setAttribute('role', 'status');
  input.replaceWith(box);
  const refresh = (sign) => {
    if (!total) return;
    const old = total.textContent;
    total.textContent = `${(price * (Number(input.value) || 1)).toLocaleString('fr').replace(/\s/g, '\u00a0')}\u00a0֏`;
    if (sign) roll(total, old, sign);
  };
  const step = (sign, delta, label) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = sign;
    button.setAttribute('aria-label', label);
    button.addEventListener('click', () => {
      const old = input.value;
      input.value = Math.min(Number(input.max), Math.max(1, (Number(input.value) || 1) + delta));
      spoken.textContent = input.value;
      const changed = old !== input.value;
      if (changed) roll(input, old, delta);
      refresh(changed ? delta : 0);
    });
    return button;
  };
  box.append(step('−', -1, input.dataset.less), input, step('+', 1, input.dataset.more), spoken);
  if (input.autofocus) input.focus(); // при переносе в новый блок поле теряет фокус
  input.addEventListener('input', () => refresh());
  window.addEventListener('pageshow', () => refresh()); // «Назад» вернул число мест, а сумма осталась от одного
});

// галерея: нажатое фото становится большим, первое занимает его место
document.querySelectorAll('[data-gallery]').forEach((gallery) => {
  const tiles = [...gallery.children];
  const picture = (tile) => tile.querySelector('img');
  const own = new Map(tiles.map((tile) => [tile, { name: tile.className, sizes: picture(tile).sizes }]));
  const arrange = (big, behavior) => {
    tiles.forEach((tile) => {
      const place = own.get(tile === big ? tiles[0] : tile === tiles[0] ? big : tile);
      tile.className = place.name;
      picture(tile).sizes = place.sizes; // иначе увеличенное фото осталось бы маленьким файлом
      tile.setAttribute('aria-pressed', tile === big);
    });
    big.scrollIntoView({ block: 'nearest', behavior });
  };
  let last = null;
  gallery.addEventListener('click', (event) => {
    const chosen = event.target.closest('button');
    if (!chosen) return;
    const big = chosen.classList.contains('big') ? tiles[0] : chosen;
    const same = big.classList.contains('big'); // первое фото и так на большом месте
    if (same || !moves.matches || !passages) { arrange(big); return; }
    // Имена нужны только на время перехода и только тем плиткам, которые видно. Остальная страница в нём не участвует
    const flying = tiles.filter((tile, index) => {
      const { top, bottom } = tile.getBoundingClientRect();
      return !index || tile === big || (bottom > 0 && top < innerHeight);
    });
    const name = (on) => {
      document.documentElement.style.viewTransitionName = on ? 'none' : '';
      tiles.forEach((tile) => { tile.style.viewTransitionName = ''; });
      if (!on) return;
      flying.forEach((tile, index) => { tile.style.viewTransitionName = `tile-${index}`; });
      big.style.viewTransitionName = 'chosen';
    };
    name(true);
    const passage = document.startViewTransition(() => arrange(big, 'instant'));
    last = passage;
    passage.ready.catch(() => {}); // прервали новым нажатием, это не ошибка
    passage.finished.finally(() => { if (last === passage) name(false); }); // за это время могли нажать другое
  });
});
