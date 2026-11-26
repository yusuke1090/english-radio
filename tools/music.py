#!/usr/bin/env python3
"""English Radio の音楽と効果音。

  render("open-road", 30, "music")  曲（tools/songs.py が ACE-Step で作った audio/songs/<名前>.flac）を30秒
  render("detective-jazz", 300, "bgm")  声の後ろ用。長さに合わせて曲をつなぐ。歌のある曲は歌なし版を使う
  sfx("knock")                      効果音（numpy で作る）
  ambience("fire", 60)              ずっと鳴る環境音（numpy で作る）

  .venv/bin/python tools/music.py open-road:40 city-lights  # audio/test/ に試しの mp3 を作る
  .venv/bin/python tools/music.py --sfx knock rain         # 効果音を試す
"""
import functools
import math
import subprocess
import zlib
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from scipy import signal

import songs

SR = 32000
TAU = 2 * np.pi
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
STYLES = songs.SONGS  # 台本で使える曲の名前


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def tt(n):
    return np.arange(n) / SR


def ns(sec):
    return max(1, int(round(sec * SR)))


def gate(t, dur, rel):
    return np.clip(1 - (t - dur) / rel, 0, 1)


def seed_of(*xs):
    return zlib.crc32(repr(xs).encode())


def noise(n, *salt):
    return np.random.default_rng(seed_of("noise", n, *salt)).standard_normal(n)


def _filt(x, kind, fc, order=2):
    return signal.sosfilt(signal.butter(order, fc, kind, fs=SR, output="sos"), x)


def lp(x, fc, order=2):
    return _filt(x, "lowpass", fc, order)


def hp(x, fc, order=2):
    return _filt(x, "highpass", fc, order)


def bp(x, lo, hi, order=2):
    return _filt(x, "bandpass", [lo, hi], order)


def norm(x, peak=1.0):
    m = np.max(np.abs(x))
    return x * (peak / m) if m > 0 else x



def _partials(f, parts, ring):
    t = tt(ns(ring))
    y = sum(a * np.sin(TAU * r * f * t) * np.exp(-t * d) for r, a, d in parts if r * f < 0.42 * SR)
    return y * np.minimum(1, t / 0.001)


def bell(f, dur):
    return _partials(f, [(1, 1, 1.0), (2.0, 0.6, 1.6), (3.0, 0.3, 2.5), (4.2, 0.25, 4),
                         (5.4, 0.2, 6), (6.8, 0.1, 8)], 3.0)


def marimba(f, dur):
    return _partials(f, [(1, 1, 4), (4.0, 0.35, 14), (9.9, 0.1, 35)], 1.2)


def tick():
    t = tt(ns(0.06))
    y = hp(noise(len(t), 14), 3000) * np.exp(-t * 800) + 0.4 * np.sin(TAU * 2500 * t) * np.exp(-t * 300)
    return norm(y).astype(np.float32)



def place(buf, arr, t, vel):
    i = int(t * SR)
    if i < 0:
        arr, i = arr[-i:], 0
    j = min(len(buf), i + len(arr))
    if j > i:
        buf[i:j] += arr[: j - i] * vel


def reverb(x, amount, rt):
    if amount <= 0:
        return x
    n = ns(rt)
    t = tt(n)
    ir = lp(noise(n, "ir", rt), 5000) * np.exp(-6.9 * t / rt)
    ir[: ns(0.02)] = 0
    ir /= np.sqrt(np.sum(ir ** 2))
    wet = signal.oaconvolve(x, ir)[: len(x)]
    return x + amount * wet



def limit(y, th=0.9):
    a = np.abs(y)
    over = a > th
    y = y.copy()
    y[over] = np.sign(y[over]) * (th + (1 - th) * np.tanh((a[over] - th) / (1 - th)))
    return y



# ---------------------------------------------------------------- 曲（ACE-Step で作った録音を使う）

