// 新版页面共用的动态：统一的帧循环、指针位置，以及进入视野时的出现。
const SylNext = (() => {
  const root = document.documentElement;
  root.classList.add('js');
  const still = matchMedia('(prefers-reduced-motion: reduce)');
  // Reading MediaQueryList.matches in a frame can precede Chrome's change event.
  // Keep the animation loop on the last delivered preference until listeners run.
  let reduced = still.matches;
  // x, y run from -1 to 1 across the viewport and ease toward the real pointer.
  const pointer = { x: 0, y: 0, goalX: 0, goalY: 0 };
  addEventListener('pointermove', (event) => {
    if (event.pointerType === 'touch') return;
    pointer.goalX = event.clientX / innerWidth * 2 - 1; pointer.goalY = event.clientY / innerHeight * 2 - 1;
  }, { passive: true });

  const tasks = new Set();
  let frame = 0, before = 0;
  function tick(now) {
    frame = 0;
    const delta = Math.min(.05, before ? (now - before) / 1000 : .016);
    before = now;
    const ease = reduced ? 1 : Math.min(1, delta * 5);
    pointer.x += (pointer.goalX - pointer.x) * ease; pointer.y += (pointer.goalY - pointer.y) * ease;
    // A task requests the next frame only while it still has motion to draw.
    let moving = false;
    for (const task of tasks) if (task(now / 1000, delta)) moving = true;
    if (moving && !reduced && !document.hidden) frame = requestAnimationFrame(tick);
  }
  const wake = () => {
    if (!frame && tasks.size && !document.hidden) { before = 0; frame = requestAnimationFrame(tick); }
  };
  const onFrame = (task) => { tasks.add(task); wake(); };
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { cancelAnimationFrame(frame); frame = 0; }
    else wake();
  });
  still.addEventListener?.('change', event => { reduced = event.matches; wake(); });
  addEventListener('resize', wake);

  // Reveal once, when the element first comes into view.
  const hidden = document.querySelectorAll('.pop, .rise');
  if (window.IntersectionObserver) {
    const seen = new IntersectionObserver((entries) => {
      // Anything already scrolled past (a restored position, a jump) is shown without waiting.
      for (const entry of entries) if (entry.isIntersecting || entry.boundingClientRect.bottom < 0) { entry.target.classList.add('is-in'); seen.unobserve(entry.target); }
    }, { rootMargin: '0px 0px -7% 0px', threshold: .12 });
    hidden.forEach((element) => seen.observe(element));
    // Only keep the large hand and mascot drawings animated near the viewport.
    const drawings = new IntersectionObserver(entries => {
      for (const entry of entries) entry.target.classList.toggle('out-of-view', !entry.isIntersecting);
    }, { rootMargin: '80px 0px' });
    document.querySelectorAll('.hand, .mascot').forEach(element => drawings.observe(element));
  } else hidden.forEach((element) => element.classList.add('is-in'));

  // A work lights up under a mouse or under keyboard focus, never from a touch (which would leave it stuck on).
  const fine = matchMedia('(hover: hover) and (pointer: fine)');
  for (const tile of document.querySelectorAll('.tile')) {
    const light = (on) => () => tile.classList.toggle('is-lit', on);
    tile.addEventListener('pointerenter', (event) => { if (event.pointerType !== 'touch' && fine.matches) light(true)(); });
    tile.addEventListener('pointerleave', light(false));
    tile.addEventListener('focusin', (event) => { if (event.target.matches(':focus-visible')) light(true)(); });
    tile.addEventListener('focusout', light(false));
  }

  // A touch screen has no hover, so the work passing through the middle of the screen lights up instead:
  // the same crayon loop, hearts and highlighter, sweeping down the list as the reader scrolls.
  const touch = matchMedia('(hover: none), (pointer: coarse)');
  const tiles = [...document.querySelectorAll('.tile')];
  let spot = null, queued = 0;
  function spotlight() {
    queued = 0;
    let best = null;
    if (touch.matches && !reduced) {
      const middle = innerHeight * .5;
      let nearest = innerHeight * .22;
      for (const tile of tiles) {
        const art = tile.querySelector('.tile-art').getBoundingClientRect();
        const distance = Math.abs(art.top + art.height / 2 - middle);
        if (distance < nearest) { nearest = distance; best = tile; }
      }
    }
    if (best === spot) return;
    spot?.classList.remove('is-lit');
    best?.classList.add('is-lit');
    spot = best;
  }
  const look = () => { if (!queued) queued = requestAnimationFrame(spotlight); };
  addEventListener('scroll', look, { passive: true });
  addEventListener('resize', look);
  touch.addEventListener?.('change', look);
  still.addEventListener?.('change', look);
  look();

  return { pointer, onFrame, wake, still, touch };
})();
