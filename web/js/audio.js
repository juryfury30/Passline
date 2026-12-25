/* Passline Sound Engine — Studio-warm Web Audio API synthesis.
 * Zero external audio files required:
 *  - Signature hospitality chimes (order placed, confirmed, ready for pickup, completed)
 *  - Ambient light bistro jazz lounge (Rhodes chords, upright bass, soft brush swing)
 */

let _ctx = null;
let _masterGain = null;
let _musicGain = null;
let _sfxGain = null;
let _jazzTimer = null;
let _jazzStep = 0;

export const audioState = {
  musicOn: localStorage.getItem('pl_jazz_on') === 'true',
  sfxOn: localStorage.getItem('pl_sfx_on') !== 'false',
  volume: Number(localStorage.getItem('pl_jazz_vol') || '0.28'),
};

function ensureCtx() {
  if (!_ctx) {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return null;
    _ctx = new AudioCtx();
    _masterGain = _ctx.createGain();
    _masterGain.gain.value = 1.0;
    _masterGain.connect(_ctx.destination);

    _musicGain = _ctx.createGain();
    _musicGain.gain.value = audioState.volume * 0.42;
    _musicGain.connect(_masterGain);

    _sfxGain = _ctx.createGain();
    _sfxGain.gain.value = 0.24;
    _sfxGain.connect(_masterGain);
  }
  if (_ctx.state === 'suspended') {
    _ctx.resume().catch(() => {});
  }
  return _ctx;
}

function playTone(freq, start, dur, type = 'sine', peak = 0.35, target = _sfxGain) {
  const ctx = ensureCtx();
  if (!ctx || !target) return;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, start);
  gain.gain.setValueAtTime(0.0001, start);
  gain.gain.linearRampToValueAtTime(peak, start + 0.015);
  gain.gain.exponentialRampToValueAtTime(0.0001, start + dur);
  osc.connect(gain);
  gain.connect(target);
  osc.start(start);
  osc.stop(start + dur + 0.03);
}

/* ===== Signature Event Sound Effects ===== */
export function soundOrderPlaced() {
  if (!audioState.sfxOn) return;
  const ctx = ensureCtx();
  if (!ctx) return;
  const t = ctx.currentTime;
  // Warm ascending Cmaj9 marimba chime
  [523.25, 659.25, 783.99, 987.77].forEach((f, i) => {
    playTone(f, t + i * 0.08, 0.55, 'triangle', 0.28, _sfxGain);
    playTone(f * 2, t + i * 0.08, 0.25, 'sine', 0.08, _sfxGain);
  });
}

export function soundOrderConfirmed() {
  if (!audioState.sfxOn) return;
  const ctx = ensureCtx();
  if (!ctx) return;
  const t = ctx.currentTime;
  // Crisp warm two-note glass confirmation
  playTone(659.25, t, 0.32, 'sine', 0.32, _sfxGain);
  playTone(880.0, t + 0.11, 0.48, 'sine', 0.3, _sfxGain);
  playTone(1318.5, t + 0.11, 0.22, 'triangle', 0.08, _sfxGain);
}

export function soundOrderReady() {
  if (!audioState.sfxOn) return;
  const ctx = ensureCtx();
  if (!ctx) return;
  const t = ctx.currentTime;
  // Classic restaurant brass pass bell double-ring
  [0, 0.26].forEach((offset) => {
    playTone(1174.66, t + offset, 0.9, 'sine', 0.32, _sfxGain);
    playTone(2349.32, t + offset, 0.45, 'sine', 0.12, _sfxGain);
    playTone(3520.0, t + offset, 0.2, 'sine', 0.05, _sfxGain);
  });
}