@functools.lru_cache(maxsize=24)
def load(name):
    """audio/songs/<名前>.flac をモノラル SR で読み、大きさをそろえる"""
    p = songs.path(name)
    if not p.exists():
        raise FileNotFoundError(f"{p.name} がない（tools/songs.py で作る）")
    r = subprocess.run([FFMPEG, "-loglevel", "error", "-i", str(p), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                       check=True, capture_output=True)
    y = np.frombuffer(r.stdout, dtype=np.float32).astype(np.float64)
    nz = np.flatnonzero(np.abs(y) > 0.01)  # 頭とお尻の無音を詰める
    if len(nz):
        y = y[nz[0]: nz[-1] + 1]
    rms = np.sqrt(np.mean(y ** 2)) or 1.0
    return y * (0.12 / rms)


def render(name, seconds, mode="music"):
    """music: 頭から seconds 秒（曲より長ければ曲の終わりまで）、最後はゆっくり消す。
    bgm: 歌のある曲は歌なし版を使い、seconds に足りなければ曲をつなぐ（つなぎ目は重ねる）"""
    if mode == "bgm" and songs.SONGS[name]["lyrics"]:
        name += "-inst"
    y = load(name)
    if mode == "bgm":
        x = ns(4.0)
        out = y.copy()
        while len(out) < ns(seconds):
            k = min(x, len(out), len(y))
            fade = np.linspace(0, 1, k)
            out = np.concatenate([out[:-k], out[-k:] * (1 - fade) + y[:k] * fade, y[k:]])
        return out[: ns(seconds)]
    y = y[: ns(seconds)].copy()
    f = min(len(y), ns(2.5 if seconds > 20 else 1.5))
    if seconds < len(load(name)) / SR:
        y[-f:] *= np.linspace(1, 0, f) ** 2
    return y


# ---------------------------------------------------------------- 効果音

def _env(t, att, rel_at, rel):
    return np.minimum(1, t / att) * np.clip(1 - (t - rel_at) / rel, 0, 1)


def _room(x, amount=0.25, rt=0.6):
    return reverb(np.concatenate([x, np.zeros(ns(rt))]), amount, rt)


def _brown(n, salt):
    x = np.cumsum(noise(n, "brown", salt))
    x = hp(x, 20)
    return norm(x)


@functools.lru_cache(maxsize=None)
def sfx(name):
    base, _, var = name.partition(".")
    var = int(var or 0)
    R = np.random.default_rng(seed_of("sfx", name))

    def T(sec):
        return tt(ns(sec))

    if base == "applause":
        n = ns(6)
        t = tt(n)
        y = np.zeros(n)
        for k in range(6):
            train = np.zeros(n)
            for _ in range(8):
                rate = R.uniform(3.2, 5.0)
                tc = R.uniform(0, 0.25)
                while tc < 6:
                    train[min(n - 1, int(tc * SR))] += R.uniform(0.5, 1)
                    tc += 1 / rate * R.uniform(0.85, 1.15)
            kt = tt(ns(0.03))
            fc = 700 + 350 * k
            ker = bp(noise(len(kt), "clap", k), fc, fc * 2.5) * np.exp(-kt * 250)
            y += signal.oaconvolve(train, ker)[:n]
        y = _room(y * _env(t, 0.4, 4.0, 2.0), 0.35, 1.0)
    elif base == "knock":
        n = ns(0.8)
        t = tt(n)
        y = np.zeros(n)
        for a in (0, 0.2, 0.4):
            tk = tt(ns(0.15))
            k = lp(noise(len(tk), "knock", a), 900) * np.exp(-tk * 60) + 0.8 * np.sin(TAU * 120 * tk) * np.exp(-tk * 45)
            place(y, k, a, 1)
        y = _room(y, 0.3, 0.5)
    elif base == "ring":  # イギリスの電話の呼び出し（2回）
        t = T(5.6)
        on = ((t % 3.0 < 0.4) | ((t % 3.0 > 0.6) & (t % 3.0 < 1.0))).astype(float)
        on = lp(on, 60)
        y = (np.sin(TAU * 400 * t) + np.sin(TAU * 450 * t)) * on
    elif base == "ringtone":
        y = np.zeros(ns(4.2))
        mel = [76, 79, 84, 83, 79, 81]
        for r in range(2):
            for i, m in enumerate(mel):
                place(y, marimba(hz(m), 0.2), r * 2.0 + i * 0.16, 0.8)
    elif base == "buzz":
        t = T(1.4)
        on = lp(((t % 0.55) < 0.38).astype(float), 40)
        y = np.tanh(3 * np.sin(TAU * 170 * t)) * on
        y = lp(y, 1500)
    elif base == "doorbell":
        y = np.zeros(ns(2.8))
        place(y, bell(hz(76), 1), 0, 1)
        place(y, bell(hz(72), 1), 0.6, 1)
    elif base == "whistle":  # 牧羊犬への口笛
        shapes = [[(2200, 2900, 0.25), (2900, 2100, 0.35)], [(2600, 2600, 0.15), (2000, 2700, 0.3), (2700, 2700, 0.2)],
                  [(2400, 2400, 0.7)], [(1900, 2800, 0.2), (2800, 1900, 0.2), (1900, 2800, 0.2)]]
        parts = []
        for f0, f1, d in shapes[var % len(shapes)]:
            tp = tt(ns(d))
            f = np.linspace(f0, f1, len(tp))
            parts.append(np.sin(TAU * np.cumsum(f) / SR) * _env(tp, 0.02, d - 0.04, 0.04))
            parts.append(np.zeros(ns(0.05)))
        y = np.concatenate(parts)
        y += 0.05 * bp(noise(len(y), "breath"), 1500, 4000) * (np.abs(y) > 0.01)
        y = _room(y, 0.4, 1.5)
    elif base == "thunder":
        n = ns(6)
        t = tt(n)
        crack = bp(noise(n, "crack"), 400, 3000) * np.exp(-t * 6) * 0.5
        mod = 0.6 + 0.4 * norm(lp(noise(n, "mod"), 3))
        rumble = lp(_brown(n, "th"), 250, 4) * np.minimum(1, t / 0.3) * np.exp(-t * 0.6) * mod
        y = crack + 2 * norm(rumble)
    elif base in ("rain", "fire", "waves", "wind", "sizzle", "night", "typing", "boil", "birds"):
        y = ambience(base, 5.0 if base != "waves" else 8.0) * 3
        t = tt(len(y))
        y = y * _env(t, 0.5, len(y) / SR - 1.0, 1.0)
    elif base == "tick":
        y = np.zeros(ns(4))
        for i in range(4):
            place(y, tick(), i, 1 if i % 2 == 0 else 0.7)
    elif base == "beep":  # 音声メッセージの始まり
        y = np.zeros(ns(0.45))
        for i, m in enumerate((79, 84)):
            tp = tt(ns(0.12))
            place(y, np.sin(TAU * hz(m) * tp) * _env(tp, 0.005, 0.09, 0.03), i * 0.13, 0.6)
    elif base == "slam":
        t = T(1.2)
        y = lp(noise(len(t), "slam"), 1200) * np.exp(-t * 25) + np.sin(TAU * 70 * t) * np.exp(-t * 12)
        y = _room(y, 0.4, 0.8)
    elif base == "steps":
        y = np.zeros(ns(3.2))
        for i in range(6):
            tk = tt(ns(0.12))
            k = lp(noise(len(tk), "step", i), 700) * np.exp(-tk * 40)
            place(y, k, 0.15 + i * 0.5, 0.9 if i % 2 else 0.7)
        y = _room(y, 0.3, 0.6)
    elif base == "chop":
        y = np.zeros(ns(2.2))
        for i in range(8):
            tk = tt(ns(0.08))
            k = bp(noise(len(tk), "chop", i), 1500, 6000) * np.exp(-tk * 90) + 0.5 * np.sin(TAU * 300 * tk) * np.exp(-tk * 70)
            place(y, k, 0.1 + i * 0.24, 0.8)
    elif base == "heartbeat":
        y = np.zeros(ns(3.6))
        for i in range(4):
            for d, v in ((0, 1), (0.22, 0.7)):
                tk = tt(ns(0.2))
                place(y, np.sin(TAU * 52 * tk) * np.exp(-tk * 18), i * 0.9 + d, v)
    elif base == "swoosh":
        t = T(1.0)
        x = noise(len(t), "sw")
        s_ = np.sin(np.pi * t) ** 2
        y = (bp(x, 300, 1200) * (1 - s_) + bp(x, 1500, 6000) * s_) * s_
    elif base == "static":  # ラジオのダイヤルを回す音
        t = T(2.0)
        y = bp(noise(len(t), "st"), 500, 6000) * (0.6 + 0.4 * np.sin(TAU * 3 * t))
        f = 600 + 900 * np.sin(TAU * 0.7 * t)
        y += 0.5 * np.sin(TAU * np.cumsum(f) / SR) * (t > 1.0)
        y *= _env(t, 0.05, 1.6, 0.4)
    elif base == "churchbell":
        y = np.zeros(ns(6))
        for i in range(3):
            place(y, _partials(hz(55), [(0.5, 0.6, 0.5), (1, 1, 0.7), (1.2, 0.5, 0.9), (1.5, 0.4, 1.0), (2.0, 0.6, 1.2),
                                        (2.5, 0.2, 1.6), (3.0, 0.15, 2)], 5), i * 1.6, 1)
    elif base == "chime":
        t = T(1.1)
        y = 0.22 * np.sin(TAU * 660 * t) * np.exp(-5 * t) + 0.18 * np.sin(TAU * 990 * (t - 0.16)) * np.exp(-5 * (t - 0.16)) * (t >= 0.16)
    elif base == "cork":
        t = T(0.3)
        f = 300 + 900 * np.exp(-t * 30)
        y = np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t * 25)
    elif base == "car":  # 車のドアが閉まってエンジンがかかる
        y = np.zeros(ns(4))
        place(y, sfx("slam"), 0, 0.8)
        tk = tt(ns(2.5))
        f = 35 + 15 * np.minimum(1, tk / 0.6)
        eng = np.tanh(2 * np.sin(TAU * np.cumsum(f) / SR)) * _env(tk, 0.3, 2.0, 0.5)
        place(y, lp(eng, 400) + 0.2 * lp(noise(len(tk), "eng"), 800) * _env(tk, 0.3, 2.0, 0.5), 1.0, 0.8)
    else:
        raise KeyError(f"効果音がない: {name}")
    return norm(np.asarray(y, dtype=np.float64), 0.7).astype(np.float32)


