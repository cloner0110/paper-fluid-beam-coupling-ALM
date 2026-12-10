#!/usr/bin/env python3
"""Wave flume, primary condition H040T20: phase lag between the water and the stem, as defined by
Jacobsen et al. (2019), Eq. (3.10),

    phi_s = 360/T * ( t[x_w maximum] - t[x_s maximum] ),

where x_w is the water particle position at the stem (time integral of the velocity fluctuation)
and x_s the horizontal position of the stem. A stem that moves in phase with the velocity has
phi_s = 90 degrees, and one that follows the water has phi_s = 0. Their Figure 7(a) gives phi_s
along the stem for this case (grey line, CaL/KC = 0.14, Mimic 3, H = 0.04 m, T = 2.0 s). Read from
the vector PDF (pdftocairo -svg, polyline vertices against the gridlines at -30 and 90 degrees) it
runs from 75.3 to 79.4 degrees for s/l > 0.1, with 79.4 degrees at the tip.

Two sets of runs are used:
 1. the stored runs at Cdn = 3, 4 and 5 with a sampling distance of 0.375 m (thesis caches), for
    which phi_s is evaluated at every beam cell,
 2. the three runs of the sampling-distance comparison at Cdn = 4 (flume_sampling_compare.py),
    for which the tip is available.

The output is written every 0.1 s, i.e. 18 degrees of the wave period, so the instants are obtained
by interpolation. The maximum of x_w is the downward zero crossing of the velocity fluctuation
(linear interpolation), and the maximum of x_s is the vertex of the parabola through the three
samples around the largest one. A Fourier reconstruction with 8 harmonics gives the same lags to
within 1 degree. The phase of the fundamental alone is about 10 degrees larger, because the tip
carries a third harmonic of 8%, and it is printed for the second set for comparison.
Usage: flume_phase_lag.py     Pure Python.
"""
import math

import flume_sampling_compare as F
from flume_sampling_compare import T, all_runs, window, fund, wrap, wavenumber

PHI_REF = (75.3, 79.4)          # Figure 7(a) of the reference, grey line, s/l > 0.1
PHI_REF_TIP = 79.4
CACHE = '/Volumes/OpenFOAM/tmp/Thesis/flexVeg/analysis/mimic3_cache_H040T20-cd%s.npz'


def down_crossings(ts, us):
    m = sum(us) / len(us)
    out = []
    for i in range(len(ts) - 1):
        a, b = us[i] - m, us[i + 1] - m
        if a > 0 >= b:
            out.append(ts[i] + (ts[i + 1] - ts[i]) * a / (a - b))
    return out


def maxima(ts, xs):
    out = []
    for i in range(1, len(ts) - 1):
        if xs[i] > xs[i - 1] and xs[i] >= xs[i + 1]:
            d = xs[i - 1] - 2 * xs[i] + xs[i + 1]
            out.append(ts[i] + 0.5 * (ts[i + 1] - ts[i]) * (xs[i - 1] - xs[i + 1]) / d)
    return out


def lag(ts, ust, xs):
    """Mean of phi_s over the cycles of the window, and its scatter between cycles."""
    tw, tx = down_crossings(ts, ust), maxima(ts, xs)
    lags = [wrap(360 * (a - min(tx, key=lambda v: abs(wrap(360 * (a - v) / T)))) / T) for a in tw]
    return sum(lags) / len(lags), max(lags) - min(lags)


def stored(cd):
    """phi_s at every beam cell of a stored run, tip first, over its last three wave periods."""
    F.CACHE = CACHE % cd
    _, t = F.load('times')
    (nt, nb, _), W = F.load('W')
    (_, nz, _), Uc = F.load('Ucol')
    t = [round(x, 1) for x in t]
    idx = [i for i in range(nt) if t[i] > t[-1] - 3 * T + 1e-6]      # exactly three periods, 60 samples
    ts = [t[i] for i in idx]
    ust = [sum(Uc[(i * nz + k) * 3] for k in F.KZ) / len(F.KZ) for i in idx]
    return ts, [lag(ts, ust, [W[(i * nb + j) * 3] for i in idx])[0] for j in range(nb)]


def main():
    print(f'reference: phi_s = {PHI_REF[0]:.1f} to {PHI_REF[1]:.1f} deg along the stem, {PHI_REF_TIP:.1f} deg at the tip')

    print('\n1. stored runs, sampling distance 0.375 m, phi_s along the stem (deg)')
    print(f"{'Cdn':>4s} {'window (s)':>12s} {'tip':>6s} {'s/l=0.75':>9s} {'0.50':>6s} {'0.25':>6s} {'range, s/l > 0.1':>18s} {'ahead of the measurement':>26s}")
    for cd in ('3', '4', '5'):
        ts, r = stored(cd)
        nb = len(r)
        outer = r[:int(0.9 * nb)]
        print(f"{cd:>4s} {ts[0]:5.1f}-{ts[-1]:5.1f} {r[0]:6.1f} {r[nb//4]:9.1f} {r[nb//2]:6.1f} {r[3*nb//4]:6.1f} "
              f"{min(outer):9.1f} to {max(outer):5.1f} {min(outer)-PHI_REF[1]:14.1f} to {max(outer)-PHI_REF[0]:5.1f}")
    F.CACHE = CACHE % '4'

    print('\n2. sampling-distance comparison at Cdn = 4, phi_s at the tip (deg)')
    runs = all_runs()
    ts = window(runs)
    k = wavenumber()
    print(f"{'l_s':18s} {'k l_s':>6s} {'phi_s':>7s} {'scatter':>8s} {'minus k l_s':>12s} {'minus measured':>15s} {'fundamental only':>17s}")
    for name, ls, d in runs:
        tip = [d[t][0] for t in ts]
        ust = [d[t][3] for t in ts]
        mean, sc = lag(ts, ust, tip)
        _, pw, _ = fund(ts, tip)
        _, pu, _ = fund(ts, ust)
        print(f"{name:18s} {math.degrees(k*ls):6.1f} {mean:7.1f} {sc:8.1f} {mean - math.degrees(k*ls):12.1f} "
              f"{mean - PHI_REF_TIP:15.1f} {wrap(pu + 90 - pw):17.1f}")


if __name__ == '__main__':
    main()
