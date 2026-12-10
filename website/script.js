'use strict';

const toggle = document.getElementById('motion-toggle');
const recorder = document.getElementById('recorder');
const label = document.getElementById('motion-label');
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

function stopMotion() {
  recorder.classList.remove('is-playing');
  toggle.setAttribute('aria-pressed', 'false');
  label.textContent = 'Animate waveform';
}

toggle.hidden = reducedMotion.matches;
toggle.addEventListener('click', () => {
  const playing = toggle.getAttribute('aria-pressed') !== 'true';
  recorder.classList.toggle('is-playing', playing);
  toggle.setAttribute('aria-pressed', String(playing));
  label.textContent = playing ? 'Pause animation' : 'Animate waveform';
});

reducedMotion.addEventListener('change', () => {
  stopMotion();
  toggle.hidden = reducedMotion.matches;
});

document.addEventListener('visibilitychange', () => {
  if (document.hidden) stopMotion();
});
