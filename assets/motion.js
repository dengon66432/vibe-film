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

  // 闭式弹簧：v(x)=1-e^(-z*w*x)*(cos(wd*x)+(z*w/wd)*sin(wd*x))，x=距触发点的秒数。
  // 无跨帧状态，任意 t 可单独求值；目标多次改变时用 springStack 叠加，动作连续。
  function spring(x, w, z) {
    if (x <= 0) return 0;
    var wd = w * Math.sqrt(1 - z * z);
    return 1 - Math.exp(-z * w * x) * (Math.cos(wd * x) + (z * w / wd) * Math.sin(wd * x));
  }
  var SPRING_PRESETS = {
    snappy: [24, 0.8],   // 按钮/指示条：快而利落
    normal: [15, 0.72],  // 卡片/镜头：默认
    heavy: [10, 0.92],   // 大字/Logo 定版：沉、几乎不回弹
    bouncy: [18, 0.45]   // 贴纸/吉祥物：活泼回弹
  };
  M.springIn = {
    kind: 'camera',
    apply: function (g, t, api, p) {
      var cfg = SPRING_PRESETS[p.feel || 'normal'] || SPRING_PRESETS.normal;
      var x = t - start(p, api);
      var s = spring(x, cfg[0], cfg[1]);
      var amt = Number(p.amount || .12);
      centerScale(g, 1 - amt * (1 - s), 0, 0, p.focus);
    }
  };
  M.springPop = {
    kind: 'overlay',
    apply: function (g, t, api, p) {
      var cfg = SPRING_PRESETS[p.feel || 'bouncy'] || SPRING_PRESETS.bouncy;
      var x = t - start(p, api);
      var s = spring(x, cfg[0], cfg[1]);
      if (s <= .001) return;
      var at = p.at || [960, 540];
      g.save(); g.globalCompositeOperation = 'lighter';
      var rnd = U.rng(Number(p.seed || 1337)), n = Number(p.count || 28);
      for (var i = 0; i < n; i++) {
        var a = rnd() * 6.2832, rad = (40 + rnd() * 200) * s;
        g.fillStyle = U.rgba(p.color || (i % 3 === 0 ? 'amber' : 'cyan'), Math.max(0, 1 - s) * .7);
        g.fillRect(at[0] + Math.cos(a) * rad, at[1] + Math.sin(a) * rad * .8, 3, 3);
      }
      g.restore();
    }
  };

  window.MOTIONS = M;
  window.SPRING_PRESETS = SPRING_PRESETS;
})();
