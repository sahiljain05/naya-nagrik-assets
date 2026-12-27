#!/usr/bin/env python3
"""Turn a folder of 1080x1350 carousel slides into a 9:16 Instagram Reel (1080x1920, 30 fps, H.264 + AAC).

Usage:
  python3 slides_to_reel.py SLIDE_DIR OUT.mp4 [--music synth|none] [--seed N]

- Each slide sits in the middle of the 9:16 frame over a blurred, darkened copy of itself, with a slow zoom
  and a soft cross-fade between slides. Cover and last slide 3.5 s, other slides 5 s.
- --music synth (default): an ORIGINAL calm bansuri-style melody in raag Bhupali over a tanpura drone,
  synthesized here (no licensed audio, no copyright claims). Use --music none when Instagram library audio
  is attached through Buffer instead.
"""
import sys, glob, os, argparse, subprocess, wave
import numpy as np, cv2

W, H, FPS, XF = 1080, 1920, 30, 0.45


def durations(n):
    return [3.5 if i in (0, n - 1) else 5.0 for i in range(n)]


def prep(path):
    img = cv2.cvtColor(cv2.imread(path), cv2.COLOR_BGR2RGB)
    h, w = img.shape[:2]
    fg = cv2.resize(img, (W, int(h * W / w)), interpolation=cv2.INTER_AREA)
    # background: cover-scale, blur at quarter size, darken
    s = max(W / w, H / h)
    bg = cv2.resize(img, (int(w * s) // 4, int(h * s) // 4), interpolation=cv2.INTER_AREA)
    bg = cv2.GaussianBlur(bg, (0, 0), 9)
    bg = cv2.resize(bg, (int(w * s), int(h * s)), interpolation=cv2.INTER_LINEAR)
    y0, x0 = (bg.shape[0] - H) // 2, (bg.shape[1] - W) // 2
    bg = cv2.convertScaleAbs(bg[y0:y0 + H, x0:x0 + W], alpha=0.45, beta=0)
    return fg, bg


def frame_for(fg, bg, u):
    z = 1.0 + 0.045 * u  # slow zoom
    fh = fg.shape[0]
    M = np.float32([[z, 0, W / 2 - z * W / 2], [0, z, H / 2 - z * fh / 2]])
    out = bg.copy()
    cv2.warpAffine(fg, M, (W, H), dst=out, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_TRANSPARENT)
    return out


# ---------------- original music ----------------
def bansuri_tanpura(seconds, seed=0, sr=44100):
    rng = np.random.default_rng(seed)
    n = int(seconds * sr)
    t = np.arange(n) / sr
    sa = 261.63 * rng.choice([1.0, 2 ** (2 / 12), 2 ** (-1 / 12)])  # C, D or B as Sa
    # tanpura: Pa Sa' Sa' Sa cycle
    tan = np.zeros(n, np.float32)
    k = int(4.2 * sr); tt = np.arange(k) / sr
    env = (np.exp(-tt / 1.8) * (1 - np.exp(-tt / 0.01))).astype(np.float32)
    notes = [sa * 0.75 / 2, sa / 2, sa / 2, sa / 4]
    for i, st in enumerate(np.arange(0, seconds, 1.05)):
        f = notes[i % 4]
        tone = sum(np.sin(2 * np.pi * f * h * tt + h) * (0.85 ** h) * (1 + 0.3 * np.sin(2 * np.pi * 0.6 * h * tt)) for h in range(1, 12))
        s0 = int(st * sr); e0 = min(n, s0 + k)
        tan[s0:e0] += (tone * env)[:e0 - s0]
    tan /= np.abs(tan).max() + 1e-9
    # bansuri melody, raag Bhupali (S R G P D), slow phrases with rests
    scale = [0, 2, 4, 7, 9, 12, 14, 16]
    mel = np.zeros(n, np.float32)
    pos, idx = 1.5, 3
    while pos < seconds - 2.5:
        phrase = int(rng.integers(3, 6))
        for _ in range(phrase):
            idx = int(np.clip(idx + rng.choice([-2, -1, -1, 1, 1, 2]), 0, len(scale) - 1))
            dur = float(rng.choice([0.6, 0.9, 1.2, 1.8]))
            f = sa * 2 ** (scale[idx] / 12)
            m = int(dur * sr); tm = np.arange(m) / sr
            vib = 1 + 0.006 * np.sin(2 * np.pi * 5.2 * tm) * np.clip(tm / 0.3, 0, 1)
            ph = 2 * np.pi * np.cumsum(f * vib) / sr
            tone = np.sin(ph) + 0.18 * np.sin(2 * ph) + 0.06 * np.sin(3 * ph)
            breath = np.convolve(rng.standard_normal(m), np.ones(40) / 40, 'same') * 0.05
            e = np.minimum(1, tm / 0.12) * np.minimum(1, (dur - tm) / 0.25)
            s0 = int(pos * sr); e0 = min(n, s0 + m)
            if s0 >= n:
                break
            mel[s0:e0] += ((tone + breath) * e)[:e0 - s0]
            pos += dur
        pos += float(rng.choice([1.0, 1.5, 2.0]))
    # simple reverb: convolve with decaying noise via FFT
    ir_len = int(1.6 * sr)
    ir = rng.standard_normal(ir_len) * np.exp(-np.arange(ir_len) / (0.35 * sr))
    ir[0] = 4.0
    L = 1 << int(np.ceil(np.log2(n + ir_len)))
    wet = np.fft.irfft(np.fft.rfft(mel, L) * np.fft.rfft(ir, L), L)[:n]
    mel = 0.55 * mel / (np.abs(mel).max() + 1e-9) + 0.45 * wet / (np.abs(wet).max() + 1e-9)
    mix = 0.55 * tan + 0.75 * mel
    mix /= np.abs(mix).max() + 1e-9
    f = int(1.5 * sr)
    mix[:f] *= np.linspace(0, 1, f); mix[-f:] *= np.linspace(1, 0, f)
    return (mix * 0.5 * 32767).astype(np.int16), sr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('slide_dir'); ap.add_argument('out')
    ap.add_argument('--music', default='synth', choices=['synth', 'none'])
    ap.add_argument('--seed', type=int, default=None)
    a = ap.parse_args()
    slides = sorted(glob.glob(os.path.join(a.slide_dir, 'slide_*.jpg')))
    assert slides, 'no slide_*.jpg found'
    durs = durations(len(slides))
    total = sum(durs)
    seed = a.seed if a.seed is not None else abs(hash(os.path.basename(os.path.normpath(a.slide_dir)))) % 10000
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-']
    wav = a.out + '.wav'
    if a.music == 'synth':
        pcm, sr = bansuri_tanpura(total + 0.5, seed)
        with wave.open(wav, 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())
        cmd += ['-i', wav]
    else:
        cmd += ['-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=mono']
    cmd += ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k',
            '-t', f'{total:.2f}', '-movflags', '+faststart', a.out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    preps = [prep(s) for s in slides]
    starts = np.cumsum([0] + durs)
    for fi in range(int(round(total * FPS))):
        t = fi / FPS
        i = min(int(np.searchsorted(starts, t, side='right')) - 1, len(slides) - 1)
        u = (t - starts[i]) / durs[i]
        cur = frame_for(*preps[i], u)
        rem = starts[i + 1] - t
        if i < len(slides) - 1 and rem < XF:
            nxt = frame_for(*preps[i + 1], 0.0)
            a_ = 1 - rem / XF
            cur = cv2.addWeighted(cur, 1 - a_, nxt, a_, 0)
        ff.stdin.write(cur.tobytes())
    ff.stdin.close(); ff.wait()
    if os.path.exists(wav): os.remove(wav)
    print(a.out, f'{total:.1f}s', len(slides), 'slides')


if __name__ == '__main__':
    main()
