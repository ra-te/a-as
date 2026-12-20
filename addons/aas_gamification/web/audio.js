/* a-as Gamification — Crisp Web Audio synth chimes + custom audio override + button tagging */
(function () {
  "use strict";

  if (window.__aasGamification) {
    return;
  }

  let audioCtx = null;
  const audioPool = new Map();

  function getAudioContext() {
    if (!audioCtx) {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return null;
      audioCtx = new Ctx();
    }
    if (audioCtx.state === "suspended") {
      audioCtx.resume().catch(function () {});
    }
    return audioCtx;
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

  function playSynth(rating, volume) {
    const ctx = getAudioContext();
    if (!ctx) return;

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

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", observeBottomBar);
  } else {
    observeBottomBar();
  }

  window.__aasGamification = {
    playRating: function (rating, volume, customSrc) {
      playCustomOrSynth(rating, typeof volume === "number" ? volume : 0.6, customSrc || null);
    },
    tagAnswerButtons: tagAnswerButtons,
  };
})();
