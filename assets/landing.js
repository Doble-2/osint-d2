// Outside the scroll sequence, the static SVG is the master mark.
const story = document.querySelector('.story');
const stage = story.querySelector('.stage');
const art = story.querySelector('.art');
const drawField = window.createField?.(story.querySelector('.field'), art) ?? (() => {});
const intro = story.querySelector('.intro');
const insight = story.querySelector('.insight');
const next = story.querySelector('.legend a');
const paperSpread = document.querySelector('.spread');
const allowMotion = matchMedia('(prefers-reduced-motion: no-preference)');
const motion = matchMedia('(prefers-reduced-motion: no-preference) and (min-height: 620px)');
const clamp = n => Math.min(1, Math.max(0, n));
const ease = n => n * n * (3 - 2 * n);

const phase = (n, start, end) => ease(clamp((n - start) / (end - start)));
let frame, previousTime, progress, waveStart;

function renderStory(time) {
  frame = null;
  if (!motion.matches) return drawField(0);
  const bounds = story.getBoundingClientRect();
  const height = stage.offsetHeight;
  const target = clamp(-bounds.top / Math.max(1, bounds.height - height));
  const entry = clamp(1 - paperSpread.getBoundingClientRect().top / height);
  const wasAtTop = progress === 0;

  // Smooth wheel ticks without taking control of the browser's scroll position.
  if (time === undefined || bounds.bottom <= 0 || Math.abs(target - progress) < .001) {
    progress = target;
    previousTime = undefined;
  } else {
    const elapsed = previousTime === undefined ? 16 : time - previousTime;
    progress += (target - progress) * (1 - Math.exp(-elapsed / 55));
    previousTime = time;
    queueStory();
  }

  const aligned = progress >= .47;
  const solid = phase(progress, .73, .86);
  // Gentle ambient wave while the hero is visible, pausing off-screen or in hidden tabs.
  const now = time ?? performance.now();
  if (waveStart == null) waveStart = now;
  const heroVisible = bounds.bottom > 0 && solid < 1 && !document.hidden;
  const wave = heroVisible ? Math.max(1e-4, (now - waveStart) / 6200) : 0;
  if (heroVisible) queueStory();
  if (solid < 1) drawField(phase(progress, 0, .73), wave);
  if (wasAtTop && progress === 0 && time !== undefined) return;
  if (story.classList.contains('aligned') !== aligned) {
    story.classList.toggle('aligned', aligned);
    next.setAttribute('href', aligned ? '#example' : '#alignment');
    intro.setAttribute('aria-hidden', String(aligned));
    insight.setAttribute('aria-hidden', String(!aligned));
  }
  story.style.setProperty('--leave', phase(progress, .31, .46));
  story.style.setProperty('--enter', phase(progress, .47, .61));
  story.style.setProperty('--shift', phase(progress, .35, .66));
  story.style.setProperty('--mark', solid);
  story.style.setProperty('--progress', progress);
  paperSpread.style.setProperty('--unfold', ease(clamp((entry - .1) / .78)));
}

function queueStory() {
  if (!frame) frame = requestAnimationFrame(renderStory);
}
function setMotion() {
  cancelAnimationFrame(frame);
  frame = waveStart = progress = undefined;
  story.classList.toggle('animated', motion.matches);
  if (motion.matches) renderStory();
  else {
    drawField(0);
    story.classList.remove('aligned');
    intro.removeAttribute('aria-hidden');
    insight.setAttribute('aria-hidden', 'true');
    next.setAttribute('href', '#alignment');
    for (const el of [art, story, paperSpread]) el.removeAttribute('style');
  }
}
motion.addEventListener('change', setMotion);
window.addEventListener('scroll', () => { if (motion.matches) queueStory(); }, {passive: true});
window.addEventListener('resize', queueStory);
document.addEventListener('visibilitychange', () => { if (!document.hidden && motion.matches) queueStory(); });
setMotion();

const menu = document.querySelector('#menu');
menu.addEventListener('click', event => {
  if (event.target.closest('a')) menu.hidePopover();
});

const paper = document.querySelector('#paper');
const reportImage = paper.querySelector('img');
const download = document.querySelector('.download');
const screenLink = document.querySelector('#screen');
const caption = document.querySelector('figcaption span');
const preview = document.querySelector('#preview');
const previewBody = preview.querySelector('.preview-body');
const previewImage = previewBody.querySelector('img');
const zoom = preview.querySelector('.zoom-preview');
const currentCase = () => document.querySelector('[data-case][aria-pressed=true]');
let page = 1;
let requestedPage = 1;
let pendingPage;

