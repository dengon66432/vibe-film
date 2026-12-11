/* Vibe Film 固定引擎：内容由 content.json 提供，本文件不随题材改动。 */
(function () {
  'use strict';
  var U = window.VF, C = U.C, W = U.W, H = U.H;
  var DATA = window.COMBINED_TIMINGS || [];
  var CONTENT = window.CONTENT || { contract: {}, scenes: [] };
  var FPS = (CONTENT.contract && CONTENT.contract.fps) || 60;
  var END = window.FILM_END || 90;
  // 风格：从 contract.style 读取，未声明则用 vibe（与旧工程一致）。
  var STYLE_NAME = (CONTENT.contract && CONTENT.contract.style) || window.STYLE_DEFAULT || 'vibe';
  if (U.applyStyle) U.applyStyle(STYLE_NAME);
  window.END = END; window.FPS = FPS; window.STYLE = STYLE_NAME;
  window.META = { title: (CONTENT.contract && CONTENT.contract.title) || 'Vibe Film', frames: Math.round(END * FPS) };

  var SUBS = [];
  for (var si = 0; si < DATA.length; si++) {
    var ls = DATA[si].lines;
    for (var li = 0; li < ls.length; li++) {
      var nx = ls[li + 1];
      SUBS.push({ a: ls[li].at, b: nx ? nx.at - .08 : DATA[si].sceneEnd - .10, zh: ls[li].text });
    }
  }
  function sceneIdx(t) {
    for (var i = DATA.length - 1; i >= 0; i--) if (t >= DATA[i].sceneStart) return i;
    return 0;
  }
  function activeIdx(t, s) {
    var k = 0;
    for (var i = 0; i < s.lines.length; i++) if (t >= s.lines[i].at) k = i;
    return k;
  }
  function smoothIdx(t, s) {
    var v = 0;
    for (var i = 0; i < s.lines.length; i++) v += U.ss(t, s.lines[i].at - .3, s.lines[i].at + 1.0);
    return U.clamp(v, 0, Math.max(0, s.lines.length - 1));
  }

  var out = document.getElementById('out'), ctx = out.getContext('2d');
  var bgC, grainC, bufA, bufB;
  function newCanvas(w, h) { var c = document.createElement('canvas'); c.width = w; c.height = h; return c; }

  function initBg() {
    bgC = newCanvas(W, H);
    var g = bgC.getContext('2d');
    var rnd = U.rng(7);
    if (U.BG_DRAW) {
      U.BG_DRAW(g, rnd);
      return;
    }
    // 兼容回退：未加载风格注册表时的原始深蓝背景。
    var bg = g.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, '#050b16'); bg.addColorStop(1, '#09162b');
    g.fillStyle = bg; g.fillRect(0, 0, W, H);
    var rg = g.createRadialGradient(960, 520, 80, 960, 520, 900);
    rg.addColorStop(0, 'rgba(36,110,170,.17)'); rg.addColorStop(.55, 'rgba(22,64,110,.07)'); rg.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = rg; g.fillRect(0, 0, W, H);
    g.strokeStyle = 'rgba(96,160,220,.045)'; g.lineWidth = 1;
    for (var x = 0; x <= W; x += 80) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke(); }
    for (var y = 0; y <= H; y += 80) { g.beginPath(); g.moveTo(0, y); g.lineTo(W, y); g.stroke(); }
    for (var i = 0; i < 150; i++) {
      g.fillStyle = 'rgba(190,220,255,' + (.10 + rnd() * .34).toFixed(3) + ')';
      g.fillRect(rnd() * W, rnd() * H * .92, 1.4, 1.4);
    }
    var vg = g.createRadialGradient(960, 540, 380, 960, 540, 1180);
    vg.addColorStop(0, 'rgba(0,0,0,0)'); vg.addColorStop(1, 'rgba(0,0,0,.52)');
    g.fillStyle = vg; g.fillRect(0, 0, W, H);
  }
  var grainPat = null;
  function initGrain() {
    grainC = newCanvas(256, 256);
    var g = grainC.getContext('2d'), im = g.createImageData(256, 256), d = im.data, rnd = U.rng(9001);
    for (var i = 0; i < 256 * 256; i++) {
      var v = rnd() > .5 ? 255 : 0, k = i * 4;
      d[k] = d[k + 1] = d[k + 2] = v; d[k + 3] = 255;
    }
    g.putImageData(im, 0, 0);
    // 1:1 平铺，避免拉伸成粗颗粒方块
    grainPat = ctx.createPattern(grainC, 'repeat');
  }
  // 颗粒强度：contract.grain 可配，0 关闭；默认 .026 细颗粒
  function grain(t) {
    var amt = Number((CONTENT.contract && CONTENT.contract.grain) !== undefined
      ? CONTENT.contract.grain : .026);
    if (amt <= 0 || !grainPat) return;
    var fr = Math.floor(t * FPS);
    ctx.save(); ctx.globalCompositeOperation = 'overlay'; ctx.globalAlpha = amt;
    ctx.translate(-((fr * 73) % 256), -((fr * 131) % 256));
    ctx.fillStyle = grainPat; ctx.fillRect(0, 0, W + 256, H + 256);
    ctx.restore();
  }

  function camera(g, cam, v, n, s, t) {
    var focus = cam.focus || [960, 540], drift = cam.drift || [0, 0];
    var from = cam.fromScale || 1, to = cam.toScale || 1;
    var scale = Math.exp(U.lerp(Math.log(from), Math.log(to), U.io3(U.seg(t, s.sceneStart, s.sceneEnd))));
    var cx = focus[0] + Math.sin(t * .16) * (drift[0] || 0);
    var cy = focus[1] + Math.cos(t * .13) * (drift[1] || 0);
    if (cam.follow) cx += (v - (n - 1) / 2) * cam.follow;
    g.translate(W / 2, H / 2); g.scale(scale, scale); g.translate(-cx, -cy);
  }
  var MOTIONS = window.MOTIONS || {};
  var EDITS = window.EDITS || {};
  var tmpBase, tmpLayer;
  function editStart(p, s, d, kind) {
    if (kind === 'transition' && p.preset === 'matchCut') return s.sceneEnd - d;
    if (p.at !== undefined) return Number(p.at);
    if (p.line !== undefined && s.lines[p.line]) return s.lines[p.line].at;
    return s.sceneStart;
  }
  function activeEdit(c, s, t, kind) {
    var list = c.edits || [];
    for (var i = list.length - 1; i >= 0; i--) {
      var p = list[i], def = EDITS[p.preset];
      if (!def || def.kind !== kind) continue;
      var d = Number(p.duration || (kind === 'transition' ? .45 : .6));
      var st = editStart(p, s, d, kind);
      if (t >= st && t < st + d) return { p: p, def: def, st: st, d: d };
    }
    return null;
  }
  function applyMotions(g, list, api, kind) {
    if (!list || !list.length) return;
    for (var i = 0; i < list.length; i++) {
      var m = list[i], def = MOTIONS[m.preset];
      if (!def) throw new Error('未知 motion: ' + m.preset);
      if (def.kind === kind) def.apply(g, api.t, api, m);
    }
  }
  function hud(g, idx, t, s) {
    var c = CONTENT.scenes[idx] || {}, h = c.hud || {};
    var total = CONTENT.scenes.length;
    var ha = U.ss(t, s.sceneStart, s.sceneStart + .35) * (1 - U.ss(t, s.sceneEnd - .42, s.sceneEnd - .08));
    g.save(); g.globalAlpha = ha;
    U.txt(g, h.title || c.name || '', 70, 104, 54, C.text, { weight: '600', tracking: 2, stroke: 'rgba(4,12,24,.75)', strokeW: 5 });
    U.txt(g, (h.no || ('0' + (idx + 1))) + ' / ' + total + ' · ' + (c.name || ''), 72, 152, 24, C.muted, { tracking: 1.2 });
    var p = U.seg(t, s.sceneStart, s.sceneEnd);
    g.save();
    g.fillStyle = 'rgba(92,160,220,.16)'; g.fillRect(72, 178, 360, 3);
    g.fillStyle = C.cyan; g.fillRect(72, 178, 360 * p, 3);
    g.restore();
    U.txt(g, (CONTENT.contract && CONTENT.contract.brand) || 'VIDEO', W - 70, 104, 18, 'rgba(120,175,225,.5)', { align: 'right', tracking: 3 });
    g.restore();
  }
  var MEDIA = window.MEDIA || {};
  function renderMediaLayer(buf, idx, t, layer) {
    var g = buf.x, m = MEDIA[layer.id];
    g.clearRect(0, 0, W, H);
    if (!m || !m.images || !m.images.length) {
      g.fillStyle = 'rgba(4,10,22,.96)'; g.fillRect(0, 0, W, H);
      U.txt(g, 'MEDIA · ' + (layer.id || '?'), W / 2, H / 2, 42, C.text,
        { align: 'center', weight: '600', tracking: 2 });
      return;
    }
    var fi = U.clamp(Math.round((t - m.at) * m.fps), 0, m.images.length - 1);
    var im = m.images[fi];
    if (!im || !im.complete || !im.naturalWidth) return;
    var sc = Math.min(W / im.naturalWidth, H / im.naturalHeight);
    var dw = im.naturalWidth * sc, dh = im.naturalHeight * sc;
    g.drawImage(im, (W - dw) / 2, (H - dh) / 2, dw, dh);
  }

  function renderLayer(buf, idx, t, layer) {
    var g = buf.x, s = DATA[idx], c = CONTENT.scenes[idx] || {};
    var shotName = layer.shot || c.shot;
    var shot = (window.SHOTS || {})[shotName];
    if (!shot) throw new Error('未知镜头: ' + shotName);
    var li = activeIdx(t, s), v = smoothIdx(t, s);
    var api = { s: s, params: layer.params || c.params || {}, li: li, v: v, t: t, U: U, C: C, FPS: FPS, shot: shotName };
    g.clearRect(0, 0, W, H);
    g.drawImage(bgC, 0, 0);
    g.save();
    camera(g, layer.camera || c.camera || {}, v, s.lines.length, s, t);
    applyMotions(g, layer.motion || [], api, 'camera');
    shot(g, t, api);
    g.restore();
    applyMotions(g, layer.motion || [], api, 'overlay');
  }

  function sourceLayer(src, base) {
    if (!src) return { shot: base.shot, camera: base.camera, params: base.params, motion: [] };
    if (typeof src === 'string') return { shot: src, camera: base.camera, params: base.params, motion: [] };
    if (src.type === 'media' || src.id) return { type: 'media', id: src.id || src.media };
    return {
      shot: src.shot || base.shot,
      camera: src.camera || base.camera,
      params: src.params || base.params,
      motion: src.motion || []
    };
  }

  function renderScene(buf, idx, t) {
    var s = DATA[idx], c = CONTENT.scenes[idx] || {};
    var base = { shot: c.shot, camera: c.camera, params: c.params, motion: c.motion || [] };
    var edit = activeEdit(c, s, t, 'layout');
    if (!edit) {
      renderLayer(buf, idx, t, base);
      hud(buf.x, idx, t, s);
      return;
    }
    var sec = sourceLayer(edit.p.source, base);
    renderLayer(tmpBase, idx, t, base);
    if (sec.type === 'media') renderMediaLayer(tmpLayer, idx, t, sec);
    else renderLayer(tmpLayer, idx, t, sec);
    var api = { s: s, t: t, U: U, C: C, FPS: FPS, editStart: edit.st,
                li: activeIdx(t, s), v: smoothIdx(t, s) };
    edit.def.compose(buf.x, tmpBase.c, tmpLayer.c, edit.p, api);
    hud(buf.x, idx, t, s);
  }

  function drawTracked(g, str, x, y, size, spacing, color, stroke) {
    g.font = '400 ' + size + 'px "Microsoft YaHei","PingFang SC",sans-serif';
    g.fillStyle = color; g.textAlign = 'left'; g.textBaseline = 'alphabetic';
    var ch = str.split(''), ws = [], total = 0;
    for (var i = 0; i < ch.length; i++) { var w = g.measureText(ch[i]).width; ws.push(w); total += w + spacing; }
    total -= spacing;
    var p = x - total / 2;
    g.lineJoin = 'round'; g.lineWidth = 5; g.strokeStyle = stroke;
    for (var j = 0; j < ch.length; j++) { g.strokeText(ch[j], p, y); g.fillText(ch[j], p, y); p += ws[j] + spacing; }
  }
  function drawSubs(t) {
    var cur = null;
    for (var i = 0; i < SUBS.length; i++) if (t >= SUBS[i].a && t < SUBS[i].b) cur = SUBS[i];
    if (!cur) return;
    var env = U.fade(t, cur.a, cur.b, .22, .22);
    if (env <= .001) return;
    var y = H * .88;
    var lines = cur.zh.length > 26 ? [cur.zh.slice(0, Math.ceil(cur.zh.length / 2)), cur.zh.slice(Math.ceil(cur.zh.length / 2))] : [cur.zh];
    ctx.save(); ctx.globalAlpha = env;
    for (var k = 0; k < lines.length; k++) {
      drawTracked(ctx, lines[k], W / 2, y + k * 54, 34, 3.2, 'rgba(248,251,255,.97)', 'rgba(3,9,20,.92)');
    }
    ctx.restore();
  }
  var bloomC = newCanvas(480, 270), bloomX = bloomC.getContext('2d');
  function bloom() {
    bloomX.clearRect(0, 0, 480, 270);
    bloomX.filter = 'blur(3px)'; bloomX.drawImage(out, 0, 0, 480, 270); bloomX.filter = 'none';
    ctx.save(); ctx.globalCompositeOperation = 'lighter';
    ctx.globalAlpha = .15; ctx.drawImage(bloomC, 0, 0, W, H);
    ctx.globalAlpha = .09; ctx.drawImage(bloomC, 0, 0, W, H);
    ctx.restore();
  }
  window.seek = function (t) {
    t = U.clamp(t, 0, END - 1 / FPS);
    var idx = sceneIdx(t), s = DATA[idx], en = s.sceneEnd, tr = .30, mix = -1;
    var cut = idx < DATA.length - 1 ? activeEdit(CONTENT.scenes[idx] || {}, s, t, 'transition') : null;
    if (cut) tr = cut.d;
    if (idx < DATA.length - 1 && t > en - tr) {
      renderScene(bufA, idx, t); renderScene(bufB, idx + 1, t);
      mix = U.ss(t, en - tr, en);
    } else {
      renderScene(bufA, idx, t);
    }
    ctx.clearRect(0, 0, W, H);
    if (cut) {
      var api = { s: s, t: t, U: U, C: C, FPS: FPS, editStart: cut.st };
      cut.def.compose(ctx, bufA.c, bufB.c, U.seg(t, cut.st, cut.st + cut.d), cut.p, api);
    } else {
      ctx.drawImage(bufA.c, 0, 0);
      if (mix >= 0) { ctx.globalAlpha = mix; ctx.drawImage(bufB.c, 0, 0); ctx.globalAlpha = 1; }
    }
    bloom();
    var sg = ctx.createLinearGradient(0, H * .84, 0, H);
    sg.addColorStop(0, 'rgba(3,9,20,0)'); sg.addColorStop(1, 'rgba(3,9,20,.58)');
    ctx.fillStyle = sg; ctx.fillRect(0, H * .84, W, H * .16);
    drawSubs(t);
    grain(t);
    var fv = U.ss(t, END - .55, END - .08);
    if (fv > .001) { ctx.fillStyle = 'rgba(3,7,17,' + fv.toFixed(3) + ')'; ctx.fillRect(0, 0, W, H); }
  };

  window.events = function () { return []; };
  window.__subs = SUBS;
  initBg(); initGrain();
  bufA = { c: newCanvas(W, H) }; bufA.x = bufA.c.getContext('2d');
  bufB = { c: newCanvas(W, H) }; bufB.x = bufB.c.getContext('2d');
  tmpBase = { c: newCanvas(W, H) }; tmpBase.x = tmpBase.c.getContext('2d');
  tmpLayer = { c: newCanvas(W, H) }; tmpLayer.x = tmpLayer.c.getContext('2d');

  function start() {
    window.seek(0);
    window.READY = true;
  }
  function preloadMedia() {
    var manifest = window.MEDIA_MANIFEST || {};
    var ids = Object.keys(manifest);
    if (!ids.length) { start(); return; }
    var pending = 0;
    ids.forEach(function (id) {
      var m = manifest[id];
      MEDIA[id] = { at: m.at, fps: m.fps, images: [] };
      for (var i = 1; i <= m.count; i++) {
        (function (idx) {
          pending++;
          var img = new Image();
          img.onload = img.onerror = function () {
            MEDIA[id].images[idx] = img;
            pending--;
            if (pending === 0) start();
          };
          img.src = 'media/' + id + '/frames/' + String(idx + 1).padStart(6, '0') + '.png';
        })(i - 1);
      }
    });
  }
  preloadMedia();
})();
