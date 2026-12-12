// 首页留言板：点「留言」，一张便签浮到页面上；谁都可以写，署名或匿名，写下的所有人都能看到。
// 页面上会出现的字都写在便签的 data-* 里，这里不放文案，构建时裁字体才数得到它们。
(() => {
  const sheet = document.getElementById('feedback');
  if (!sheet || !sheet.showModal || !window.fetch) return;
  const API = '/__syl/feedback', LIMIT = 500;
  const root = document.documentElement, say = sheet.dataset, { still } = SylNext;
  const find = (name) => sheet.querySelector(name);
  const form = find('.fb-form'), text = form.elements.text, name = form.elements.name;
  const send = find('.fb-send'), count = find('.fb-count'), note = find('.fb-note'), body = find('.fb-body');
  const list = find('.fb-list'), state = find('.fb-state'), retry = state.querySelector('button'), more = find('.fb-more'), total = find('.fb-all span');
  const blank = document.getElementById('fb-item').content.firstElementChild;
  let oldest = 0, shown = 0, busy = false, sending = false, quiet = 0;

  // 刚刚、几分钟前、几小时前，再早就写日期。
  function when(seconds) {
    const date = new Date(seconds * 1000), ago = Date.now() / 1000 - seconds;
    if (ago < 60) return say.just;
    if (ago < 3600) return Math.floor(ago / 60) + say.minutes;
    if (ago < 86400) return Math.floor(ago / 3600) + say.hours;
    const day = (date.getMonth() + 1) + say.month + date.getDate() + say.day;
    return date.getFullYear() === new Date().getFullYear() ? day : date.getFullYear() + say.year + day;
  }

  // 留言只当文字放进页面，从不当标记。
  function line(message, fresh) {
    const item = blank.cloneNode(true), who = item.querySelector('.fb-who'), time = item.querySelector('time');
    who.textContent = message.name || say.anon;
    who.classList.toggle('is-anon', !message.name);
    time.dateTime = new Date(message.time * 1000).toISOString();
    time.textContent = when(message.time);
    item.querySelector('.fb-text').textContent = message.text;
    if (fresh) item.classList.add('is-new');
    return item;
  }

  function tell(words, bad) {
    clearTimeout(quiet);
    note.textContent = words || say.hint;
    note.classList.toggle('is-bad', !!bad);
    if (words) quiet = setTimeout(tell, 6000);
  }
  const status = (words, again) => { state.hidden = !words; state.querySelector('span').textContent = words || ''; retry.hidden = !again; };
  const counted = () => {
    const length = [...text.value].length;
    count.textContent = length + '/' + LIMIT;
    send.disabled = sending || !text.value.trim() || length > LIMIT;
  };

  // 每次打开都重新取最新的一页；「再看一些」接着往前取。
  async function load(older) {
    if (busy) return;
    busy = true; more.hidden = true;
    try {
      const response = await fetch(API + (older && oldest ? '?before=' + oldest : ''), { headers: { Accept: 'application/json' } });
      if (!response.ok) throw response.status;
      const page = await response.json();
      if (!older) { list.textContent = ''; shown = 0; }
      for (const message of page.messages) { list.appendChild(line(message)); oldest = message.id; }
      shown += page.messages.length;
      total.textContent = page.total;
      more.hidden = !page.more;
      status(shown ? '' : say.none);
    } catch (problem) {
      more.hidden = !shown || !oldest;
      status(say.lost, true);
    }
    busy = false;
  }

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (sending) return;
    if (!text.value.trim()) { tell(say.empty, true); text.focus(); return; }
    sending = true; counted(); tell(say.sending);
    try {
      const response = await fetch(API, { method: 'POST', headers: { 'Content-Type': 'application/json' },
                                           body: JSON.stringify({ name: name.value, text: text.value }) });
      const answer = await response.json().catch(() => ({}));
      if (!response.ok) throw answer.error;
      text.value = '';
      list.prepend(line(answer, true));
      shown += 1; total.textContent = (+total.textContent || 0) + 1;
      status('');
      tell(say.sent);
      body.scrollTo({ top: 0, behavior: still.matches ? 'auto' : 'smooth' });
    } catch (code) {
      tell((typeof code === 'string' && say[code]) || say.lost, true);
    }
    sending = false; counted();
  });
  text.addEventListener('input', counted);
  text.addEventListener('keydown', (event) => { if (event.key === 'Enter' && (event.metaKey || event.ctrlKey)) form.requestSubmit(); });
  retry.addEventListener('click', () => load(shown > 0));
  more.addEventListener('click', () => load(true));

  // 开和关。浮着便签时，底下的页面不跟着滚。
  function open() {
    if (sheet.open) return;
    root.style.setProperty('--fb-bar', (innerWidth - root.clientWidth) + 'px');
    root.classList.add('fb-on');
    sheet.classList.remove('is-leaving');
    sheet.showModal();
    body.scrollTop = 0;
    tell(); counted(); load();
  }
  function close() {
    if (!sheet.open || sheet.classList.contains('is-leaving')) return;
    if (still.matches) return sheet.close();
    sheet.classList.add('is-leaving');
    setTimeout(() => sheet.close(), 200);
  }
  sheet.addEventListener('close', () => { sheet.classList.remove('is-leaving'); root.classList.remove('fb-on'); });
  sheet.addEventListener('cancel', (event) => { event.preventDefault(); close(); });
  find('.fb-close').addEventListener('click', close);
  // 点便签外面关掉；从输入框里拖选文字拖到外面不算。
  let pressed = null;
  sheet.addEventListener('pointerdown', (event) => { pressed = event.target; });
  sheet.addEventListener('click', (event) => { if (event.target === sheet && pressed === sheet) close(); });
  for (const opener of document.querySelectorAll('.fb-open')) opener.addEventListener('click', open);
  root.classList.add('fb-ready');

  // 右下角的按钮：首屏有那只手，页尾有另一只，中间才浮出来。
  const fab = document.querySelector('.fb-fab'), hero = document.querySelector('.hero'), finale = document.querySelector('.finale');
  let queued = 0;
  function place() {
    queued = 0;
    fab.classList.toggle('is-on', hero.getBoundingClientRect().bottom < innerHeight * .45 && finale.getBoundingClientRect().top > innerHeight - 40);
  }
  const look = () => { if (!queued) queued = requestAnimationFrame(place); };
  addEventListener('scroll', look, { passive: true });
  addEventListener('resize', look);
  look();
})();
