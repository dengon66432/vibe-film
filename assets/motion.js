/* Phase 1：运镜与动效语法。所有预设都是 t 的纯函数，无跨帧状态。 */
(function () {
  'use strict';
  var U = window.VF, C = U.C, W = U.W, H = U.H;
  var M = {};

  function start(p, api) {
    if (p.at !== undefined) return Number(p.at);
    if (p.line !== undefined && api.s.lines[p.line]) return api.s.lines[p.line].at;
    return api.s.sceneStart;
  }
  function span(p, api, fallback) {
    var st = start(p, api), d = Number(p.duration || fallback || .6);
    return { st: st, d: d, k: U.seg(api.t, st, st + d), env: Math.sin(Math.PI * U.seg(api.t, st, st + d)) };
  }
  function centerScale(g, scale, dx, dy, focus) {
    var f = focus || [W / 2, H / 2];
    g.translate(f[0], f[1]);
    g.scale(scale, scale);
    g.translate(-f[0] + (dx || 0), -f[1] + (dy || 0));
  }

  // ---------- camera 类：在 shot 之前叠加变换 ----------

  M.push = {
    kind: 'camera',
    apply: function (g, t, api, p) {
      var w = span(p, api, 1.2), k = U.io3(w.k);
      var amount = Number(p.amount || .08);
      centerScale(g, 1 + amount * k, 0, 0, p.focus);
    }
  };

  M.whip = {
    kind: 'camera',
    apply: function (g, t, api, p) {
      var w = span(p, api, .45);
      var amp = Number(p.distance || 90) * (p.direction === -1 ? -1 : 1);
      g.translate(amp * w.env, Number(p.lift || 0) * w.env);
      if (p.rot) g.rotate(p.rot * w.env);
    }
  };

  M.dollyZoom = {
    kind: 'camera',
    apply: function (g, t, api, p) {
      var w = span(p, api, .9), k = U.io3(w.k);
      var amount = Number(p.amount || .12), shift = Number(p.shift || 70);
      centerScale(g, 1 + amount * k, shift * k, 0, p.focus);
    }
  };

  M.drift = {
    kind: 'camera',
    apply: function (g, t, api, p) {
      var ax = Number(p.x || 12), ay = Number(p.y || 6), sp = Number(p.speed || .16);
      var lt = t - api.s.sceneStart;
      g.translate(Math.sin(lt * sp) * ax, Math.cos(lt * sp * .82) * ay);
    }
  };

  // ---------- overlay 类：在 shot 之后、HUD 之前绘制 ----------

  M.lightSweep = {
    kind: 'overlay',
    apply: function (g, t, api, p) {
      var w = span(p, api, .7);
      if (w.env <= .001) return;
      var col = p.color || 'cyan';
      var x = U.lerp(-500, W + 500, w.k), y = p.y || H * .45;
      g.save();
      g.globalCompositeOperation = 'lighter';
      g.translate(x, y); g.rotate(p.angle || -.35);
      var wd = Number(p.width || 260), ht = Number(p.height || H * 1.8);
      var lg = g.createLinearGradient(-wd / 2, 0, wd / 2, 0);
      lg.addColorStop(0, U.rgba(col, 0));
      lg.addColorStop(.5, U.rgba(col, .22 * w.env));
      lg.addColorStop(1, U.rgba(col, 0));
      g.fillStyle = lg; g.fillRect(-wd / 2, -ht / 2, wd, ht);
      g.restore();
    }
  };

  M.particleBurst = {
    kind: 'overlay',
    apply: function (g, t, api, p) {
      var w = span(p, api, 1.1), age = t - w.st;
      if (age < 0 || age > w.d) return;
      var at = p.at || [960, 540], n = Number(p.count || 64);
      var rnd = U.rng(Number(p.seed || 4242)), alpha = 1 - age / w.d;
      g.save(); g.globalCompositeOperation = 'lighter';
      for (var i = 0; i < n; i++) {
        var a = rnd() * 6.2832, sp = (60 + rnd() * 240) * age;
        var x = at[0] + Math.cos(a) * sp, y = at[1] + Math.sin(a) * sp * .7;
        g.fillStyle = U.rgba(p.color || (i % 4 === 0 ? 'amber' : 'cyan'), alpha * (.35 + rnd() * .6));
        g.fillRect(x, y, 2 + rnd() * 4, 2 + rnd() * 4);
      }
      g.restore();
    }
  };

  M.glitch = {
    kind: 'overlay',
    apply: function (g, t, api, p) {
      var w = span(p, api, .4);
      if (w.env <= .001) return;
      var frame = Math.floor(t * (api.FPS || 60) / 3);
      var rnd = U.rng(Number(p.seed || 808) + frame), n = Number(p.slices || 5);
      g.save(); g.globalAlpha = .55 * w.env;
      for (var i = 0; i < n; i++) {
        var y = rnd() * H, h = 4 + rnd() * 22, dx = (rnd() - .5) * Number(p.jitter || 26);
        g.fillStyle = U.rgba(i % 2 ? 'cyan' : 'violet', .10 + rnd() * .16);
        g.fillRect(dx, y, W, h);
      }
      g.restore();
    }
  };

  M.vignettePulse = {
    kind: 'overlay',
    apply: function (g, t, api, p) {
      var w = span(p, api, 1.0);
      if (w.env <= .001) return;
      var rg = g.createRadialGradient(W / 2, H / 2, Number(p.inner || 300), W / 2, H / 2, Number(p.outer || 1050));
      rg.addColorStop(0, 'rgba(0,0,0,0)');
      rg.addColorStop(1, 'rgba(0,0,0,' + (.28 * w.env).toFixed(3) + ')');
      g.fillStyle = rg; g.fillRect(0, 0, W, H);
    }
  };

  window.MOTIONS = M;
})();