function select(group, update) {
  const buttons = document.querySelectorAll('[data-' + group + ']');
  for (const button of buttons) {
    button.addEventListener('click', () => {
      if (button.getAttribute('aria-pressed') === 'true') return;
      for (const item of buttons) item.setAttribute('aria-pressed', String(item === button));
      update(button);
    });
  }
}

function showImage(image, direction = 0) {
  turnPage(previewImage, direction);
  previewBody.classList.remove('zoom');
  zoom.setAttribute('aria-pressed', 'false');
  previewBody.scrollTo(0, 0);
  previewImage.src = image.src;
  previewImage.alt = image.alt;
}

// In the stack, fan the top sheet off while the next page rises straight from the deck.
// The enlarged reader keeps its straight, edge-to-edge page turn.
function turnPage(image, direction) {
  const host = image.parentElement;
  host.querySelector('.page-turn')?.remove();
  if (host === paper) {
    image.getAnimations().forEach(animation => animation.cancel());
    paper.classList.remove('shuffle-fwd', 'shuffle-back');
  }
  if (!allowMotion.matches || !direction || !image.naturalWidth) return;
  const sheet = document.createElement('div');
  const forward = direction > 0;
  sheet.className = host === paper ? (forward ? 'page-turn out' : 'page-turn back') : 'page-turn';
  sheet.setAttribute('aria-hidden', 'true');
  sheet.style.setProperty('--sheet', 'url("' + image.src + '")');
  sheet.style.setProperty('--side', forward ? -1 : 1);
  if (host === paper) {
    void paper.offsetWidth;
    paper.classList.add(forward ? 'shuffle-fwd' : 'shuffle-back');
    image.animate(forward ? [
      {transform: 'translate(4%, 2%) rotate(9deg) scale(.95)', filter: 'brightness(.93)'},
      {transform: 'translate(1%, .5%) rotate(2deg) scale(.99)', filter: 'brightness(.98)', offset: .62},
      {transform: 'none', filter: 'none'}
    ] : [
      {transform: 'translate(calc(-1 * var(--fan-x)), -3%) rotate(-12deg) scale(.95)', opacity: 0},
      {transform: 'translate(calc(-.42 * var(--fan-x)), -2%) rotate(-5deg) scale(.985)', opacity: 1, offset: .3},
      {transform: 'none', opacity: 1}
    ], {duration: 520, easing: 'cubic-bezier(.22,.8,.24,1)'});
  }
  image.after(sheet);
  const cleanup = () => {
    sheet.remove();
    if (host === paper && !paper.querySelector('.page-turn')) {
      paper.classList.remove('shuffle-fwd', 'shuffle-back');
    }
  };
  sheet.addEventListener('animationend', cleanup);
  sheet.addEventListener('animationcancel', cleanup);
}

async function showPage(number) {
  requestedPage = Math.min(9, Math.max(1, number));
  updateButtons();
  const src = paper.href.replace('.pdf', '-' + requestedPage + '.webp');
  if (pendingPage?.src === src) return;
  pendingPage = null;
  if (reportImage.src === src) return;

  const incoming = new Image();
  pendingPage = incoming;
  incoming.src = src;
  try {
    await incoming.decode();
  } catch {
    if (pendingPage === incoming) {
      pendingPage = null;
      requestedPage = page;
      updateButtons();
    }
    return;
  }
  // A later click may have requested another page or switched reports.
  if (pendingPage !== incoming) return;
  pendingPage = null;
  displayPage(requestedPage, src);
}

function displayPage(number, src, forcedDirection) {
  const direction = forcedDirection ?? (number - page);
  const inDialog = preview.open && !preview.classList.contains('dashboard');
  turnPage(reportImage, inDialog ? 0 : direction);
  reportImage.src = src;
  if (inDialog) showImage(reportImage, direction);
  page = number;
  for (const pager of document.querySelectorAll('.pager')) {
    pager.querySelector('b').textContent = String(page).padStart(2, '0');
  }
}

function updateButtons() {
  for (const pager of document.querySelectorAll('.pager')) {
    pager.querySelector('[data-step="-1"]').disabled = requestedPage === 1;
    pager.querySelector('[data-step="1"]').disabled = requestedPage === 9;
  }
}

