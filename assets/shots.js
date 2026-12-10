/* 可复用镜头库。函数只画世界坐标内容；相机/HUD/字幕/转场由 engine.js 负责。 */
(function () {
  'use strict';
  var U = window.VF, C = U.C;
  var S = {};

  S.deviceHub = function (g, t, api) {
    var p = api.params, li = api.li;
    var hub = U.box(p.hub, 960, 540, 460, 300), sats = p.satellites || [];
    for (var i = 0; i < sats.length; i++) {
      var d = sats[i], at = api.s.lines[Math.min(i, api.s.lines.length - 1)].at;
      var rv = U.ss(t, at - .55, at + .75);
      if (rv <= .001) continue;
      g.save(); g.globalAlpha = rv;
      U.gline(g, d.path, d.accent || 'cyan', li === 0 ? .48 : .30, 2.4);
      var pt = U.onPath(d.path, (t * .33 + i * .29) % 1);
      U.pulse(g, pt[0], pt[1], 4, d.accent || 'cyan', .9);
      U.panel(g, d.x - 170, d.y - 70, 340, 140, { fill: 'rgba(8,20,38,.88)', stroke: U.rgba(d.accent || 'cyan', .45), accent: U.rgba(d.accent || 'cyan', 1), r: 14 });
      U.icon(g, d.icon, d.x - 116, d.y, d.accent || 'cyan');
      U.txt(g, d.label, d.x - 62, d.y - 2, 36, C.text, { weight: '600' });
      U.txt(g, d.sub || '', d.x - 62, d.y + 34, 21, U.rgba(d.accent || 'cyan', .85));
      g.restore();
    }
    U.chip(g, hub.x || 960, hub.y || 540, hub.w || 460, hub.h || 300,
      hub.label || 'MCU', hub.accent || 'cyan', t, U.ss(t, .2, 1.8));
    var verbs = p.verbs || [];
    if (verbs.length && api.s.lines[1]) {
      var vv = U.ss(t, api.s.lines[1].at - .2, api.s.lines[1].at + .8);
      if (vv > .001) {
        g.save(); g.globalAlpha = vv;
        var step = 260, x0 = 960 - (verbs.length - 1) * step / 2;
        for (var j = 0; j < verbs.length; j++) {
          U.pill(g, x0 + j * step, 250, 210, 72, verbs[j].label, verbs[j].sub,
                 verbs[j].accent || 'cyan', 1, true);
        }
        g.restore();
      }
    }
  };

  S.radialCards = function (g, t, api) {
    var p = api.params, cards = p.cards || [], li = api.li;
    var hub = U.box(p.hub, 960, 550, 300, 190);
    if (!hub.label) hub.label = '方向';
    for (var i = 0; i < cards.length; i++) {
      var d = cards[i], ex = d.x < 960 ? d.x + 280 : d.x - 280, on = i === li;
      var path = [[hub.x, hub.y], [U.lerp(hub.x, ex, .55), U.lerp(hub.y, d.y, .55)], [ex, d.y]];
      U.gline(g, path, d.accent || 'cyan', on ? .62 : .13, on ? 2.6 : 1.6);
      if (on) { var pp = U.onPath(path, (t * .38) % 1); U.pulse(g, pp[0], pp[1], 5, d.accent || 'cyan', .95); }
    }
    U.chip(g, hub.x, hub.y, hub.w, hub.h, hub.label, hub.accent || 'cyan', t, 1);
    for (var j = 0; j < cards.length; j++) {
      var c = cards[j], on2 = j === li;
      var rv = U.ss(t, api.s.sceneStart - .3 + j * .14, api.s.sceneStart + .85 + j * .14);
      g.save(); g.globalAlpha = rv * (on2 ? 1 : .66);
      U.panel(g, c.x - 320, c.y - 112, 640, 224, {
        fill: on2 ? U.rgba(c.accent || 'cyan', .12) : 'rgba(8,19,36,.82)',
        stroke: U.rgba(c.accent || 'cyan', on2 ? .95 : .4), lw: on2 ? 2.6 : 1.5, r: 18,
        accent: on2 ? U.rgba(c.accent || 'cyan', 1) : null
      });
      U.icon(g, c.icon, c.x - 248, c.y - 8, c.accent || 'cyan');
      U.txt(g, c.n || ('0' + (j + 1)), c.x + 250, c.y - 62, 22, U.rgba(c.accent || 'cyan', .85), { align: 'right', tracking: 2 });
      U.txt(g, c.title, c.x - 190, c.y - 12, 43, C.text, { weight: '600', tracking: 1.5 });
      U.txt(g, c.sub || '', c.x - 190, c.y + 36, 24, U.rgba(c.accent || 'cyan', .88));
      g.restore();
    }
  };

  S.route = function (g, t, api) {
    var p = api.params, nodes = p.nodes || [], steps = p.steps || [], v = api.v;
    var route = U.route(nodes);
    U.gline(g, route, 'cyan', .32, 3);
    var pp = U.onPath(route, (t * .085) % 1);
    U.pulse(g, pp[0], pp[1], 6, 'cyan', .9);
    for (var i = 0; i < nodes.length; i++) {
      var n = nodes[i], d = Math.abs(v - i), on = d < .55, k = U.clamp(1 - d / .9, 0, 1);
      var col = i === nodes.length - 1 ? 'mint' : 'cyan';
      g.save(); g.globalAlpha = .45 + .55 * k;
      U.pulse(g, n[0], n[1], on ? 8 : 5, col, .55 + .4 * k);
      g.strokeStyle = U.rgba(col, .4 + .5 * k); g.lineWidth = 2.5;
      g.beginPath(); g.arc(n[0], n[1], on ? 42 + Math.sin(t * 2.2) * 3 : 38, 0, 6.2832); g.stroke();
      U.txt(g, steps[i].n || ('0' + (i + 1)), n[0], n[1] + 11, 30, C.text, { align: 'center', weight: '600' });
      U.txt(g, steps[i].title, n[0], n[1] + 82, 36, C.text, { align: 'center', weight: '600' });
      U.txt(g, steps[i].sub || '', n[0], n[1] + 116, 21, U.rgba(col, .85), { align: 'center' });
      g.restore();
    }
    var f = p.flow;
    if (f && api.s.lines[f.afterLine || 0]) {
      var pv = U.ss(t, api.s.lines[f.afterLine || 0].at - .25, api.s.lines[f.afterLine || 0].at + .9);
      if (pv > .001) {
        g.save(); g.globalAlpha = pv;
        var y = f.y || 838, labels = f.labels || [];
        var totalW = labels.length * 190 + 80, x0 = 960 - totalW / 2;
        U.panel(g, x0, y - 48, totalW, 96, { fill: 'rgba(7,19,36,.9)', stroke: 'rgba(70,240,192,.32)', r: 16 });
        for (var q = 0; q < labels.length; q++) {
          var cx = x0 + 95 + q * 190;
          U.pill(g, cx, y, 150, 56, labels[q], null, 'mint', 1, q === Math.floor(t * .9) % labels.length);
          if (q < labels.length - 1) U.gline(g, [[cx + 80, y], [cx + 108, y]], 'mint', .45, 2);
        }
        g.restore();
      }
    }
  };

  S.hudWave = function (g, t, api) {
    var p = api.params, li = api.li;
    U.panel(g, 120, 275, 1680, 490, { fill: 'rgba(6,16,32,.78)', stroke: 'rgba(92,160,225,.22)', r: 18 });
    g.save();
    g.strokeStyle = 'rgba(92,160,225,.07)'; g.lineWidth = 1;
    for (var gx = 160; gx < 1780; gx += 76) { g.beginPath(); g.moveTo(gx, 285); g.lineTo(gx, 755); g.stroke(); }
    for (var gy = 310; gy < 755; gy += 74) { g.beginPath(); g.moveTo(130, gy); g.lineTo(1790, gy); g.stroke(); }
    g.restore();
    var wave = [];
    for (var x = 150; x <= 1770; x += 6) {
      var ph = x + t * 175;
      wave.push([x, 530 + Math.sin(ph / 68) * 48 + Math.sin(ph / 23) * 11 + Math.sin(ph / 8) * 2.5]);
    }
    U.gline(g, wave, 'mint', .82, 2.4);
    var sx = 150 + ((t * 255) % 1620);
    U.gline(g, [[sx, 290], [sx, 750]], 'cyan', .38, 1.6);
    var tools = p.tools || [];
    var tv = U.ss(t, api.s.sceneStart - .2, api.s.sceneStart + 1.1);
    for (var i = 0; i < tools.length; i++) {
      U.pill(g, 520 + i * 400, 195, 320, 74, tools[i], null, i === tools.length - 1 ? 'amber' : 'cyan', tv, li === 0);
    }
    var steps = p.steps || [], n = steps.length;
    var step = li < 1 ? 0 : li === 1 ? Math.min(n - 1, Math.floor(U.seg(t, api.s.lines[1].at, api.s.lines[1].at + api.s.lines[1].dur) * n)) : n - 1;
    for (var j = 0; j < n; j++) {
      var cx = 330 + j * 380;
      if (j > 0) U.gline(g, [[330 + (j - 1) * 380 + 118, 852], [cx - 118, 852]], 'violet', .4, 2);
      U.pill(g, cx, 852, 210, 62, steps[j], null, 'violet', U.ss(t, api.s.lines[1].at - .3, api.s.lines[1].at + .5), step === j);
    }
    var mg = p.magnifier;
    if (mg && api.s.lines[mg.afterLine || 0]) {
      var mv = U.ss(t, api.s.lines[mg.afterLine || 0].at - .2, api.s.lines[mg.afterLine || 0].at + 1.0);
      if (mv > .001) {
        g.save(); g.globalAlpha = mv;
        var mx = mg.at ? mg.at[0] : 1150, my = mg.at ? mg.at[1] : 520;
        g.strokeStyle = U.rgba('amber', .95); g.lineWidth = 4;
        g.beginPath(); g.arc(mx, my, 76, 0, 6.2832); g.stroke();
        g.beginPath(); g.moveTo(mx + 54, my + 54); g.lineTo(mx + 122, my + 122); g.stroke();
        U.txt(g, mg.label || '根因', mx + 150, my + 96, 38, C.amber, { weight: '600', tracking: 3 });
        g.restore();
      }
    }
  };

  S.endCard = function (g, t, api) {
    var p = api.params, chip = p.chip || {}, title = p.title || {}, acts = p.actions || [];
    var rnd = U.rng(2024);
    var at = title.at || [960, 425], delay = title.after || api.s.sceneStart + 1.5;
    var p0 = U.ss(t, api.s.sceneStart, api.s.sceneStart + 3.4);
    for (var i = 0; i < 180; i++) {
      var a = rnd() * 6.2832, r = 430 + rnd() * 520;
      var x0 = 960 + Math.cos(a) * r, y0 = 540 + Math.sin(a) * r * .62;
      var x1 = 960 + Math.cos(a) * (190 + rnd() * 100), y1 = 540 + Math.sin(a) * (130 + rnd() * 70);
      var k = U.io3(U.clamp(p0 * 1.25 - rnd() * .28, 0, 1));
      var x = U.lerp(x0, x1, k), y = U.lerp(y0, y1, k);
      g.fillStyle = U.rgba(i % 4 === 0 ? 'amber' : 'cyan', .16 + .5 * (1 - k));
      g.fillRect(x, y, 2 + rnd() * 3, 2 + rnd() * 3);
    }
    U.chip(g, chip.at ? chip.at[0] : 960, chip.at ? chip.at[1] : 615,
      chip.w || 380, chip.h || 220, chip.label || 'GO', chip.accent || 'mint', t,
      U.ss(t, api.s.sceneStart, api.s.sceneStart + 1.4));
    var tv = U.ss(t, delay, delay + 1.7);
    g.save(); g.globalAlpha = tv;
    U.txt(g, title.text || '开始动手', at[0], at[1], title.size || 92, C.text,
      { align: 'center', weight: '600', tracking: 14, stroke: 'rgba(4,14,28,.9)', strokeW: 9 });
    var step = 480, x0 = 960 - (acts.length - 1) * step / 2;
    for (var j = 0; j < acts.length; j++) {
      U.pill(g, x0 + j * step, 800, 330, 76, acts[j], null, j === 0 ? 'cyan' : 'mint', 1, true);
    }
    g.restore();
  };

  window.SHOTS = S;
})();