export function soundServiceBell() {
  if (!audioState.sfxOn) return;
  const ctx = ensureCtx();
  if (!ctx || !_sfxGain) return;
  const t = ctx.currentTime;

  // Brief metallic striker transient (plunger hitting the brass dome)
  const clickLen = Math.floor(ctx.sampleRate * 0.015);
  const buffer = ctx.createBuffer(1, clickLen, ctx.sampleRate);
  const data = buffer.getChannelData(0);
  for (let i = 0; i < clickLen; i++) {
    data[i] = (Math.random() * 2 - 1) * Math.exp(-i / (clickLen * 0.22));
  }
  const noise = ctx.createBufferSource();
  noise.buffer = buffer;
  const bp = ctx.createBiquadFilter();
  bp.type = 'bandpass';
  bp.frequency.setValueAtTime(5200, t);
  bp.Q.setValueAtTime(2.5, t);
  const clickGain = ctx.createGain();
  clickGain.gain.setValueAtTime(0.45, t);
  noise.connect(bp);
  bp.connect(clickGain);
  clickGain.connect(_sfxGain);
  noise.start(t);

  // Inharmonic brass bell partials for an authentic hotel desk "DING!"
  const base = 1864.66; // bright brass bell fundamental (~Bb6)
  const partials = [
    [1.0, 0.42, 2.2],
    [1.004, 0.16, 2.0],  // subtle shimmering beat
    [2.0, 0.18, 1.3],
    [2.76, 0.14, 0.85],
    [4.07, 0.09, 0.5],
    [5.4, 0.05, 0.3],
  ];
  partials.forEach(([ratio, peak, dur]) => {
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(base * ratio, t);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(peak, t + 0.003);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    osc.connect(g);
    g.connect(_sfxGain);
    osc.start(t);
    osc.stop(t + dur + 0.05);
  });
}

let _orderCompletedAudio = null;

export function soundOrderCompleted() {
  if (!audioState.sfxOn) return;
  try {
    if (!_orderCompletedAudio) {
      _orderCompletedAudio = new Audio('/static/audio/order-completed.mp3');
      _orderCompletedAudio.preload = 'auto';
      _orderCompletedAudio.volume = 0.85;
    }
    const clip = _orderCompletedAudio.cloneNode(true);
    clip.volume = _orderCompletedAudio.volume;
    clip.play().catch(() => {});
  } catch {
    const ctx = ensureCtx();
    if (!ctx) return;
    const t = ctx.currentTime;
    [587.33, 739.99, 880.0].forEach((f, i) => {
      playTone(f, t + i * 0.06, 0.55, 'sine', 0.22, _sfxGain);
    });
  }
}

export function soundExpressAlert() {
  if (!audioState.sfxOn) return;
  const ctx = ensureCtx();
  if (!ctx) return;
  const t = ctx.currentTime;
  playTone(987.77, t, 0.18, 'triangle', 0.26, _sfxGain);
  playTone(1318.51, t + 0.1, 0.35, 'triangle', 0.28, _sfxGain);
}

export function soundStepTick() {
  if (!audioState.sfxOn) return;
  const ctx = ensureCtx();
  if (!ctx) return;
  playTone(440, ctx.currentTime, 0.055, 'triangle', 0.1, _sfxGain);
}

/* ===== Warm Light Bistro Jazz Synthesizer ===== */
// Classic smooth ii-V-I-vi lounge progression (Hz): Dm9 -> G13 -> Cmaj9 -> A7b13
const CHORDS = [
  [293.66, 349.23, 440.0, 523.25, 659.25], // Dm9
  [196.0, 329.63, 392.0, 440.0, 493.88],   // G13
  [261.63, 329.63, 392.0, 493.88, 587.33], // Cmaj9
  [220.0, 277.18, 349.23, 392.0, 466.16],  // A7b13
  [174.61, 261.63, 329.63, 392.0, 440.0],  // Fmaj9
  [164.81, 246.94, 293.66, 392.0, 493.88], // Em7
  [293.66, 349.23, 440.0, 523.25, 659.25], // Dm9
  [196.0, 293.66, 349.23, 440.0, 523.25],  // G9sus4
];
const BASS = [
  [146.83, 174.61, 164.81, 130.81],
  [98.0, 123.47, 130.81, 146.83],
  [130.81, 164.81, 196.0, 185.0],
  [110.0, 138.59, 146.83, 155.56],
  [87.31, 110.0, 130.81, 146.83],
  [82.41, 98.0, 110.0, 123.47],
  [146.83, 130.81, 110.0, 103.83],
  [98.0, 110.0, 123.47, 138.59],
];
const MELODY_POOL = [523.25, 587.33, 659.25, 698.46, 783.99, 880.0, 987.77];

