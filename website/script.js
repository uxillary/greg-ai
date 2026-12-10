'use strict';

const toggle = document.getElementById('motion-toggle');
const signal = document.getElementById('signal');
const label = document.getElementById('motion-label');
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

function stopMotion() {
  signal.classList.remove('is-playing');
  toggle.setAttribute('aria-pressed', 'false');
  label.textContent = 'Motion off';
}

toggle.hidden = reducedMotion.matches;
toggle.addEventListener('click', () => {
  const playing = toggle.getAttribute('aria-pressed') !== 'true';
  signal.classList.toggle('is-playing', playing);
  toggle.setAttribute('aria-pressed', String(playing));
  label.textContent = playing ? 'Motion on' : 'Motion off';
});

reducedMotion.addEventListener('change', () => {
  stopMotion();
  toggle.hidden = reducedMotion.matches;
});

document.addEventListener('visibilitychange', () => {
  if (document.hidden) stopMotion();
});
