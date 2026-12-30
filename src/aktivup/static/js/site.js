// Сайт работает и без этого файла. Здесь только удобства.
document.documentElement.classList.add('js');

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
  const refresh = () => {
    if (total) total.textContent = `${(price * (Number(input.value) || 1)).toLocaleString('fr').replace(/\s/g, '\u00a0')}\u00a0֏`;
  };
  const step = (sign, delta, label) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = sign;
    button.setAttribute('aria-label', label);
    button.addEventListener('click', () => {
      input.value = Math.min(Number(input.max), Math.max(1, (Number(input.value) || 1) + delta));
      spoken.textContent = input.value;
      refresh();
    });
    return button;
  };
  box.append(step('−', -1, input.dataset.less), input, step('+', 1, input.dataset.more), spoken);
  if (input.autofocus) input.focus(); // при переносе в новый блок поле теряет фокус
  input.addEventListener('input', refresh);
});

// галерея: нажатое фото становится большим, первое занимает его место
document.querySelectorAll('[data-gallery]').forEach((gallery) => {
  const tiles = [...gallery.children];
  const picture = (tile) => tile.querySelector('img');
  const own = new Map(tiles.map((tile) => [tile, { name: tile.className, sizes: picture(tile).sizes }]));
  gallery.addEventListener('click', (event) => {
    const chosen = event.target.closest('button');
    if (!chosen) return;
    const big = chosen.classList.contains('big') ? tiles[0] : chosen;
    tiles.forEach((tile) => {
      const place = own.get(tile === big ? tiles[0] : tile === tiles[0] ? big : tile);
      tile.className = place.name;
      picture(tile).sizes = place.sizes; // иначе увеличенное фото осталось бы маленьким файлом
      tile.setAttribute('aria-pressed', tile === big);
    });
    big.scrollIntoView({ block: 'nearest' });
  });
});
