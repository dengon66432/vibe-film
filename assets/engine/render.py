# -*- coding: utf-8 -*-
"""逐帧 seek → 截图 → PNG 管道进 ffmpeg。画面是 t 的纯函数。

用法：
  python engine/render.py <工程> --stills 12 16 20     # 原尺寸静帧
  python engine/render.py <工程> --sheet 12 14 16 18   # 拼图
  python engine/render.py <工程> --motion 12 16        # 转场拼图
  python engine/render.py <工程> --det                  # 确定性自检
  python engine/render.py <工程> --clip 10 23.5 head   # 渲染一段
  python engine/render.py <工程>                        # 全片 → renders/raw.mp4
"""
import hashlib
import http.server
import io
import os
import random
import subprocess
import sys
import threading
from pathlib import Path

ENGINE = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE))
from paths import edge_path, ffmpeg_path

BROWSER = edge_path()
FFMPEG = ffmpeg_path()
# 视频帧用 JPEG(q95) 走管道：比 PNG 快约 3-4 倍，H.264 编码前画质损失可忽略。
# 静帧 / --det 仍用 PNG 保证像素级一致。可用 VF_FRAME_QUALITY 调整（1-100）。
FRAME_QUALITY = max(1, min(100, int(os.getenv('VF_FRAME_QUALITY', '95'))))


class Handler(http.server.SimpleHTTPRequestHandler):
    proj = None

    def translate_path(self, path):
        p = path.split('?', 1)[0].split('#', 1)[0]
        if p.startswith('/engine/'):
            return str(ENGINE / p[len('/engine/'):])
        return str(self.proj / p.lstrip('/')) if p != '/' else str(self.proj / 'index.html')

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def do_GET(self):
        if self.path.startswith('/favicon'):
            self.send_response(204); self.end_headers(); return
        return super().do_GET()

    def log_message(self, *a):
        pass


def serve(proj):
    h = type('H', (Handler,), {'proj': proj})
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://127.0.0.1:{srv.server_address[1]}/'


def open_page(p, url):
    launch_args = dict(headless=True)
    if BROWSER:
        launch_args['executable_path'] = BROWSER
    b = p.chromium.launch(
        **launch_args,
        args=['--disable-lcd-text', '--run-all-compositor-stages-before-draw',
              '--force-color-profile=srgb', '--enable-unsafe-swiftshader',
              '--use-angle=swiftshader', '--disable-gpu-sandbox']
    )
    pg = b.new_page(viewport={'width': 1920, 'height': 1080}, device_scale_factor=1)
    pg.on('pageerror', lambda e: print('[pageerror]', e))
    pg.goto(url, wait_until='domcontentloaded', timeout=120000)
    pg.wait_for_function('window.READY === true', timeout=180000)
    return b, pg


def shot(pg, t):
    pg.evaluate(f'seek({t})')
    return pg.screenshot(type='png')


def shot_frame(pg, t):
    """视频逐帧截图：JPEG(q95)，显著快于 PNG；仅用于 frames() 管道。"""
    pg.evaluate(f'seek({t})')
    return pg.screenshot(type='jpeg', quality=FRAME_QUALITY)


def with_page(proj, fn):
    from playwright.sync_api import sync_playwright
    srv, url = serve(proj)
    try:
        with sync_playwright() as p:
            b, pg = open_page(p, url)
            try:
                return fn(pg)
            finally:
                b.close()
    finally:
        srv.shutdown()


def stills(proj, ts):
    d = proj / 'review'; d.mkdir(exist_ok=True)
    def go(pg):
        for t in ts:
            (d / f's_{t:07.2f}.png').write_bytes(shot(pg, t))
    with_page(proj, go)
    print('stills:', len(ts))


