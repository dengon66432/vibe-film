/* Phase 2：剪辑语法。默认不启用；仅当 content.json 声明 edits 时生效。 */
(function () {
  'use strict';
  var U = window.VF, W = U.W, H = U.H;
  var E = {};

  function box(p, key, d) {
    var v = p[key] || d;
    if (Array.isArray(v)) return { x: v[0], y: v[1], w: v[2], h: v[3] };
    return v;
  }
  function drawPanel(g, canvas, r, radius, alpha) {
    g.save();
    g.globalAlpha = alpha === undefined ? 1 : alpha;
    if (radius) {
      U.rr(g, r.x, r.y, r.w, r.h, radius); g.clip();
    }
    g.drawImage(canvas, 0, 0, W, H, r.x, r.y, r.w, r.h);
    g.restore();
    if (radius) {
      g.save();
      g.strokeStyle = 'rgba(92,225,255,.55)'; g.lineWidth = 2; g.globalAlpha = .8;
      U.rr(g, r.x, r.y, r.w, r.h, radius); g.stroke();
      g.restore();
    }
  }

  E.split = {
    kind: 'layout',
    compose: function (g, base, layer, p, api) {
      var vertical = p.direction !== 'vertical';
      var ratio = Number(p.ratio || .5), gap = Number(p.gap || 12);
      var k = U.seg(api.t, api.editStart, api.editStart + Number(p.fade || .35));
      var r1, r2;
      if (vertical) {
        var lw = (W - gap) * ratio, rw = W - gap - lw;
        r1 = { x: 0, y: 0, w: lw, h: H };
        r2 = { x: lw + gap, y: 0, w: rw, h: H };
      } else {
        var lh = (H - gap) * ratio, bh = H - gap - lh;
        r1 = { x: 0, y: 0, w: W, h: lh };
        r2 = { x: 0, y: lh + gap, w: W, h: bh };
      }
      g.clearRect(0, 0, W, H);
      g.drawImage(base, 0, 0);
      g.save();
      g.globalAlpha = U.out3(k);
      drawPanel(g, layer, r2, 0, 1);
      g.restore();
      g.save();
      g.fillStyle = 'rgba(3,9,20,.9)';
      if (vertical) g.fillRect(r2.x - gap, 0, gap, H);
      else g.fillRect(0, r2.y - gap, W, gap);
      g.restore();
    }
  };

  E.pip = {
    kind: 'layout',
    compose: function (g, base, layer, p, api) {
      var r = box(p, 'rect', { x: W - 540, y: 120, w: 460, h: 260 });
      var k = U.ss(api.t, api.editStart, api.editStart + Number(p.fade || .35));
      g.clearRect(0, 0, W, H);
      g.drawImage(base, 0, 0);
      if (k <= .001) return;
      var scale = .9 + .1 * U.out3(k);
      var cx = r.x + r.w / 2, cy = r.y + r.h / 2;
      g.save();
      g.globalAlpha = k * (p.alpha === undefined ? 1 : Number(p.alpha));
      g.translate(cx, cy); g.scale(scale, scale); g.translate(-cx, -cy);
      drawPanel(g, layer, r, Number(p.radius || 18), 1);
      g.restore();
    }
  };

  E.matchCut = {
    kind: 'transition',
    compose: function (g, from, to, k, p, api) {
      var e = U.io3(k);
      var f = p.fromFocus || [W / 2, H / 2], t = p.toFocus || [W / 2, H / 2];
      var s0 = Number(p.fromScale || 1), s1 = Number(p.toScale || 1);
      g.clearRect(0, 0, W, H);
      g.save();
      g.globalAlpha = 1 - e;
      g.translate(W / 2, H / 2); g.scale(U.lerp(s0, s1 * 1.06, e), U.lerp(s0, s1 * 1.06, e));
      g.translate(-W / 2 - U.lerp(0, t[0] - f[0], e), -H / 2 - U.lerp(0, t[1] - f[1], e));
      g.drawImage(from, 0, 0);
      g.restore();
      g.save();
      g.globalAlpha = e;
      g.translate(W / 2, H / 2); g.scale(U.lerp(.94 * s1, s1, e), U.lerp(.94 * s1, s1, e));
      g.translate(-W / 2, -H / 2);
      g.drawImage(to, 0, 0);
      g.restore();
      if (p.flash) {
        g.save(); g.globalCompositeOperation = 'lighter';
        g.fillStyle = U.rgba(p.flashColor || 'cyan', .18 * Math.sin(Math.PI * e));
        g.fillRect(0, 0, W, H); g.restore();
      }
    }
  };

  window.EDITS = E;
})();
