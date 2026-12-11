#!/usr/bin/env python3
"""Turn one illustrated Katha / Baat post into a 9:16 Instagram Reel (1080x1920, 30 fps, H.264 + AAC).

Usage: python3 reel_render.py reel.json base_image.png out.mp4

reel.json:
{"handle": "@krishna.speaks.truth", "series": "कथा और सच · Story & Truth", "tag": "📜 महाभारत · भीष्म पर्व",
 "scenes": [
   {"kind": "hook",  "hi": "...", "en": "...", "dur": 3.0, "focus": [0.5, 0.55], "zoom": [1.00, 1.10]},
   {"kind": "story", "label": "कहानी", "hi": "...", "en": "...", "dur": 5.5, "focus": [0.35, 0.6], "zoom": [1.15, 1.25]},
   {"kind": "card",  "label": "सच · SOURCE", "title": "मूल महाभारत में है ✓", "hi": "...", "en": "...", "dur": 4.5},
   {"kind": "end",   "hi": "इसे उस दोस्त को भेजें जो …", "en": "Send this to …", "sub": "पूरी कथा और स्रोत caption में 👇", "dur": 3.5}
 ]}
focus = point of the illustration (0..1 of width, height) kept centred; zoom = start/end zoom (1.0 = image just covers the frame).
Text sits in the top part of the frame, over the sky, clear of Instagram's top bar and bottom caption area.
Music: an original synthesized tanpura drone (no licensed audio), mixed quietly.
"""
import json, sys, html, shutil, subprocess, wave
from pathlib import Path
import numpy as np, cv2
from playwright.sync_api import sync_playwright

W, H, FPS, FADE = 1080, 1920, 30, 0.35
E = html.escape

CSS = """
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:1080px;height:1920px;background:transparent;font-family:'Mukta',sans-serif;overflow:hidden}
.shade{position:absolute;left:0;right:0;top:0;height:1100px;background:linear-gradient(rgba(25,12,8,.80),rgba(25,12,8,.55) 55%,rgba(25,12,8,0))}
.dim{position:absolute;inset:0;background:rgba(25,12,8,.72)}
.box{position:absolute;top:230px;left:80px;right:80px;text-align:center;color:#fff;text-shadow:0 3px 18px rgba(0,0,0,.55)}
.series{display:inline-block;background:#7A1F12;color:#FBF3E4;border-radius:44px;padding:10px 30px;font:700 34px 'Mukta';text-shadow:none}
.tag{font:700 34px 'Mukta';color:#FFE7A3;margin-top:22px}
.hook{font:800 92px 'Mukta';line-height:1.22;margin-top:34px;text-wrap:balance}
.hooken{font:italic 500 44px 'Playfair Display';color:#FFE7A3;margin-top:22px;text-wrap:balance}
.lab{display:inline-block;font:700 34px 'Mukta';background:rgba(255,231,163,.95);color:#5a1a10;border-radius:36px;padding:6px 28px;text-shadow:none}
.hi{font:700 62px 'Mukta';line-height:1.42;margin-top:26px;text-wrap:balance}
.en{font:italic 500 40px 'Playfair Display';line-height:1.42;color:#FFE7A3;margin-top:22px;text-wrap:balance}
.card{position:absolute;top:330px;left:70px;right:70px;background:rgba(251,243,228,.96);border-radius:36px;padding:56px 54px;text-align:center;color:#4A1C14;box-shadow:0 10px 40px rgba(0,0,0,.35)}
.card .lab{background:#7A1F12;color:#FBF3E4}
.ctitle{font:800 64px 'Mukta';color:#7A1F12;margin-top:26px;line-height:1.3}
.chi{font:600 52px 'Mukta';line-height:1.45;margin-top:22px;text-wrap:balance}
.cen{font:italic 500 38px 'Playfair Display';color:#8B4513;line-height:1.4;margin-top:18px;text-wrap:balance}
.send{font:800 70px 'Mukta';line-height:1.32;margin-top:30px;text-wrap:balance}
.sub{font:600 42px 'Mukta';color:#FFE7A3;margin-top:40px}
.handle{font:700 44px 'Lato','Mukta';margin-top:34px;color:#fff}
"""


def overlay_html(s, d):
    k = s['kind']
    if k == 'hook':
        return (f"<div class='shade'></div><div class='box'><div class='series'>{E(d.get('series',''))}</div>"
                f"<div class='tag'>{E(d.get('tag',''))}</div><div class='hook'>{E(s['hi'])}</div>"
                f"<div class='hooken'>{E(s.get('en',''))}</div></div>")
    if k == 'story':
        return (f"<div class='shade'></div><div class='box'><div class='lab'>{E(s.get('label',''))}</div>"
                f"<div class='hi'>{E(s['hi'])}</div><div class='en'>{E(s.get('en',''))}</div></div>")
    if k == 'card':
        return (f"<div class='dim' style='background:rgba(25,12,8,.45)'></div><div class='card'><div class='lab'>{E(s.get('label',''))}</div>"
                + (f"<div class='ctitle'>{E(s['title'])}</div>" if s.get('title') else '')
                + f"<div class='chi'>{E(s['hi'])}</div><div class='cen'>{E(s.get('en',''))}</div></div>")
    if k == 'end':
        return (f"<div class='dim'></div><div class='box' style='top:420px'><div style='font-size:110px'>📤</div>"
                f"<div class='send'>{E(s['hi'])}</div><div class='hooken'>{E(s.get('en',''))}</div>"
                f"<div class='sub'>{E(s.get('sub',''))}</div><div class='handle'>{E(d['handle'])}</div></div>")
    raise ValueError(k)


