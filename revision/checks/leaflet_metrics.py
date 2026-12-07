#!/usr/bin/env python3
"""Leaflet benchmark: peaks, mean, amplitude and un-aligned phase lag of the simulated
tip displacement against the digitised reference of Zhang & Gay (2007), for the four
(Re, St) cases, and the per-period extremes of the simulation.  Pure Python.

Simulation: Thesis/leaflet/alm_data/normal_runs/data/<case>.dat   (t [s], W [m])
            C1 is read from alm_data/timeStep/dt_5e-05.dat instead: the stored normal run of C1
            is identical to the 1e-4 s run of the time-step study, whereas the thesis and the
            paper report the 5e-5 s run for all four cases (half-amplitude 2.324 mm at C1).
Reference : Thesis/leaflet/verification_data/<case>.csv           (t [s], tip x [cm], root at 2 cm)
Window    : 2 to 4 s, the one used for the figure in the paper.
Lag       : time shift that maximises the cross-correlation of the two mean-removed
            traces over the window (positive = simulation leads the reference).
"""
import math

ROOT = '/Volumes/OpenFOAM/tmp/Thesis/leaflet'
CASES = [('C1', 'Re10_St1', 10, 1.0, 1.0), ('C2', 'Re1_St1', 1, 1.0, 1.0),
         ('C3', 'Re1_St05', 1, 0.5, 2.0), ('C4', 'Re10_St05', 10, 0.5, 2.0)]
T0, T1 = 2.0, 4.0


SIM_FILE = {'Re10_St1': 'alm_data/timeStep/dt_5e-05.dat'}


def load_sim(key):
    t, w = [], []
    for line in open(f"{ROOT}/{SIM_FILE.get(key, f'alm_data/normal_runs/data/{key}.dat')}"):
        p = line.split()
        try:
            a, b = float(p[0]), float(p[1])
        except (ValueError, IndexError):
            continue
        if a > 0:
            t.append(a); w.append(1e3 * b)
    return t, w


def load_ref(key, bin_dt=0.01):
    pts = sorted((float(a), (float(b) - 2.0) * 10.0)
                 for a, b in (l.split(',') for l in open(f'{ROOT}/verification_data/{key}.csv') if l.strip()))
    bins = {}
    for a, b in pts:                                    # average picks sharing a time bin
        bins.setdefault(round(a / bin_dt), []).append(b)
    t = [k * bin_dt for k in sorted(bins)]
    w = [sum(bins[k]) / len(bins[k]) for k in sorted(bins)]
    ws = [sum(w[max(0, i - 2):i + 3]) / len(w[max(0, i - 2):i + 3]) for i in range(len(w))]  # 5-pt mean
    return t, ws


def interp(tq, t, w):
    if tq <= t[0]:
        return w[0]
    if tq >= t[-1]:
        return w[-1]
    lo, hi = 0, len(t) - 1
    while hi - lo > 1:
        m = (lo + hi) // 2
        if t[m] <= tq:
            lo = m
        else:
            hi = m
    return w[lo] + (w[hi] - w[lo]) * (tq - t[lo]) / (t[hi] - t[lo])


def stats(t, w, a, b):
    sel = [x for tt, x in zip(t, w) if a - 1e-9 <= tt <= b + 1e-9]
    return max(sel), min(sel)


def window_mean(t, w, a, b, n=2000):
    return sum(interp(a + (b - a) * (i + 0.5) / n, t, w) for i in range(n)) / n


def lag(tr, wr, ts, ws, a, b, max_lag, n=1000, dl=0.002):
    g = [a + (b - a) * i / n for i in range(n + 1)]
    r = [interp(x, tr, wr) for x in g]
    mr = sum(r) / len(r)
    r = [x - mr for x in r]
    best = (-1e99, 0.0)
    k = -max_lag
    while k <= max_lag + 1e-12:
        s = [interp(x - k, ts, ws) for x in g]          # simulation shifted later by k
        ms = sum(s) / len(s)
        c = sum(x * (y - ms) for x, y in zip(r, s)) / math.sqrt(sum((y - ms) ** 2 for y in s) * sum(x * x for x in r))
        if c > best[0]:
            best = (c, k)
        k += dl
    return best[1], best[0]


print(f"window {T0}-{T1} s.  +peak / -peak / mean / amplitude = half the peak-to-peak, all in mm")
print(f"{'case':4s} {'Re':>3s} {'St':>4s} | {'sim +':>6s} {'sim -':>6s} {'mean':>6s} {'amp':>5s} | "
      f"{'ref +':>6s} {'ref -':>6s} {'mean':>6s} {'amp':>5s} | {'amp err':>7s} {'+pk err':>7s} | "
      f"{'lag (s)':>8s} {'lag/T':>6s} {'deg':>6s} {'corr':>5s}")
for name, key, Re, St, T in CASES:
    ts, ws = load_sim(key)
    tr, wr = load_ref(key)
    sp, sn = stats(ts, ws, T0, T1)
    rp, rn = stats(tr, wr, T0, T1)
    sm, rm = window_mean(ts, ws, T0, T1), window_mean(tr, wr, T0, T1)
    sa, ra = 0.5 * (sp - sn), 0.5 * (rp - rn)
    k, c = lag(tr, wr, ts, ws, T0, T1, 0.5 * T)
    print(f"{name:4s} {Re:3d} {St:4.1f} | {sp:+6.2f} {sn:+6.2f} {sm:+6.2f} {sa:5.2f} | "
          f"{rp:+6.2f} {rn:+6.2f} {rm:+6.2f} {ra:5.2f} | {100*(sa-ra)/ra:+6.0f}% {100*(sp-rp)/rp:+6.0f}% | "
          f"{k:+8.3f} {k/T:+6.3f} {360*k/T:+6.1f} {c:5.3f}")

print("\nper-period extremes of the simulation (mm), periods counted from t = 0")
for name, key, Re, St, T in CASES:
    ts, ws = load_sim(key)
    out = []
    n = int(round(4.0 / T))
    for i in range(n):
        p, q = stats(ts, ws, i * T, (i + 1) * T)
        out.append(f"{p:+.2f}/{q:+.2f}")
    print(f"  {name}: " + "   ".join(out))