function playRhodesChord(freqs, start, dur) {
  const ctx = ensureCtx();
  if (!ctx || !_musicGain) return;
  const filter = ctx.createBiquadFilter();
  filter.type = 'lowpass';
  filter.frequency.setValueAtTime(1150, start);
  filter.frequency.exponentialRampToValueAtTime(480, start + dur);
  filter.connect(_musicGain);

  freqs.forEach((f, idx) => {
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = idx === 0 ? 'triangle' : 'sine';
    osc.frequency.setValueAtTime(f, start + idx * 0.018); // gentle rolled voicing
    g.gain.setValueAtTime(0.0001, start + idx * 0.018);
    g.gain.linearRampToValueAtTime(0.075, start + idx * 0.018 + 0.06);
    g.gain.exponentialRampToValueAtTime(0.0001, start + dur);
    osc.connect(g);
    g.connect(filter);
    osc.start(start + idx * 0.018);
    osc.stop(start + dur + 0.05);
  });
}

function playBrush(start, accent = false) {
  const ctx = ensureCtx();
  if (!ctx || !_musicGain) return;
  const bufferSize = Math.floor(ctx.sampleRate * 0.07);
  const buffer = ctx.createBuffer(1, bufferSize, ctx.sampleRate);
  const data = buffer.getChannelData(0);
  for (let i = 0; i < bufferSize; i++) data[i] = Math.random() * 2 - 1;
  const noise = ctx.createBufferSource();
  noise.buffer = buffer;

  const hp = ctx.createBiquadFilter();
  hp.type = 'highpass';
  hp.frequency.value = 5400;
  const g = ctx.createGain();
  g.gain.setValueAtTime(accent ? 0.045 : 0.022, start);
  g.gain.exponentialRampToValueAtTime(0.0001, start + (accent ? 0.08 : 0.05));
  noise.connect(hp);
  hp.connect(g);
  g.connect(_musicGain);
  noise.start(start);
}

function scheduleJazzBeat() {
  if (!audioState.musicOn) return;
  const ctx = ensureCtx();
  if (!ctx) return;
  const t = ctx.currentTime + 0.04;
  const bar = Math.floor(_jazzStep / 4) % CHORDS.length;
  const beat = _jazzStep % 4;
  const beatDur = 0.68; // relaxed ~88 BPM bistro swing

  // Soft Rhodes chord on beat 1 (and gentle comping push on beat 3 occasionally)
  if (beat === 0) playRhodesChord(CHORDS[bar], t, beatDur * 3.4);
  else if (beat === 2 && bar % 2 === 1) playRhodesChord(CHORDS[bar].slice(1), t + 0.12, beatDur * 1.6);

  // Walking upright bass on every beat
  playTone(BASS[bar][beat], t, beatDur * 0.9, 'triangle', 0.18, _musicGain);

  // Soft brush ride swing
  playBrush(t, beat === 1 || beat === 3);
  if (beat === 1 || beat === 3) playBrush(t + beatDur * 0.66, false);

  // Occasional warm vibraphone/flute-like single melody phrase
  if ((beat === 0 || beat === 2) && Math.random() < 0.48) {
    const note = MELODY_POOL[(bar * 2 + beat + Math.floor(Math.random() * 3)) % MELODY_POOL.length];
    playTone(note, t + (beat === 2 ? 0.08 : 0.2), beatDur * 1.6, 'sine', 0.065, _musicGain);
  }

  _jazzStep++;
}

export function startJazz() {
  if (_jazzTimer) return;
  audioState.musicOn = true;
  localStorage.setItem('pl_jazz_on', 'true');
  ensureCtx();
  scheduleJazzBeat();
  _jazzTimer = setInterval(scheduleJazzBeat, 680);
}

export function stopJazz() {
  audioState.musicOn = false;
  localStorage.setItem('pl_jazz_on', 'false');
  if (_jazzTimer) {
    clearInterval(_jazzTimer);
    _jazzTimer = null;
  }
}

export function toggleJazz() {
  if (audioState.musicOn && _jazzTimer) {
    stopJazz();
    return false;
  }
  startJazz();
  return true;
}

export function toggleSfx() {
  audioState.sfxOn = !audioState.sfxOn;
  localStorage.setItem('pl_sfx_on', String(audioState.sfxOn));
  if (audioState.sfxOn) soundOrderConfirmed();
  return audioState.sfxOn;
}

export function setMusicVolume(v) {
  audioState.volume = Math.max(0.05, Math.min(1, Number(v)));
  localStorage.setItem('pl_jazz_vol', String(audioState.volume));
  if (_musicGain) _musicGain.gain.value = audioState.volume * 0.42;
}