@functools.lru_cache(maxsize=32)
def _amb_loop(name):
    n = ns(20)
    t = tt(n)
    R = np.random.default_rng(seed_of("amb", name))
    if name == "rain":
        y = bp(noise(n, "rain"), 400, 7000) * 0.5
        drops = np.zeros(n)
        idx = R.integers(0, n, 20 * 40)
        drops[idx] = R.uniform(0.2, 1, len(idx))
        y += hp(drops, 2000) * 0.6
    elif name == "fire":
        y = lp(_brown(n, "fire"), 300) * 0.3
        cr = np.zeros(n)
        idx = R.integers(0, n, 20 * 12)
        cr[idx] = R.exponential(1, len(idx))
        y += bp(cr, 1500, 6000) * 2
    elif name == "waves":
        swell = 0.25 + 0.75 * (0.5 - 0.5 * np.cos(TAU * t / 10)) ** 2
        y = lp(noise(n, "w"), 900) * 0.7 * swell + bp(noise(n, "w2"), 1500, 5000) * 0.35 * swell ** 2
    elif name == "wind":
        x = noise(n, "wind")
        bands = [bp(x, 200, 400), bp(x, 350, 700), bp(x, 600, 1100)]
        w = [0.5 + 0.5 * np.sin(TAU * t / p + o) for p, o in ((7, 0), (5.3, 2), (9.1, 4))]
        y = sum(b * wi for b, wi in zip(bands, w)) * (0.6 + 0.4 * np.sin(TAU * t / 10))
    elif name == "sizzle":
        y = hp(noise(n, "sz"), 3000) * 0.25 * (0.7 + 0.3 * norm(lp(noise(n, "szm"), 2)))
        cr = np.zeros(n)
        idx = R.integers(0, n, 20 * 25)
        cr[idx] = R.exponential(1, len(idx))
        y += hp(cr, 2500) * 0.8
    elif name == "night":  # 虫の声
        y = np.zeros(n)
        for b in range(3):
            f = 4200 + 500 * b
            p = R.uniform(0.6, 1.1)
            on = ((t + b * 0.3) % p < 0.25) * (np.sin(TAU * 30 * t) > 0)
            y += np.sin(TAU * f * t) * lp(on.astype(float), 200) * 0.3
        y += 0.05 * lp(noise(n, "nt"), 600)
    elif name == "typing":
        y = np.zeros(n)
        tc = 0.0
        while tc < 20:
            tk = tt(ns(0.03))
            place(y, hp(noise(len(tk), "key", tc), 1500) * np.exp(-tk * 200), tc, R.uniform(0.4, 1))
            tc += R.uniform(0.08, 0.25) + (R.uniform(0.5, 1.5) if R.random() < 0.08 else 0)
    elif name == "boil":
        y = np.zeros(n)
        for _ in range(20 * 30):
            f0 = R.uniform(400, 1400)
            tk = tt(ns(0.05))
            place(y, np.sin(TAU * np.cumsum(f0 * (1 + 2 * tk / 0.05)) / SR) * np.exp(-tk * 80), R.uniform(0, 20), R.uniform(0.2, 0.8))
        y += 0.1 * lp(noise(n, "bl"), 500)
    elif name == "birds":
        y = np.zeros(n)
        for _ in range(20 * 2):
            tc = R.uniform(0, 19)
            for j in range(R.integers(2, 5)):
                tk = tt(ns(0.07))
                f0 = R.uniform(2800, 4200)
                f = f0 + 1200 * tk / 0.07
                place(y, np.sin(TAU * np.cumsum(f) / SR) * np.sin(np.pi * tk / 0.07) ** 2, tc + j * 0.12, R.uniform(0.3, 0.8))
    else:
        raise KeyError(f"環境音がない: {name}")
    y = norm(y, 1)
    f = ns(1.0)  # つなぎ目を目立たなくする
    y[:f] = y[:f] * np.linspace(0, 1, f) + y[-f:] * np.linspace(1, 0, f)
    return y[:-f].astype(np.float32)


def ambience(name, seconds):
    loop = _amb_loop(name)
    reps = int(math.ceil(ns(seconds) / len(loop)))
    return np.tile(loop, reps)[: ns(seconds)] * 0.25



# ---------------------------------------------------------------- 試す

if __name__ == "__main__":
    import sys

    out = Path(__file__).resolve().parent.parent / "audio" / "test"
    out.mkdir(parents=True, exist_ok=True)
    args = sys.argv[1:]
    use_sfx = args and args[0] == "--sfx"
    for a in args[1:] if use_sfx else args:
        if use_sfx:
            y = sfx(a)
        else:
            nm, _, sec = a.partition(":")
            y = render(nm, float(sec or 30), "music")
        pcm = (np.clip(y, -1, 1) * 32767).astype("<i2").tobytes()
        p = out / f"{a.replace(':', '-')}.mp3"
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(SR),
                        "-ac", "1", "-i", "-", "-b:a", "96k", str(p)], input=pcm, check=True)
        print(f"{p.name}: {len(y) / SR:.1f}秒 peak={np.max(np.abs(y)):.2f} rms={np.sqrt(np.mean(y ** 2)):.3f}")