select('case', button => {
  paper.href = new URL(button.dataset.case + '.pdf', paper.href);
  download.href = paper.href;
  pendingPage = null;
  requestedPage = 1;
  updateButtons();
  displayPage(1, paper.href.replace('.pdf', '-1.webp'), 1);
});
// Only highlight a view once its screenshot and the matching features are visible.
const screenImage = screenLink.querySelector('img');
let screenVisible = false;
let pendingTrace = false;
function traceView() {
  if (!screenImage.naturalWidth || screenImage.currentSrc !== screenLink.href) return;
  screenLink.dataset.trace = document.querySelector('[data-view][aria-pressed=true]').dataset.view;
}
function finishViewLoad() {
  const rect = screenLink.getBoundingClientRect();
  if (!pendingTrace && !screenVisible && !(rect.top < innerHeight * .9 && rect.bottom > 0)) return;
  if (pendingTrace && allowMotion.matches) {
    screenImage.animate([{opacity: .72}, {opacity: 1}], {duration: 220, easing: 'ease-out'});
  }
  pendingTrace = false;
  traceView();
}
if ('IntersectionObserver' in window) {
  const observer = new IntersectionObserver(([entry]) => {
    if (entry.intersectionRatio >= .4) {
      screenVisible = true;
      traceView();
    } else if (!entry.isIntersecting) {
      screenVisible = false;
      delete screenLink.dataset.trace;
    }
  }, {threshold: [0, .4]});
  observer.observe(screenLink);
}
screenImage.addEventListener('load', finishViewLoad);
select('view', button => {
  delete screenLink.dataset.trace;
  pendingTrace = true;
  screenLink.href = new URL('dashboard-' + button.dataset.view + '.png', screenLink.href);
  screenImage.src = screenLink.href;
  screenImage.alt = caption.textContent = button.dataset.caption;
  if (allowMotion.matches) {
    caption.animate([{opacity: .35, transform: 'translateY(5px)'}, {opacity: 1, transform: 'none'}], 220);
  }
  if (screenImage.complete && screenImage.naturalWidth && screenImage.currentSrc === screenLink.href) {
    requestAnimationFrame(() => { if (pendingTrace) finishViewLoad(); });
  }
});
const benchSection = document.querySelector('#benchmarks');
const benchPanel = document.querySelector('#bench-panel');
if (benchSection && benchPanel) {
  if ('IntersectionObserver' in window) {
    const benchObserver = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        benchSection.classList.add('revealed');
        benchObserver.disconnect();
      }
    }, {threshold: .2});
    benchObserver.observe(benchSection);
  } else {
    benchSection.classList.add('revealed');
  }
  select('bench', button => {
    benchPanel.dataset.tab = button.dataset.bench;
    if (allowMotion.matches) {
      const active = benchPanel.querySelector('.bench-' + button.dataset.bench);
      active?.animate([{opacity: .3, transform: 'translateY(8px)'}, {opacity: 1, transform: 'none'}], {duration: 240, easing: 'ease-out'});
    }
  });
}
for (const button of document.querySelectorAll('[data-step]')) {
  button.addEventListener('click', () => showPage(requestedPage + Number(button.dataset.step)));
}

// Keep the underlying links usable for modified clicks and browsers without dialogs.
for (const link of [paper, screenLink]) {
  link.addEventListener('click', event => {
    if (!preview.showModal || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const dashboard = link === screenLink;
    preview.classList.toggle('dashboard', dashboard);
    preview.querySelector('#preview-label').textContent = dashboard
      ? document.querySelector('[data-view][aria-pressed=true]').textContent.trim()
      : '@' + currentCase().dataset.case;
    showImage(link.querySelector('img'));
    preview.showModal();
  });
}
preview.querySelector('.close-preview').addEventListener('click', () => preview.close());
preview.addEventListener('close', () => previewBody.querySelector('.page-turn')?.remove());
preview.addEventListener('click', event => {
  if (event.target === preview) preview.close();
  if (event.target !== previewImage && !zoom.contains(event.target)) return;
  previewBody.querySelector('.page-turn')?.remove();
  const x = event.target === previewImage ? event.offsetX / previewImage.width : .5;
  const y = event.target === previewImage ? event.offsetY / previewImage.height : 0;
  const enlarged = previewBody.classList.toggle('zoom');
  zoom.setAttribute('aria-pressed', String(enlarged));
  previewBody.scrollTo(
    x * previewImage.width - previewBody.clientWidth / 2,
    y * previewImage.height - previewBody.clientHeight / 2
  );
});
preview.addEventListener('keydown', event => {
  if (preview.classList.contains('dashboard') || event.altKey || event.metaKey || event.ctrlKey) return;
  if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
    event.preventDefault();
    showPage(requestedPage + (event.key === 'ArrowRight' ? 1 : -1));
  }
});

const copy = document.querySelector('#copy');
const code = document.querySelector('.terminal code');
const copyLabel = copy.querySelector('span');
const original = copyLabel.textContent;
let reset;
copy.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(code.textContent);
    copyLabel.textContent = copy.dataset.done;
  } catch {
    const range = document.createRange();
    range.selectNodeContents(code);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    copyLabel.textContent = copy.dataset.error;
  }
  clearTimeout(reset);
  reset = setTimeout(() => copyLabel.textContent = original, 2600);
});
