/* 风格注册表：把「配色 + 背景质感 + 字体」从引擎里抽出来，按 contract.style 选择。
   每个风格只提供静态配置与确定性绘制函数，画面仍是 t 的纯函数。 */
(function () {
  'use strict';
  var U = window.VF, W = U.W, H = U.H;
  var S = {};

  // 调色板覆盖：键与 U.C 一致。未列出的键沿用默认。
  // bgDraw(g, rnd)：确定性背景；rnd 为固定种子随机源。
  function grid(g, color, step) {
    g.save(); g.strokeStyle = color; g.lineWidth = 1;
    for (var x = 0; x <= W; x += step) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke(); }
    for (var y = 0; y <= H; y += step) { g.beginPath(); g.moveTo(0, y); g.lineTo(W, y); g.stroke(); }
    g.restore();
  }
  function stars(g, rnd, n, alpha) {
    for (var i = 0; i < n; i++) {
      g.fillStyle = 'rgba(220,235,255,' + (alpha * (.25 + rnd() * .75)).toFixed(3) + ')';
      g.fillRect(rnd() * W, rnd() * H * .92, 1.2, 1.2);
    }
  }
  function vignette(g, outer, strength) {
    var rg = g.createRadialGradient(960, 540, 380, 960, 540, outer);
    rg.addColorStop(0, 'rgba(0,0,0,0)'); rg.addColorStop(1, 'rgba(0,0,0,' + strength + ')');
    g.fillStyle = rg; g.fillRect(0, 0, W, H);
  }

  // 默认：深蓝科技（与历史作品一致，保证向后兼容）
  S.vibe = {
    label: '深蓝科技',
    colors: { bg: '#050b16', cyan: '#5ce1ff', mint: '#46f0c0', violet: '#9b8cff', amber: '#ffc36b', text: '#eaf6ff', muted: 'rgba(150,195,240,.78)' },
    font: '"Microsoft YaHei","PingFang SC",sans-serif',
    bgDraw: function (g, rnd) {
      var bg = g.createLinearGradient(0, 0, 0, H);
      bg.addColorStop(0, '#050b16'); bg.addColorStop(1, '#09162b');
      g.fillStyle = bg; g.fillRect(0, 0, W, H);
      var rg = g.createRadialGradient(960, 520, 80, 960, 520, 900);
      rg.addColorStop(0, 'rgba(36,110,170,.17)'); rg.addColorStop(.55, 'rgba(22,64,110,.07)'); rg.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = rg; g.fillRect(0, 0, W, H);
      grid(g, 'rgba(96,160,220,.045)', 80);
      stars(g, rnd, 150, .34);
      vignette(g, 1180, .52);
    }
  };

  // 水墨宣纸：浅底深字，朱红点缀，印章感。反「深底亮字」默认风格。
  S.ink = {
    label: '水墨宣纸',
    colors: { bg: '#f2ece0', cyan: '#1f5a50', mint: '#2d6b4a', violet: '#564a78', amber: '#a33224', text: '#1a1e24', muted: 'rgba(40,46,58,.92)' },
    font: '"Songti SC","SimSun","Noto Serif CJK SC",serif',
    bgDraw: function (g, rnd) {
      g.fillStyle = '#f2ece0'; g.fillRect(0, 0, W, H);
      // 纸纤维与淡墨渍
      for (var i = 0; i < 900; i++) {
        g.fillStyle = 'rgba(90,80,60,' + (.02 + rnd() * .05).toFixed(3) + ')';
        g.fillRect(rnd() * W, rnd() * H, 1 + rnd() * 2, 1);
      }
      for (var j = 0; j < 5; j++) {
        var cx = rnd() * W, cy = rnd() * H, rr = 180 + rnd() * 320;
        var rg = g.createRadialGradient(cx, cy, 10, cx, cy, rr);
        rg.addColorStop(0, 'rgba(40,48,58,.05)'); rg.addColorStop(1, 'rgba(40,48,58,0)');
        g.fillStyle = rg; g.fillRect(0, 0, W, H);
      }
      vignette(g, 1250, .10);
    }
  };

  // 终端：黑底荧光绿，等宽字，扫描线，黑客帝国式克制
  S.terminal = {
    label: '终端绿',
    colors: { bg: '#020805', cyan: '#46f0a0', mint: '#8dffc4', violet: '#7fd0a0', amber: '#d6ff5c', text: '#c8ffd8', muted: 'rgba(120,220,160,.72)' },
    font: '"Consolas","SFMono-Regular","Courier New",monospace',
    bgDraw: function (g, rnd) {
      g.fillStyle = '#020805'; g.fillRect(0, 0, W, H);
      grid(g, 'rgba(70,240,160,.055)', 48);
      g.fillStyle = 'rgba(70,240,160,.035)'; g.fillRect(0, 0, W, H);
      // 扫描线
      g.fillStyle = 'rgba(0,0,0,.16)';
      for (var y = 0; y < H; y += 4) g.fillRect(0, y, W, 2);
      stars(g, rnd, 60, .2);
      vignette(g, 1150, .6);
    }
  };

  // 暖阳：琥珀橙 + 深棕，落日渐变，柔和温暖
  S.ember = {
    label: '暖阳琥珀',
    colors: { bg: '#1a0d08', cyan: '#ffd08a', mint: '#ffb26b', violet: '#c98a7a', amber: '#ff7a45', text: '#fff1dc', muted: 'rgba(255,205,160,.78)' },
    font: '"Microsoft YaHei","PingFang SC",sans-serif',
    bgDraw: function (g, rnd) {
      var bg = g.createLinearGradient(0, 0, W, H);
      bg.addColorStop(0, '#1a0d08'); bg.addColorStop(.6, '#2a120b'); bg.addColorStop(1, '#3d1a0d');
      g.fillStyle = bg; g.fillRect(0, 0, W, H);
      var rg = g.createRadialGradient(1440, 300, 40, 1440, 300, 1100);
      rg.addColorStop(0, 'rgba(255,150,70,.20)'); rg.addColorStop(1, 'rgba(255,120,50,0)');
      g.fillStyle = rg; g.fillRect(0, 0, W, H);
      grid(g, 'rgba(255,190,130,.035)', 90);
      stars(g, rnd, 90, .28);
      vignette(g, 1200, .5);
    }
  };

  // 蓝图：工程图纸，靛蓝底 + 白线网格 + 青色标注，结构感
  S.blueprint = {
    label: '工程蓝图',
    colors: { bg: '#071a33', cyan: '#8fd4ff', mint: '#9fe6d2', violet: '#b7aaff', amber: '#ffd98a', text: '#eaf4ff', muted: 'rgba(180,215,255,.8)' },
    font: '"Microsoft YaHei","PingFang SC",sans-serif',
    bgDraw: function (g, rnd) {
      g.fillStyle = '#071a33'; g.fillRect(0, 0, W, H);
      grid(g, 'rgba(150,200,255,.12)', 60);
      grid(g, 'rgba(150,200,255,.055)', 12);
      // 图纸角标
      g.save(); g.strokeStyle = 'rgba(160,210,255,.18)'; g.lineWidth = 2;
      g.strokeRect(48, 48, W - 96, H - 96);
      g.beginPath(); g.moveTo(48, 220); g.lineTo(W - 48, 220); g.stroke();
      g.restore();
      stars(g, rnd, 40, .18);
      vignette(g, 1200, .42);
    }
  };

  // 杂志：深炭灰 + 象牙白 + 正红，大字号编辑感，留白多
  S.editorial = {
    label: '杂志编辑',
    colors: { bg: '#111114', cyan: '#e8e3da', mint: '#cfd8cf', violet: '#c9bcd6', amber: '#e8453c', text: '#f6f2ea', muted: 'rgba(230,224,214,.7)' },
    font: '"Georgia","Songti SC","Microsoft YaHei",serif',
    bgDraw: function (g, rnd) {
      g.fillStyle = '#111114'; g.fillRect(0, 0, W, H);
      // 大面积留白块编辑感
      g.fillStyle = 'rgba(246,242,234,.025)'; g.fillRect(90, 90, W - 180, H - 180);
      g.strokeStyle = 'rgba(246,242,234,.09)'; g.lineWidth = 1;
      g.strokeRect(90, 90, W - 180, H - 180);
      g.fillStyle = 'rgba(232,69,60,.5)'; g.fillRect(90, 90, 160, 6);
      vignette(g, 1300, .25);
    }
  };

  window.STYLES = S;
  window.STYLE_DEFAULT = 'vibe';
})();