def render_overlays(d, tmp):
    paths = []
    with sync_playwright() as p:
        kw = {'executable_path': shutil.which('google-chrome')} if shutil.which('google-chrome') else {}
        b = p.chromium.launch(**kw)
        pg = b.new_page(viewport={'width': W, 'height': H})
        for i, s in enumerate(d['scenes']):
            pg.set_content(f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{overlay_html(s, d)}</body></html>")
            pg.evaluate("document.fonts.ready")
            f = tmp / f'ov{i}.png'
            pg.screenshot(path=str(f), omit_background=True)
            paths.append(f)
        b.close()
    return paths


def load_overlay(path):
    im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)  # BGRA
    a = im[:, :, 3:4]
    pre = cv2.multiply(im[:, :, :3], cv2.merge([a, a, a]), scale=1 / 255)  # premultiplied colour
    inv = cv2.merge([255 - a] * 3)
    return pre, inv


def tanpura(seconds, sr=44100):
    """Original tanpura-like drone: plucked Pa-Sa'-Sa'-Sa cycle with rich harmonics and slow decay."""
    t_total = int(seconds * sr)
    out = np.zeros(t_total, np.float32)
    sa = 138.6  # C#3
    notes = [sa * 1.5 / 2 * 2 / 2, sa * 2 / 2 * 2 / 2, sa, sa / 2]  # Pa(low), Sa, Sa, Sa(low)
    notes = [sa * 0.75, sa, sa, sa * 0.5]
    period, gap = 4.0, 1.0
    n = int(4.5 * sr)
    tt = np.arange(n) / sr
    env = np.exp(-tt / 1.6) * (1 - np.exp(-tt / 0.01))
    k = 0
    for start in np.arange(0, seconds, gap):
        f = notes[k % 4]; k += 1
        tone = np.zeros(n, np.float32)
        for h in range(1, 14):
            tone += (np.sin(2 * np.pi * f * h * tt + h) * (0.9 ** h) * (1.0 + 0.35 * np.sin(2 * np.pi * 0.7 * tt * h))).astype(np.float32)
        tone *= env
        s0 = int(start * sr)
        e0 = min(t_total, s0 + n)
        out[s0:e0] += tone[:e0 - s0]
    out /= np.max(np.abs(out)) + 1e-9
    fade = int(1.2 * sr)
    out[:fade] *= np.linspace(0, 1, fade); out[-fade:] *= np.linspace(1, 0, fade)
    return (out * 0.22 * 32767).astype(np.int16), sr


def main(src, base, out_mp4):
    d = json.loads(Path(src).read_text(encoding='utf-8'))
    tmp = Path(out_mp4).with_suffix('.tmp'); tmp.mkdir(parents=True, exist_ok=True)
    ovs = [load_overlay(p) for p in render_overlays(d, tmp)]
    img = cv2.imread(base)
    ih, iw = img.shape[:2]
    cover = max(W / iw, H / ih)
    up = 1.35  # headroom for zoom
    big = cv2.resize(img, (int(iw * cover * up), int(ih * cover * up)), interpolation=cv2.INTER_LANCZOS4)
    bh, bw = big.shape[:2]
    total = sum(s['dur'] for s in d['scenes'])
    nframes = int(round(total * FPS))
    wav = tmp / 'music.wav'
    pcm, sr = tanpura(total + 0.5)
    with wave.open(str(wav), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS),
                           '-i', '-', '-i', str(wav), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p',
                           '-c:a', 'aac', '-b:a', '128k', '-shortest', '-movflags', '+faststart', str(out_mp4)], stdin=subprocess.PIPE)
    starts = np.cumsum([0] + [s['dur'] for s in d['scenes']])
    prev_focus = None
    for fi in range(nframes):
        t = fi / FPS
        si = min(int(np.searchsorted(starts, t, side='right')) - 1, len(d['scenes']) - 1)
        s = d['scenes'][si]
        u = (t - starts[si]) / s['dur']
        ue = u * u * (3 - 2 * u)
        fx, fy = s.get('focus', [0.5, 0.5])
        z0, z1 = s.get('zoom', [1.0, 1.08])
        z = (z0 + (z1 - z0) * ue) / up  # scale applied to `big`
        # keep focus point centred, clamp so the frame stays inside the image
        cx, cy = fx * bw, fy * bh
        ox = min(max(W / 2 - cx * z, W - bw * z), 0)
        oy = min(max(H / 2 - cy * z, H - bh * z), 0)
        M = np.float32([[z, 0, ox], [0, z, oy]])
        frame = cv2.warpAffine(big, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        pre, inv = ovs[si]
        comp = cv2.add(cv2.multiply(frame, inv, scale=1 / 255), pre)
        tin, tout = t - starts[si], starts[si + 1] - t
        a = min(1.0, tin / FADE, tout / FADE) if si < len(d['scenes']) - 1 else min(1.0, tin / FADE)
        if si == 0: a = min(1.0, max(a, tout / FADE))  # hook visible from frame 0
        if a < 1.0:
            comp = cv2.addWeighted(comp, a, frame, 1 - a, 0)
        ff.stdin.write(comp.tobytes())
    ff.stdin.close(); ff.wait()
    shutil.rmtree(tmp, ignore_errors=True)
    print(out_mp4, f'{total:.1f}s')


if __name__ == '__main__':
    main(*sys.argv[1:4])
