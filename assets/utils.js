/* Vibe Film 固定绘图原语：无状态、无 Math.random/Date.now。 */
(function () {
  'use strict';
  var U = {};
  U.W = 1920; U.H = 1080;
  U.C = {
    bg: '#050b16', cyan: '#5ce1ff', mint: '#46f0c0', violet: '#9b8cff',
    amber: '#ffc36b', text: '#eaf6ff', muted: 'rgba(150,195,240,.78)'
  };
  // 风格：默认字体串与原始一致，保证旧工程零变化。
  U.FONT = '"Microsoft YaHei","PingFang SC",sans-serif';
  U.STYLE = window.STYLE_DEFAULT || 'vibe';
  U.BG_DRAW = null;
  U.applyStyle = function (name) {
    var def = (window.STYLES || {})[name];
    if (!def) return false;
    U.STYLE = name;
    // 原地覆盖 U.C，让 C = U.C 的所有引用（引擎/镜头库）同步生效。
    if (def.colors) for (var k in def.colors) if (Object.prototype.hasOwnProperty.call(def.colors, k)) U.C[k] = def.colors[k];
    if (def.font) U.FONT = def.font;
    U.BG_DRAW = def.bgDraw || null;
    return true;
  };

  U.clamp = function (v, a, b) { a = a === undefined ? 0 : a; b = b === undefined ? 1 : b; return v < a ? a : v > b ? b : v; };
  U.lerp = function (a, b, k) { return a + (b - a) * k; };
  U.seg = function (t, a, b) { return U.clamp((t - a) / (b - a), 0, 1); };
  U.ss = function (t, a, b) { var k = U.seg(t, a, b); return k * k * (3 - 2 * k); };
  U.io3 = function (x) { return x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
  U.out3 = function (x) { return 1 - Math.pow(1 - x, 3); };
  U.fade = function (t, a, b, fin, fout) { fin = fin || .22; fout = fout || .22; return U.ss(t, a, a + fin) * (1 - U.ss(t, b - fout, b)); };
  U.rng = function (seed) {
    return function () {
      seed |= 0; seed = seed + 0x6D2B79F5 | 0;
      var z = Math.imul(seed ^ seed >>> 15, 1 | seed);
      z = z + Math.imul(z ^ z >>> 7, 61 | z) ^ z;
      return ((z ^ z >>> 14) >>> 0) / 4294967296;
    };
  };
  U.rgba = function (hex, a) {
    var c = U.C[hex] || hex;
    if (c[0] !== '#') return c;
    var v = parseInt(c.slice(1), 16);
    return 'rgba(' + ((v >> 16) & 255) + ',' + ((v >> 8) & 255) + ',' + (v & 255) + ',' + a + ')';
  };
  U.box = function (o, dx, dy, dw, dh) {
    o = o || {};
    return {
      x: Number(o.x !== undefined ? o.x : (o.at ? o.at[0] : dx)) || dx,
      y: Number(o.y !== undefined ? o.y : (o.at ? o.at[1] : dy)) || dy,
      w: Number(o.w !== undefined ? o.w : (o.size ? o.size[0] : dw)) || dw,
      h: Number(o.h !== undefined ? o.h : (o.size ? o.size[1] : dh)) || dh,
      label: o.label, accent: o.accent
    };
  };
  U.rr = function (g, x, y, w, h, r) {
    r = Math.min(r, w / 2, h / 2);
    g.beginPath();
    g.moveTo(x + r, y); g.lineTo(x + w - r, y); g.quadraticCurveTo(x + w, y, x + w, y + r);
    g.lineTo(x + w, y + h - r); g.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    g.lineTo(x + r, y + h); g.quadraticCurveTo(x, y + h, x, y + h - r);
    g.lineTo(x, y + r); g.quadraticCurveTo(x, y, x + r, y); g.closePath();
  };
  U.txt = function (g, str, x, y, size, color, o) {
    o = o || {};
    g.save();
    g.font = (o.weight || '400') + ' ' + size + 'px ' + U.FONT;
    g.textAlign = 'left'; g.textBaseline = 'alphabetic';
    if (o.stroke) { g.lineJoin = 'round'; g.lineWidth = o.strokeW || 5; g.strokeStyle = o.stroke; }
    if (o.tracking) {
      var ch = str.split(''), ws = [], total = 0;
      for (var i = 0; i < ch.length; i++) { var w = g.measureText(ch[i]).width; ws.push(w); total += w + o.tracking; }
      total -= o.tracking;
      var cx = o.align === 'center' ? x - total / 2 : o.align === 'right' ? x - total : x, p = cx;
      if (o.stroke) { for (var j = 0; j < ch.length; j++) { g.strokeText(ch[j], p, y); p += ws[j] + o.tracking; } }
      p = cx; g.fillStyle = color;
      for (var k = 0; k < ch.length; k++) { g.fillText(ch[k], p, y); p += ws[k] + o.tracking; }
    } else {
      if (o.align === 'center') g.textAlign = 'center';
      if (o.align === 'right') g.textAlign = 'right';
      if (o.stroke) g.strokeText(str, x, y);
      g.fillStyle = color; g.fillText(str, x, y);
    }
    g.restore();
  };
  U.panel = function (g, x, y, w, h, o) {
    o = o || {};
    g.save();
    U.rr(g, x, y, w, h, o.r || 16);
    g.fillStyle = o.fill || 'rgba(9,22,42,.82)'; g.fill();
    g.strokeStyle = o.stroke || 'rgba(92,160,225,.28)'; g.lineWidth = o.lw || 1.6; g.stroke();
    if (o.accent) {
      g.strokeStyle = o.accent; g.lineWidth = 3; g.globalAlpha = .85;
      var q = 26;
      g.beginPath(); g.moveTo(x + 4, y + q); g.lineTo(x + 4, y + 4); g.lineTo(x + q, y + 4);
      g.moveTo(x + w - q, y + h - 4); g.lineTo(x + w - 4, y + h - 4); g.lineTo(x + w - 4, y + h - q);
      g.stroke();
    }
    g.restore();
  };
  U.gpath = function (g, pts) {
    g.beginPath(); g.moveTo(pts[0][0], pts[0][1]);
    for (var i = 1; i < pts.length; i++) g.lineTo(pts[i][0], pts[i][1]);
  };
  U.gline = function (g, pts, color, alpha, width) {
    if (!pts || pts.length < 2) return;
    g.save(); g.lineCap = 'round'; g.lineJoin = 'round'; g.strokeStyle = U.rgba(color, 1);
    U.gpath(g, pts);
    g.globalAlpha = alpha * .10; g.lineWidth = (width || 2) * 8; g.stroke();
    g.globalAlpha = alpha * .28; g.lineWidth = (width || 2) * 3.2; g.stroke();
    g.globalAlpha = alpha; g.lineWidth = width || 2; g.stroke();
    g.restore();
  };
  U.onPath = function (pts, f) {
    var lens = [], total = 0;
    for (var i = 1; i < pts.length; i++) {
      var d = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
      lens.push(d); total += d;
    }
    var want = U.clamp(f, 0, 1) * total, acc = 0;
    for (var j = 0; j < lens.length; j++) {
      if (acc + lens[j] >= want) {
        var k = lens[j] ? (want - acc) / lens[j] : 0;
        return [U.lerp(pts[j][0], pts[j + 1][0], k), U.lerp(pts[j][1], pts[j + 1][1], k)];
      }
      acc += lens[j];
    }
    return pts[pts.length - 1];
  };
  U.pulse = function (g, x, y, r, color, a) {
    g.save();
    var rg = g.createRadialGradient(x, y, 0, x, y, r * 4);
    rg.addColorStop(0, U.rgba(color, .9 * a)); rg.addColorStop(.28, U.rgba(color, .34 * a)); rg.addColorStop(1, U.rgba(color, 0));
    g.fillStyle = rg; g.fillRect(x - r * 4, y - r * 4, r * 8, r * 8);
    g.fillStyle = U.rgba(color, a); g.beginPath(); g.arc(x, y, r, 0, 6.2832); g.fill();
    g.restore();
  };
  U.chip = function (g, cx, cy, w, h, label, accent, t, alpha) {
    if (Array.isArray(w)) { h = w[1]; w = w[0]; }
    w = Number(w) || 460; h = Number(h) || 300;
    cx = Number(cx) || 960; cy = Number(cy) || 540;
    if (alpha <= .001) return;
    g.save(); g.globalAlpha = alpha;
    var x = cx - w / 2, y = cy - h / 2;
    var rg = g.createRadialGradient(cx, cy, 10, cx, cy, w * .72);
    rg.addColorStop(0, U.rgba(accent, .16)); rg.addColorStop(1, U.rgba(accent, 0));
    g.fillStyle = rg; g.fillRect(cx - w, cy - h, w * 2, h * 2);
    U.panel(g, x, y, w, h, { fill: 'rgba(7,18,34,.94)', stroke: U.rgba(accent, .55), accent: U.rgba(accent, 1), r: 20, lw: 2 });
    var n = 9, i, py, gl;
    for (i = 0; i < n; i++) {
      py = y + h * (i + 1) / (n + 1); gl = .28 + .55 * (.5 + .5 * Math.sin(t * 2.1 + i * .7));
      g.fillStyle = U.rgba(accent, gl); g.fillRect(x - 18, py - 4, 18, 8);
      g.fillStyle = U.rgba(accent, gl * .7); g.fillRect(x + w, py - 4, 18, 8);
    }
    var m = 7, px;
    for (i = 0; i < m; i++) {
      px = x + w * (i + 1) / (m + 1); gl = .25 + .5 * (.5 + .5 * Math.sin(t * 1.7 + i * .9));
      g.fillStyle = U.rgba(accent, gl); g.fillRect(px - 4, y - 16, 8, 16);
      g.fillStyle = U.rgba(accent, gl * .7); g.fillRect(px - 4, y + h, 8, 16);
    }
    U.txt(g, label, cx, cy + 12, 40, U.C.text, { align: 'center', weight: '600', tracking: 4, stroke: 'rgba(4,12,24,.9)', strokeW: 6 });
    g.restore();
  };
  U.pill = function (g, cx, cy, w, h, label, sub, color, alpha, active) {
    g.save(); g.globalAlpha = alpha;
    U.panel(g, cx - w / 2, cy - h / 2, w, h, {
      fill: active ? U.rgba(color, .15) : 'rgba(8,20,38,.8)',
      stroke: U.rgba(color, active ? .95 : .35), lw: active ? 2.4 : 1.4, r: 12,
      accent: active ? U.rgba(color, 1) : null
    });
    U.txt(g, label, cx, cy + (sub ? -2 : 10), sub ? 30 : 26, U.C.text, { align: 'center', weight: '600', tracking: 1.5 });
    if (sub) U.txt(g, sub, cx, cy + 30, 19, U.rgba(color, .85), { align: 'center' });
    g.restore();
  };
  U.icon = function (g, kind, x, y, color) {
    g.save(); g.strokeStyle = U.rgba(color, .95); g.fillStyle = U.rgba(color, .25); g.lineWidth = 3;
    if (kind === 'remote') {
      U.rr(g, x - 18, y - 40, 36, 80, 8); g.fill(); g.stroke();
      g.beginPath(); g.arc(x, y - 20, 7, 0, 6.2832); g.stroke();
      g.fillStyle = U.rgba(color, .85); g.fillRect(x - 9, y + 2, 18, 5); g.fillRect(x - 9, y + 18, 18, 5);
    } else if (kind === 'washer') {
      U.rr(g, x - 34, y - 34, 68, 68, 8); g.fill(); g.stroke();
      g.beginPath(); g.arc(x, y + 3, 21, 0, 6.2832); g.stroke();
      g.beginPath(); g.arc(x - 18, y - 20, 4, 0, 6.2832); g.fill();
    } else if (kind === 'car') {
      g.beginPath(); g.moveTo(x - 34, y + 8); g.lineTo(x + 30, y + 8); g.lineTo(x + 16, y - 18);
      g.lineTo(x - 14, y - 18); g.closePath(); g.fill(); g.stroke();
      g.beginPath(); g.arc(x - 20, y + 18, 9, 0, 6.2832); g.moveTo(x + 29, y + 18); g.arc(x + 20, y + 18, 9, 0, 6.2832); g.stroke();
    } else if (kind === 'chip') {
      U.rr(g, x - 30, y - 30, 60, 60, 8); g.fill(); g.stroke();
      for (var i = -1; i <= 1; i++) {
        g.beginPath(); g.moveTo(x - 42, y + i * 16); g.lineTo(x - 30, y + i * 16);
        g.moveTo(x + 30, y + i * 16); g.lineTo(x + 42, y + i * 16); g.stroke();
      }
    } else if (kind === 'clock') {
      g.beginPath(); g.arc(x, y, 32, 0, 6.2832); g.stroke();
      g.beginPath(); g.moveTo(x, y); g.lineTo(x, y - 20); g.moveTo(x, y); g.lineTo(x + 17, y + 9); g.stroke();
    } else if (kind === 'term') {
      U.rr(g, x - 34, y - 26, 68, 52, 6); g.fill(); g.stroke();
      g.beginPath(); g.moveTo(x - 22, y - 8); g.lineTo(x - 8, y); g.lineTo(x - 22, y + 8);
      g.moveTo(x - 2, y + 12); g.lineTo(x + 22, y + 12); g.stroke();
    } else if (kind === 'wave') {
      g.beginPath();
      for (var k = 0; k <= 56; k++) {
        var px = x - 36 + k * 72 / 56, py = y + Math.sin(k * .72) * 16 * (k % 17 < 3 ? 1.9 : 1);
        if (k === 0) g.moveTo(px, py); else g.lineTo(px, py);
      }
      g.stroke();
    }
    g.restore();
  };
  U.catmull = function (p0, p1, p2, p3, u) {
    var u2 = u * u, u3 = u2 * u;
    return [
      .5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * u + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * u2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * u3),
      .5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * u + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * u2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * u3)
    ];
  };
  U.route = function (nodes, samples) {
    samples = samples || 90;
    var out = [];
    for (var ri = 0; ri <= samples; ri++) {
      var u = ri / samples * (nodes.length - 1), i0 = Math.min(nodes.length - 2, Math.floor(u)), f = u - i0;
      out.push(U.catmull(nodes[Math.max(0, i0 - 1)], nodes[i0], nodes[i0 + 1], nodes[Math.min(nodes.length - 1, i0 + 2)], f));
    }
    return out;
  };
  window.VF = U;
})();