def sheet(proj, ts, name='sheet'):
    from PIL import Image, ImageDraw
    d = proj / 'review'; d.mkdir(exist_ok=True)
    def go(pg):
        cols = 3 if len(ts) > 4 else 2 if len(ts) > 1 else 1
        tw, th = 640, 360
        out = Image.new('RGB', (cols * tw, -(-len(ts) // cols) * th), (20, 20, 20))
        dr = ImageDraw.Draw(out)
        for i, t in enumerate(ts):
            im = Image.open(io.BytesIO(shot(pg, t))).convert('RGB').resize((tw, th), Image.LANCZOS)
            x, y = (i % cols) * tw, (i // cols) * th
            out.paste(im, (x, y))
            dr.rectangle([x, y + th - 26, x + 88, y + th], fill=(0, 0, 0))
            dr.text((x + 5, y + th - 22), f'{t:.2f}s', fill=(255, 230, 0))
        out.save(d / f'{name}.jpg', quality=90)
        print('sheet:', d / f'{name}.jpg', len(ts))
    with_page(proj, go)


def det(proj, n=10):
    """乱序重截比对 MD5；返回 True/False（供 qc.py 写入报告）。"""
    ok = {'value': False}

    def go(pg):
        end = pg.evaluate('END')
        r = random.Random(7)
        ts = [round(r.uniform(0, end), 3) for _ in range(n)]
        h1 = {t: hashlib.md5(shot(pg, t)).hexdigest() for t in ts}
        order = ts[:]; r.shuffle(order)
        bad = [t for t in order if hashlib.md5(shot(pg, t)).hexdigest() != h1[t]]
        ok['value'] = not bad
        print('deterministic' if not bad else f'NOT deterministic at {bad}', flush=True)
    with_page(proj, go)
    return ok['value']


def frames(proj, out, a=0.0, b=None, fps=60):
    def go(pg):
        end = pg.evaluate('END'); fps = pg.evaluate('FPS')
        bb = end if b is None else min(b, end)
        ff = subprocess.Popen(
            [FFMPEG, '-v', 'error', '-y', '-f', 'image2pipe', '-framerate', str(fps), '-i', '-',
             # JPEG 帧是全范围 yuvj420p：显式转回有限范围 yuv420p(tv)，保证交付规格一致
             '-vf', 'scale=in_range=full:out_range=tv,format=yuv420p', '-color_range', 'tv',
             '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '14', '-preset', 'medium',
             '-movflags', '+faststart', str(out)], stdin=subprocess.PIPE)
        n0, n1 = round(a * fps), round(bb * fps)
        for i in range(n0, n1):
            ff.stdin.write(shot_frame(pg, i / fps))
            if (i - n0) % 150 == 0:
                print(f' {i - n0}/{n1 - n0}', flush=True)
        ff.stdin.close(); ff.wait()
        print('done', out, f'{bb - a:.2f}s')
    with_page(proj, go)


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    proj = Path(a[0]).resolve()
    if not ((proj / 'engine.js').exists() or (proj / 'film.js').exists()):
        sys.exit(f'{proj} 里没有 engine.js')
    (proj / 'renders').mkdir(exist_ok=True)

    if '--probe' in a:
        def go(pg):
            print('subs', pg.evaluate('window.__subs.length'))
            print('sample', pg.evaluate('JSON.stringify(window.__subs.slice(3,6))'))
        with_page(proj, go)
    elif '--stills' in a:
        stills(proj, [float(x) for x in a[a.index('--stills') + 1:]])
    elif '--sheet' in a:
        sheet(proj, [float(x) for x in a[a.index('--sheet') + 1:]])
    elif '--motion' in a:
        i = a.index('--motion'); t0, t1 = float(a[i + 1]), float(a[i + 2])
        n = int(a[i + 3]) if len(a) > i + 3 else 12
        sheet(proj, [round(t0 + (t1 - t0) * k / (n - 1), 3) for k in range(n)], f'motion_{t0:g}-{t1:g}')
    elif '--det' in a:
        sys.exit(0 if det(proj) else 1)
    elif '--clip' in a:
        i = a.index('--clip')
        name = a[i + 3] if len(a) > i + 3 else '_clip'
        frames(proj, proj / f'renders/{name}.mp4', float(a[i + 1]), float(a[i + 2]))
    else:
        frames(proj, proj / 'renders/raw.mp4')
