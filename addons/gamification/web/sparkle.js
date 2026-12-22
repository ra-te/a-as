/* Gamification — Tasteful Deck-Complete Sparkle Overlay (non-occluding) */
(function () {
  "use strict";

  const PALETTE = ["#ffc800", "#ffe066", "#58cc02", "#89e219", "#1cb0f6"];

  const STAR_SVG =
    '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">' +
    '<path d="M12 1.5C12.9 7.6 16.4 11.1 22.5 12C16.4 12.9 12.9 16.4 12 22.5C11.1 16.4 7.6 12.9 1.5 12C7.6 11.1 11.1 7.6 12 1.5Z"/>' +
    "</svg>";

  const DOT_SVG =
    '<svg viewBox="0 0 12 12" fill="currentColor" aria-hidden="true">' +
    '<circle cx="6" cy="6" r="4.5"/>' +
    "</svg>";

  function measureContentBox() {
    if (!document.body || !document.createTreeWalker || !document.createRange) {
      return null;
    }
    const vw = window.innerWidth || document.documentElement.clientWidth || 800;
    const vh = window.innerHeight || document.documentElement.clientHeight || 600;

    let minL = Infinity;
    let minT = Infinity;
    let maxR = -Infinity;
    let maxB = -Infinity;

    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      if (!node.nodeValue || !node.nodeValue.trim()) continue;
      const parent = node.parentElement;
      if (!parent) continue;
      const tag = parent.tagName;
      if (tag === "SCRIPT" || tag === "STYLE" || tag === "NOSCRIPT") continue;
      if (parent.closest && parent.closest("#aas-sparkle-layer")) continue;

      const range = document.createRange();
      range.selectNodeContents(node);
      const rect = range.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) continue;
      if (rect.bottom < 0 || rect.top > vh * 0.85) continue;

      if (rect.left < minL) minL = rect.left;
      if (rect.top < minT) minT = rect.top;
      if (rect.right > maxR) maxR = rect.right;
      if (rect.bottom > maxB) maxB = rect.bottom;
    }

    if (!isFinite(minL) || maxR <= minL || maxB <= minT) {
      return null;
    }

    return {
      left: Math.max(0, minL),
      top: Math.max(0, minT),
      right: Math.min(vw, maxR),
      bottom: Math.min(vh, maxB),
    };
  }

  function clamp(val, lo, hi) {
    return Math.max(lo, Math.min(hi, val));
  }

  function insideRect(x, y, r) {
    return x >= r.left && x <= r.right && y >= r.top && y <= r.bottom;
  }

  function buildSurroundingSparkles(contentBox) {
    const vw = window.innerWidth || document.documentElement.clientWidth || 800;
    const vh = window.innerHeight || document.documentElement.clientHeight || 600;
    const edgePad = 18;

    // Fallback: if text couldn't be measured, create a centered halo in the middle of the screen
    const box = contentBox || {
      left: vw * 0.3,
      right: vw * 0.7,
      top: vh * 0.22,
      bottom: vh * 0.38,
    };

    const keepOut = {
      left: box.left - 28,
      right: box.right + 28,
      top: box.top - 22,
      bottom: box.bottom + 24,
    };

    const cx = (box.left + box.right) / 2;
    const cy = (box.top + box.bottom) / 2;
    const boxW = Math.max(160, box.right - box.left);

    const leftRoom = keepOut.left - edgePad;
    const rightRoom = vw - edgePad - keepOut.right;
    const topRoom = keepOut.top - edgePad;
    const bottomRoom = vh - edgePad - keepOut.bottom;

    const specs = [];

    function pushPoint(x, y, size, star, delay) {
      // Compute a gentle outward drift strictly away from the text center
      let vx = x - cx;
      let vy = y - cy;
      const dist = Math.hypot(vx, vy) || 1;
      vx /= dist;
      vy /= dist;
      const drift = star ? 24 + Math.random() * 14 : 18 + Math.random() * 10;
      const dx = Math.round(vx * drift);
      const dy = Math.round(vy * drift);

      let px = clamp(x, edgePad, vw - edgePad);
      let py = clamp(y, edgePad, vh - edgePad);

      // Hard guarantee: never start or end inside the text keep-out zone
      if (insideRect(px, py, keepOut) || insideRect(px + dx, py + dy, keepOut)) {
        py = clamp(keepOut.bottom + 24 + Math.random() * 90, edgePad, vh - edgePad);
      }

      specs.push({ x: px, y: py, size: size, star: star, delay: delay, dx: dx, dy: dy });
    }

    // 1. Left side flanking the Congratulations text (7 sparkles)
    if (leftRoom >= 28) {
      const spanX = Math.min(leftRoom - 10, 140);
      const yMin = Math.max(edgePad, box.top - 10);
      const yMax = Math.min(vh - edgePad, box.bottom + Math.min(120, bottomRoom * 0.45));
      for (let i = 0; i < 7; i++) {
        const frac = i / 6;
        const star = i % 3 !== 1;
        const depth = 16 + ((i * 37) % 100) / 100 * Math.max(16, spanX - 16);
        const x = keepOut.left - depth;
        const y = yMin + frac * (yMax - yMin) + (Math.random() - 0.5) * 14;
        const size = star ? 17 + (i % 3) * 3 : 10 + (i % 2) * 2;
        pushPoint(x, y, size, star, 25 + i * 48);
      }
    }

    // 2. Right side flanking the Congratulations text (7 sparkles)
    if (rightRoom >= 28) {
      const spanX = Math.min(rightRoom - 10, 140);
      const yMin = Math.max(edgePad, box.top - 10);
      const yMax = Math.min(vh - edgePad, box.bottom + Math.min(120, bottomRoom * 0.45));
      for (let i = 0; i < 7; i++) {
        const frac = i / 6;
        const star = i % 3 !== 2;
        const depth = 16 + (((i + 2) * 41) % 100) / 100 * Math.max(16, spanX - 16);
        const x = keepOut.right + depth;
        const y = yMin + frac * (yMax - yMin) + (Math.random() - 0.5) * 14;
        const size = star ? 17 + ((i + 1) % 3) * 3 : 10 + (i % 2) * 2;
        pushPoint(x, y, size, star, 35 + i * 48);
      }
    }

    // 3. Below the text into the open middle area of the screen (10 sparkles in a soft wide arc)
    const belowCount = topRoom >= 44 ? 9 : 12;
    const arcHalfW = Math.min(vw * 0.36, boxW * 0.65 + 110);
    const bandTop = Math.min(vh - edgePad - 30, keepOut.bottom + 18);
    const bandDepth = Math.min(170, Math.max(55, bottomRoom * 0.48));
    for (let i = 0; i < belowCount; i++) {
      const t = belowCount === 1 ? 0.5 : i / (belowCount - 1); // 0..1 left to right
      const star = i % 3 !== 1;
      const x = cx - arcHalfW + t * (arcHalfW * 2) + (Math.random() - 0.5) * 20;
      // Gentle downward curve in the middle so sparkles fill the open center gracefully
      const arch = Math.sin(t * Math.PI);
      const rowOffset = (i % 2 === 0 ? 0.25 : 0.72) * bandDepth;
      const y = bandTop + rowOffset * (0.65 + 0.35 * arch) + (Math.random() - 0.5) * 14;
      const size = star ? 18 + (i % 3) * 3 : 10 + (i % 2) * 2;
      pushPoint(x, y, size, star, 15 + i * 36);
    }

    // 4. Subtle sparkles above only if there is genuine clearance above the text
    if (topRoom >= 44) {
      const aboveCount = 3;
      const span = Math.min(vw * 0.3, boxW * 0.55);
      for (let i = 0; i < aboveCount; i++) {
        const t = i / (aboveCount - 1);
        const x = cx - span + t * (span * 2) + (Math.random() - 0.5) * 16;
        const y = clamp(keepOut.top - 16 - (i === 1 ? 14 : 4), edgePad, keepOut.top - 10);
        pushPoint(x, y, i === 1 ? 20 : 16, true, 50 + i * 60);
      }
    }

    return specs;
  }

  function renderSparkles(contentBox) {
    if (!document.body) return;

    const existing = document.getElementById("aas-sparkle-layer");
    if (existing) {
      existing.remove();
    }

    const layer = document.createElement("div");
    layer.id = "aas-sparkle-layer";
    layer.className = "aas-sparkle-layer";
    layer.setAttribute("aria-hidden", "true");

    const points = buildSurroundingSparkles(contentBox);

    points.forEach(function (pt, idx) {
      const el = document.createElement("span");
      el.className = "aas-sparkle";

      const color = PALETTE[idx % PALETTE.length];
      const dur = 1550 + Math.round(Math.random() * 520);
      const rot = (idx % 2 === 0 ? 1 : -1) * (20 + Math.round(Math.random() * 28));
      const peak = pt.star ? 0.92 : 0.72;

      el.style.left = pt.x.toFixed(1) + "px";
      el.style.top = pt.y.toFixed(1) + "px";
      el.style.width = pt.size + "px";
      el.style.height = pt.size + "px";
      el.style.color = color;
      el.style.setProperty("--aas-dx", pt.dx + "px");
      el.style.setProperty("--aas-dy", pt.dy + "px");
      el.style.setProperty("--aas-dur", dur + "ms");
      el.style.setProperty("--aas-delay", pt.delay + "ms");
      el.style.setProperty("--aas-rot", rot + "deg");
      el.style.setProperty("--aas-peak", String(peak));
      el.innerHTML = pt.star ? STAR_SVG : DOT_SVG;

      layer.appendChild(el);
    });

    document.body.appendChild(layer);

    window.setTimeout(function () {
      if (layer.parentNode) {
        layer.parentNode.removeChild(layer);
      }
    }, 2750);
  }

  function triggerSparkle() {
    let attempts = 0;

    function tryMeasureAndRender() {
      const box = measureContentBox();
      if (box || attempts >= 8) {
        renderSparkles(box);
        return;
      }
      attempts += 1;
      if (typeof window.requestAnimationFrame === "function") {
        window.requestAnimationFrame(tryMeasureAndRender);
      } else {
        window.setTimeout(tryMeasureAndRender, 20);
      }
    }

    if (typeof window.requestAnimationFrame === "function") {
      window.requestAnimationFrame(tryMeasureAndRender);
    } else {
      tryMeasureAndRender();
    }
  }

  window.__aasTriggerSparkle = triggerSparkle;

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", triggerSparkle, { once: true });
  } else {
    triggerSparkle();
  }
})();
