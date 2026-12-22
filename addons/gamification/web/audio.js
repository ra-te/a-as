/* a-as Gamification — Crisp Web Audio synth chimes + custom audio override + button tagging */
(function () {
  "use strict";

  if (window.__aasGamification) {
    return;
  }

  let audioCtx = null;
  let audioWarmed = false;
  const audioPool = new Map();

  function getAudioContext() {
    if (!audioCtx) {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return null;
      audioCtx = new Ctx();
    }
    return audioCtx;
  }

  function primeAudioSink(ctx) {
    if (audioWarmed) return;
    audioWarmed = true;
    try {
      // Play a short silent buffer (~50 ms) to wake OS audio devices (e.g. Windows WASAPI)
      // before the first audible chime is scheduled.
      const rate = ctx.sampleRate || 44100;
      const frames = Math.max(1, Math.round(rate * 0.05));
      const buf = ctx.createBuffer(1, frames, rate);
      const src = ctx.createBufferSource();
      src.buffer = buf;
      src.connect(ctx.destination);
      src.start(0);
    } catch (_err) {
      // Ignore if context is not yet ready.
    }
  }

  function warmup() {
    const ctx = getAudioContext();
    if (!ctx) return;
    if (ctx.state === "running") {
      primeAudioSink(ctx);
      return;
    }
    ctx.resume().then(function () {
      primeAudioSink(ctx);
    }).catch(function () {});
  }

  function scheduleTone(ctx, dest, opts) {
    const start = ctx.currentTime + (opts.delay || 0);
    const duration = opts.duration || 0.14;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.type = opts.type || "sine";
    osc.frequency.setValueAtTime(opts.freq, start);
    if (opts.endFreq) {
      osc.frequency.exponentialRampToValueAtTime(opts.endFreq, start + duration);
    }

    const peak = Math.max(0.0001, opts.gain || 0.25);
    const attack = opts.attack || 0.008;
    gain.gain.setValueAtTime(0.0001, start);
    gain.gain.linearRampToValueAtTime(peak, start + attack);
    gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);

    osc.connect(gain);
    gain.connect(dest);

    osc.start(start);
    osc.stop(start + duration + 0.02);
  }

  function scheduleSynthNodes(ctx, rating, volume) {
    const master = ctx.createGain();
    master.gain.setValueAtTime(Math.max(0, Math.min(1, volume)), ctx.currentTime);
    master.connect(ctx.destination);

    if (rating === "again") {
      // Soft, muted descending two-tone ("bop-boop") — Duolingo incorrect feel without harshness
      const filter = ctx.createBiquadFilter();
      filter.type = "lowpass";
      filter.frequency.setValueAtTime(850, ctx.currentTime);
      filter.connect(master);

      scheduleTone(ctx, filter, {
        type: "triangle",
        freq: 277.18,
        endFreq: 260,
        delay: 0.0,
        duration: 0.095,
        gain: 0.34,
      });
      scheduleTone(ctx, filter, {
        type: "triangle",
        freq: 207.65,
        endFreq: 188,
        delay: 0.09,
        duration: 0.16,
        gain: 0.36,
      });
      return;
    }

    if (rating === "hard") {
      // Warm neutral step chime (A4 -> B4)
      scheduleTone(ctx, master, {
        type: "sine",
        freq: 440.0,
        delay: 0.0,
        duration: 0.11,
        gain: 0.26,
      });
      scheduleTone(ctx, master, {
        type: "triangle",
        freq: 493.88,
        delay: 0.065,
        duration: 0.13,
        gain: 0.2,
      });
      return;
    }

    if (rating === "good") {
      // Crisp cheerful Duolingo-inspired rising two-note ding (E5 -> A5 + gentle overtone)
      scheduleTone(ctx, master, {
        type: "sine",
        freq: 659.25,
        delay: 0.0,
        duration: 0.13,
        gain: 0.3,
      });
      scheduleTone(ctx, master, {
        type: "triangle",
        freq: 1318.5,
        delay: 0.0,
        duration: 0.08,
        gain: 0.07,
      });
      scheduleTone(ctx, master, {
        type: "sine",
        freq: 880.0,
        delay: 0.075,
        duration: 0.21,
        gain: 0.34,
      });
      scheduleTone(ctx, master, {
        type: "triangle",
        freq: 1760.0,
        delay: 0.075,
        duration: 0.12,
        gain: 0.08,
      });
      return;
    }

    if (rating === "easy") {
      // Sparkly celebratory major triad arpeggio (C5 -> E5 -> G5 -> C6 shimmer)
      scheduleTone(ctx, master, {
        type: "sine",
        freq: 523.25,
        delay: 0.0,
        duration: 0.11,
        gain: 0.25,
      });
      scheduleTone(ctx, master, {
        type: "sine",
        freq: 659.25,
        delay: 0.055,
        duration: 0.12,
        gain: 0.27,
      });
      scheduleTone(ctx, master, {
        type: "sine",
        freq: 783.99,
        delay: 0.11,
        duration: 0.15,
        gain: 0.29,
      });
      scheduleTone(ctx, master, {
        type: "sine",
        freq: 1046.5,
        delay: 0.16,
        duration: 0.24,
        gain: 0.3,
      });
      scheduleTone(ctx, master, {
        type: "triangle",
        freq: 2093.0,
        delay: 0.16,
        duration: 0.14,
        gain: 0.06,
      });
      return;
    }

    if (rating === "show_answer") {
      // Ultra-subtle tactile pop
      scheduleTone(ctx, master, {
        type: "sine",
        freq: 560,
        endFreq: 760,
        delay: 0.0,
        duration: 0.055,
        gain: 0.14,
      });
      return;
    }

    if (rating === "deck_complete") {
      // Uplifting Duolingo-inspired deck completion jingle (C5 -> E5 -> G5 -> warm C6 chord)
      scheduleTone(ctx, master, {
        type: "sine",
        freq: 523.25,
        delay: 0.0,
        duration: 0.12,
        gain: 0.25,
      });
      scheduleTone(ctx, master, {
        type: "triangle",
        freq: 1046.5,
        delay: 0.0,
        duration: 0.08,
        gain: 0.05,
      });
      scheduleTone(ctx, master, {
        type: "sine",
        freq: 659.25,
        delay: 0.09,
        duration: 0.13,
        gain: 0.27,
      });
      scheduleTone(ctx, master, {
        type: "sine",
        freq: 783.99,
        delay: 0.18,
        duration: 0.15,
        gain: 0.29,
      });
      // Final resolving C-major chime chord
      scheduleTone(ctx, master, {
        type: "sine",
        freq: 1046.5,
        delay: 0.27,
        duration: 0.44,
        gain: 0.31,
      });
      scheduleTone(ctx, master, {
        type: "sine",
        freq: 659.25,
        delay: 0.27,
        duration: 0.4,
        gain: 0.16,
      });
      scheduleTone(ctx, master, {
        type: "sine",
        freq: 783.99,
        delay: 0.27,
        duration: 0.4,
        gain: 0.15,
      });
      scheduleTone(ctx, master, {
        type: "triangle",
        freq: 1318.51,
        delay: 0.29,
        duration: 0.26,
        gain: 0.06,
      });
    }
  }

  function playSynth(rating, volume) {
    const ctx = getAudioContext();
    if (!ctx) return;

    // Wait for a cold/suspended AudioContext to actually resume before scheduling
    // oscillators, so the very first card after opening Anki never loses its chime.
    if (ctx.state === "running") {
      primeAudioSink(ctx);
      scheduleSynthNodes(ctx, rating, volume);
    } else {
      ctx.resume().then(function () {
        primeAudioSink(ctx);
        scheduleSynthNodes(ctx, rating, volume);
      }).catch(function () {});
    }
  }

  function playCustomOrSynth(rating, volume, customSrc) {
    if (customSrc) {
      try {
        let baseAudio = audioPool.get(customSrc);
        if (!baseAudio) {
          baseAudio = new Audio(customSrc);
          baseAudio.preload = "auto";
          audioPool.set(customSrc, baseAudio);
        }
        // Clone node when already playing so rapid consecutive answers never cut off audio.
        const player = baseAudio.paused ? baseAudio : baseAudio.cloneNode();
        player.volume = Math.max(0, Math.min(1, volume));
        player.currentTime = 0;
        const promise = player.play();
        if (promise && typeof promise.catch === "function") {
          promise.catch(function () {
            playSynth(rating, volume);
          });
        }
        return;
      } catch (_err) {
        // Fall back to crisp Web Audio synthesis.
      }
    }
    playSynth(rating, volume);
  }

  function semanticRating(ease, count) {
    if (count <= 2) return ease <= 1 ? "again" : "good";
    if (count === 3) return ease <= 1 ? "again" : ease === 2 ? "good" : "easy";
    if (ease <= 1) return "again";
    if (ease === 2) return "hard";
    if (ease === 3) return "good";
    return "easy";
  }

  function tagAnswerButtons() {
    const buttons = Array.from(
      document.querySelectorAll('button[data-ease], button[onclick*="ease"]')
    );
    if (!buttons.length) return;

    const count = buttons.length;
    buttons.forEach(function (btn, idx) {
      let ease = parseInt(btn.getAttribute("data-ease") || "", 10);
      if (!ease) {
        const onclick = btn.getAttribute("onclick") || "";
        const m = onclick.match(/ease(\d)/);
        ease = m ? parseInt(m[1], 10) : idx + 1;
      }
      const rating = semanticRating(ease, count);
      if (btn.getAttribute("data-aas-rating") !== rating) {
        btn.setAttribute("data-aas-rating", rating);
      }
    });
  }

  function observeBottomBar() {
    if (!document.body) return;
    tagAnswerButtons();
    const observer = new MutationObserver(tagAnswerButtons);
    observer.observe(document.body, { childList: true, subtree: true });
  }

  function onReady() {
    observeBottomBar();
    warmup();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", onReady);
  } else {
    onReady();
  }

  window.addEventListener("pointerdown", warmup, { once: true, passive: true });
  window.addEventListener("keydown", warmup, { once: true, passive: true });

  window.__aasGamification = {
    playRating: function (rating, volume, customSrc) {
      playCustomOrSynth(rating, typeof volume === "number" ? volume : 0.6, customSrc || null);
    },
    warmup: warmup,
    tagAnswerButtons: tagAnswerButtons,
  };
})();
