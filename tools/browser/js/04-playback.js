// ---------- playback ----------
// Each voice is an 8' principal: a steady organ tone, the fundamental strong with a few softer upper partials,
// with a soft chiff of the octave as each note speaks, in a small room; the low end is trimmed and the melody sits a little forward so
// the four parts stay clear. Each half of a chant is played legato: a voice moves from note to note with no gap
// (a repeated note is re-struck); a double chant breathes between its halves, and a little at each mediant.
let audio = null, playing = null, playId = 0;     // playId: which playback is current, so an old one's timer can't stop a new one
let principal = null, room = null;
// the breaths, in whole notes: rest is the time added before the next phrase, lift how much earlier the note before lets go
const BREATH = {rest: 0.055, lift: 0.04};         // between a double (or quadruple) chant's verses
const CATCH = {rest: 0.0128, lift: 0.0255};         // at a mediant (each quarter of a double, the middle of a single): a lift of the hands
function stopPlay() { playId++; if (playing) { playing.forEach(oscillator => { try { oscillator.stop(); } catch (error) {} }); playing = null; } document.querySelectorAll(".play").forEach(b => b.textContent = "▶ Play"); }
function play(id, btn, shift = 0) {
  const shifted = shift ? Object.fromEntries(Object.entries(CHANTS[id].voices).map(([voice, evs]) => [voice, evs.map(([midi, start, length]) => [midi + shift, start, length])])) : CHANTS[id].voices;
  playVoices(shifted, btn, CHANTS[id].phrases);
}
function playTone(name, btn) { playVoices((PAGE.tones || []).find(tone => tone.name === name).voices, btn); }
// the times of a voice's notes with a breath before each phrase (phrases: when each after the first starts, in whole notes)
function withBreath(evs, phrases) {
  if (!phrases || !phrases.length) return evs;
  const double = phrases.length >= 3, breaths = phrases.map((phrase, i) => ({t: phrase, ...(double && i % 2 === 1 ? BREATH : CATCH)}));   // a quadruple breathes after each verse
  return evs.map(([midi, start, length]) => {
    let shift = 0, remaining = length;
    breaths.forEach(breath => {
      if (start >= breath.t - 1e-6) shift += breath.rest;
      else if (Math.abs(start + length - breath.t) < 1e-6) remaining = Math.max(length / 2, length - breath.lift);
    });
    return [midi, start + shift, remaining];
  });
}
// a voice's notes as slurs: runs of notes each starting as the one before ends (a chord's notes go in runs of their own)
function slurs(evs) {
  const runs = [];
  [...evs].sort((x, y) => x[1] - y[1]).forEach(event => {
    const candidate = runs.find(earlier => { const lastNote = earlier[earlier.length - 1]; return Math.abs(lastNote[1] + lastNote[2] - event[1]) < 1e-6; });
    if (candidate) candidate.push(event); else runs.push([event]);
  });
  return runs;
}
function soundSetup() {
  const amp = [0, 1, .3, .12, .05, .025, .012];   // a round principal: the fundamental, the 2nd and 3rd softly, little above
  principal = audio.createPeriodicWave(new Float32Array(amp.length), new Float32Array(amp));
  const len = Math.floor(audio.sampleRate * 1.2), buf = audio.createBuffer(2, len, audio.sampleRate);   // a small stone room
  for (let channel = 0; channel < 2; channel++) { const samples = buf.getChannelData(channel); for (let i = 0; i < len; i++) samples[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 3); }
  room = buf;
}
function playVoices(voices, btn, phrases = null) {
  if (playing) { const was = btn.textContent.startsWith("■"); stopPlay(); if (was) return; }
  audio = audio || new (window.AudioContext || window.webkitAudioContext)();
  if (!principal) soundSetup();
  const wholeNote = 2.09;                                // seconds per whole note (raise to slow down)
  const t0 = audio.currentTime + 0.1, out = audio.createGain(); out.gain.value = 0.17; out.connect(audio.destination);
  const lowpass = audio.createBiquadFilter(); lowpass.type = "lowpass"; lowpass.frequency.value = 4500; lowpass.Q.value = 0.5;
  const highpass = audio.createBiquadFilter(); highpass.type = "highpass"; highpass.frequency.value = 140; highpass.Q.value = 0.6;    // no boom below the bass's fundamentals
  const lowShelf = audio.createBiquadFilter(); lowShelf.type = "lowshelf"; lowShelf.frequency.value = 300; lowShelf.gain.value = -5;   // and less of the muddy low mid
  const presence = audio.createBiquadFilter(); presence.type = "peaking"; presence.frequency.value = 2500; presence.Q.value = 0.8; presence.gain.value = 0;   // (no added presence: the tone stays round)
  highpass.connect(lowShelf); lowShelf.connect(presence); presence.connect(lowpass);
  const dry = audio.createGain(), wet = audio.createGain(), verb = audio.createConvolver();
  dry.gain.value = 0.85; wet.gain.value = 0.14; verb.buffer = room;
  lowpass.connect(dry); dry.connect(out); lowpass.connect(verb); verb.connect(wet); wet.connect(out);
  const hz = midi => 440 * Math.pow(2, (midi - 69) / 12);   // midi 69 = A4 = 440 Hz
  playing = []; let end = 0;
  Object.entries(voices).forEach(([voice, evs]) => {
    if (voice === "descant") return;
    const level = /^(S|Unison)_/.test(voice) || voice === "chant" ? 1 : /^B_/.test(voice) ? 0.6 : 0.68;   // the tune forward, the bass not heavy
    slurs(withBreath(evs, phrases)).forEach(run => {
      const begin = t0 + run[0][1] * wholeNote, last = run[run.length - 1], stop = t0 + (last[1] + last[2]) * wholeNote;
      end = Math.max(end, stop);
      // the pipe speaks in ~30 ms, holds, and stops in ~30 ms; within a phrase it only changes note
      const gain = audio.createGain(), vol = audio.createGain(); vol.gain.value = level; gain.connect(vol); vol.connect(highpass);
      gain.gain.setValueAtTime(0, begin); gain.gain.linearRampToValueAtTime(1, begin + 0.03);
      const oscillator = audio.createOscillator(); oscillator.setPeriodicWave(principal); oscillator.frequency.setValueAtTime(hz(run[0][0]), begin);
      oscillator.detune.value = (Math.random() - 0.5) * 4;  // pipes are never quite in tune with each other
      // chiff: a soft breath of the octave as the pipe speaks each note
      const chiff = (midi, when) => {
        const click = audio.createOscillator(), clickGain = audio.createGain(); click.frequency.value = hz(midi) * 2;
        clickGain.gain.setValueAtTime(0, when); clickGain.gain.linearRampToValueAtTime(0.18, when + 0.015); clickGain.gain.exponentialRampToValueAtTime(0.001, when + 0.09);
        click.connect(clickGain); clickGain.connect(vol); click.start(when); click.stop(when + 0.1); playing.push(click);
      };
      chiff(run[0][0], begin);
      run.forEach(([midi, start], i) => {
        if (!i) return;
        const when = t0 + start * wholeNote;
        chiff(midi, when);
        if (midi === run[i - 1][0]) {               // the same note again: lift and re-strike it
          gain.gain.setValueAtTime(1, when - 0.05); gain.gain.linearRampToValueAtTime(0.1, when - 0.01); gain.gain.linearRampToValueAtTime(1, when + 0.04);
        } else oscillator.frequency.setValueAtTime(hz(midi), when);   // legato: straight on to the next note, with no slide
      });
      gain.gain.setValueAtTime(1, Math.max(begin + 0.03, stop - 0.03)); gain.gain.linearRampToValueAtTime(0, stop);   // let go cleanly, so a lift is heard
      oscillator.connect(gain); oscillator.start(begin); oscillator.stop(stop + 0.02); playing.push(oscillator);
    });
  });
  btn.textContent = "■ Stop";
  const thisPlay = ++playId;
  setTimeout(() => { if (thisPlay === playId) stopPlay(); }, (end - audio.currentTime + 0.2) * 1000);
}
