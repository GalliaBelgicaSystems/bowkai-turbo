"""Render-analysis loop for the BOWKAI OST: objective ears for headless composition.

Usage:
  nix-shell -p python3Packages.numpy --run "python3 tools/analyze_music.py"

Renders every music/*.rdaw to WAV in a temp dir (28800 Hz mono is enough
for balance/brightness checks... no: uses native rate), then per track and
per 4-bar window reports:
  peak / RMS / crest, spectral centroid, band fractions
  (sub<150Hz, bass 150-500, body 0.5-2k, presence 2-6k, air>6k),
  dead windows (RMS < -40 dBFS) and harsh windows (centroid/high-air outliers).

Exit 0: no hard failures (clipping / silence / dead windows).
Exit 1: at least one hard failure. Warnings (hot peaks, brightness
outliers) are printed but do not fail.
"""
import glob
import json
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np

MUSIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "music")
if not os.path.isdir(MUSIC_DIR):  # running from repo root or music/ itself
    MUSIC_DIR = "music"

FRAME = 4096
HOP = 2048
DEAD_DB = -40.0


def load_mono(path):
    with wave.open(path, "rb") as w:
        n = w.getnframes()
        ch = w.getnchannels()
        sr = w.getframerate()
        raw = w.readframes(n)
    a = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    return sr, a


def stft_frames(a):
    win = np.hanning(FRAME)
    out = []
    for s in range(0, max(1, len(a) - FRAME), HOP):
        out.append(a[s:s + FRAME] * win)
    if not out:
        out = [a[:FRAME] * win if len(a) >= FRAME else
               np.pad(a, (0, FRAME - len(a))) * win]
    return out


def analyze(sr, a):
    peak = float(np.abs(a).max())
    rms = float(np.sqrt(np.mean(a ** 2)))
    frames = stft_frames(a)
    mags = [np.abs(np.fft.rfft(f)) for f in frames]
    freqs = np.fft.rfftfreq(FRAME, 1.0 / sr)
    total = np.array([m.sum() for m in mags]) + 1e-12
    cent = np.array([(m * freqs).sum() / t for m, t in zip(mags, total)])
    bands = [(0, 150), (150, 500), (500, 2000), (2000, 6000), (6000, sr // 2)]
    fracs = []
    for lo, hi in bands:
        m = (freqs >= lo) & (freqs < hi)
        fracs.append(np.array([f[m].sum() / t for f, t in zip(mags, total)]))
    frms = np.array([np.sqrt(np.mean(f ** 2)) for f in frames])
    return {
        "peak": peak, "rms": rms,
        "crest_db": 20 * np.log10(peak / (rms + 1e-12)),
        "centroid": cent, "bands": fracs, "frms": frms,
        "clipped": int(np.sum(np.abs(a) > 0.999)),
    }


def db(x):
    return 20 * np.log10(x + 1e-12)


def main():
    rds = sorted(glob.glob(os.path.join(MUSIC_DIR, "*.rdaw")))
    if not rds:
        print("no .rdaw found in", MUSIC_DIR)
        return 2
    tmp = tempfile.mkdtemp(prefix="musicanalysis")
    hard_fail = False
    print(f"{'track':22s} {'dur':>6s} {'peak':>5s} {'rms':>6s} {'crest':>6s} "
          f"{'cent':>6s} {'sub':>5s} {'bass':>5s} {'body':>5s} {'pres':>5s} {'air':>5s}  flags")
    for rp in rds:
        name = os.path.splitext(os.path.basename(rp))[0]
        wav = os.path.join(tmp, name + ".wav")
        r = subprocess.run(["retrodaw", "--render", rp, wav],
                           capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(wav):
            print(f"{name:22s} RENDER FAILED: {r.stderr[-200:]}")
            hard_fail = True
            continue
        proj = json.load(open(rp))
        bpm = float(proj["transport"]["bpm"])
        bars = len(proj["arrangement"]["chain"])
        sr, a = load_mono(wav)
        st = analyze(sr, a)
        dur = len(a) / sr
        # 4-bar windows
        win_len = int(sr * (4 * 240.0 / bpm))
        flags = []
        if st["clipped"] > 0:
            flags.append(f"CLIP({st['clipped']})")
            hard_fail = True
        if st["peak"] < 0.05:
            flags.append("SILENT?")
            hard_fail = True
        elif st["peak"] > 0.95:
            flags.append("hot")
        dead, harsh = [], []
        # drum-forward fight loops run hotter/harsher by design (noise hats);
        # judge them on their own scale. Melodic shrillness was removed at
        # the composition level (low PROWL, no high pulse leads).
        harsh_lim = 6500 if name.startswith("fight_") else 5000
        nb = max(1, int(round(len(a) / win_len)))
        for i in range(nb):
            seg = a[i * win_len:(i + 1) * win_len]
            if len(seg) < sr:
                continue
            sst = analyze(sr, seg)
            if db(sst["rms"]) < DEAD_DB:
                dead.append(i)
            if sst["centroid"].mean() > harsh_lim:
                harsh.append(i)
        if dead:
            flags.append(f"DEAD{dead}")
            hard_fail = True
        if harsh:
            flags.append(f"HARSH{harsh}")
        b = [float(f.mean()) for f in st["bands"]]
        print(f"{name:22s} {dur:6.1f} {st['peak']:5.2f} {db(st['rms']):6.1f} "
              f"{st['crest_db']:6.1f} {float(st['centroid'].mean()):6.0f} "
              f"{b[0]:5.2f} {b[1]:5.2f} {b[2]:5.2f} {b[3]:5.2f} {b[4]:5.2f}  "
              f"{' '.join(flags)}")
    print(f"\nwavs in {tmp}")
    return 1 if hard_fail else 0


if __name__ == "__main__":
    sys.exit(main())
