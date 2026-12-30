#!/usr/bin/env python3
"""Hook-first illustrated Katha (reel variant of katha_render.py).
Order: hook (full) -> story slides with label + optional source chip -> lesson card -> tomorrow card.
No swipe cue; 'Katha N' small at the bottom of the cover only."""
import json, sys, html, shutil, base64
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
W, H = 1080, 1350
E = html.escape
def crop_variant(img, mode):
    w, h = img.size
    if mode == 'full': return img.resize((W, H), Image.LANCZOS)
    cw, ch = int(w*0.74), int(h*0.74); top = int(h*0.04)
    left = {'left': 0, 'right': w-cw, 'mid': (w-cw)//2}[mode]
    return img.crop((left, top, left+cw, top+ch)).resize((W, H), Image.LANCZOS)
CSS = """
*{margin:0;padding:0;box-sizing:border-box}
body{width:1080px;height:1350px;position:relative;overflow:hidden;font-family:'Mukta',sans-serif}
.bg{position:absolute;inset:0;background-size:cover}
.shade{position:absolute;left:0;right:0;top:0;height:760px;background:linear-gradient(rgba(30,15,10,.70),rgba(30,15,10,.35) 65%,rgba(30,15,10,0))}
.box{position:absolute;top:64px;left:64px;right:64px;text-align:center;color:#fff;text-shadow:0 2px 14px rgba(0,0,0,.55)}
.series{display:inline-block;background:#7A1F12;color:#FBF3E4;border-radius:40px;padding:8px 26px;font:700 26px 'Mukta';text-shadow:none}
.tag{font:700 28px 'Lato','Mukta';letter-spacing:2px;color:#FFE7A3;margin-top:14px}
.hook{font:800 78px 'Mukta';line-height:1.22;margin-top:22px;text-wrap:balance}
.hooken{font:italic 500 38px 'Playfair Display';color:#FFE7A3;margin-top:14px;text-wrap:balance}
.lab{display:inline-block;font:700 28px 'Mukta';background:rgba(255,231,163,.94);color:#5a1a10;border-radius:30px;padding:4px 24px;text-shadow:none}
.chip{display:inline-block;font:700 26px 'Mukta','Lato';background:#7A1F12;color:#FBF3E4;border-radius:30px;padding:4px 22px;margin-left:10px;text-shadow:none}
.hi{font:700 48px 'Mukta';line-height:1.4;margin-top:18px;text-wrap:balance}
.en{font:italic 500 31px 'Playfair Display';line-height:1.42;color:#FFE7A3;margin-top:14px;text-wrap:balance}
.kn{position:absolute;bottom:34px;left:0;right:0;text-align:center;font:700 30px 'Lato';color:rgba(255,255,255,.95);text-shadow:0 1px 10px rgba(0,0,0,.8);letter-spacing:2px}
.h{position:absolute;bottom:34px;right:44px;font:600 26px 'Lato';color:rgba(255,255,255,.92);text-shadow:0 1px 8px rgba(0,0,0,.7)}
.card{position:absolute;inset:0;background:#FBF3E4;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:90px;color:#4A1C14}
.clab{font:700 30px 'Lato','Mukta';letter-spacing:3px;color:#B5651D;margin-bottom:26px}
.les{font:700 52px 'Mukta';color:#7A1F12;line-height:1.45}
.ven{font:italic 32px 'Playfair Display';color:#8B4513;margin-top:20px;line-height:1.4}
.tm{font:800 60px 'Mukta';color:#7A1F12;line-height:1.3;margin-top:14px}
.v{font:600 36px 'Mukta';color:#4A1C14;margin-top:30px;line-height:1.45}
.q{background:#fff8ec;border:3px solid #C8862A;border-radius:24px;padding:26px 36px;margin-top:34px;font:700 36px 'Mukta';color:#7A1F12;line-height:1.4}
.ch{font:600 26px 'Lato';color:#B5651D;position:absolute;bottom:34px;right:44px}
"""
def main(src, base, out):
    d = json.loads(Path(src).read_text(encoding='utf-8'))
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    for f in out.glob('slide_*.jpg'): f.unlink()
    img = Image.open(base).convert('RGB'); pages = []
    for i, s in enumerate(d['slides'], 1):
        tmp = out/'_bg.jpg'; crop_variant(img, s.get('crop','full')).save(tmp, quality=92)
        b64 = base64.b64encode(tmp.read_bytes()).decode(); tmp.unlink()
        if i == 1:
            body = (f"<div class='series'>कथा और सच · Story &amp; Truth</div><div class='tag'>{E(d['tag'])}</div>"
                    f"<div class='hook'>{E(s['hi'])}</div><div class='hooken'>{E(s['en'])}</div>")
            foot = f"<div class='kn'>{E(d['katha'])}</div>"
        else:
            chip = f"<span class='chip'>{E(s['chip'])}</span>" if s.get('chip') else ''
            body = f"<div><span class='lab'>{E(s['label'])}</span>{chip}</div><div class='hi'>{E(s['hi'])}</div><div class='en'>{E(s['en'])}</div>"
            foot = f"<div class='h'>{E(d['handle'])}</div>"
        pages.append(f"<div class='bg' style=\"background-image:url(data:image/jpeg;base64,{b64})\"></div><div class='shade'></div><div class='box'>{body}</div>{foot}")
    l = d['lesson']
    pages.append(f"<div class='card'><div class='clab'>आज की सीख · TODAY'S LEARNING</div><div class='les'>{E(l['hi'])}</div><div class='ven'>{E(l['en'])}</div><div class='ch'>{E(d['handle'])}</div></div>")
    t = d['tomorrow']
    pages.append(f"<div class='card'><div class='clab'>कल दोपहर 2 बजे · TOMORROW 2 PM</div><div class='tm'>{E(t['hi'])}</div><div class='ven'>{E(t['en'])}</div>"
                 f"<div class='q'>💬 {E(d['question'])}</div><div class='v'>📤 {E(d['send_hi'])}<br>🔖 Save · 🙏 Follow</div><div class='clab' style='margin:26px 0 0;letter-spacing:1px'>{E(d['handle'])}</div></div>")
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={'width': W, 'height': H})
        for i, inner in enumerate(pages, 1):
            pg.set_content(f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{inner}</body></html>")
            pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(150)
            png = out/f'slide_{i:02d}.png'; pg.screenshot(path=str(png))
            Image.open(png).convert('RGB').save(out/f'slide_{i:02d}.jpg', quality=92); png.unlink()
        b.close()
if __name__ == '__main__': main(*sys.argv[1:4])
