#!/usr/bin/env python3
"""Wave flume, primary condition H040T20 (Cdn = 4): effect of the sampling distance.

Compares the two additional runs with sampling distances of 0.18 m and 0.08 m
(flume_sampling_runs/ls018*.dat, ls008*.dat, written by flume_extract.py and flume_columns.py
on xenosim) with the stored run at 0.375 m (Thesis/flexVeg/analysis/mimic3_cache_H040T20-cd4.npz).
The three runs differ in the sampling distance only.

Quantities over three wave periods common to the three runs:
 - range, fundamental amplitude and phase of the tip displacement (centre of the tip cell),
 - fundamental amplitude and phase of the sampled velocity at the tip cell and averaged over the stem,
 - velocity in the fluid column at the stem (mean over the stem height) and surface elevation at a
   gauge column 1 m upstream of the stem, which show that the three runs see the same wave,
 - lead of the sampled velocity over the velocity at the stem within each run, against k l_s.
Phases are those of x ~ mean + A cos(w t - phase), so a larger phase is later in time.
Usage: flume_sampling_compare.py [t_end]     Pure Python. The plot is made by flume_sampling_plot.py.
"""
import ast
import math
import os
import struct
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = '/Volumes/OpenFOAM/tmp/Thesis/flexVeg/analysis/mimic3_cache_H040T20-cd4.npz'
T, H, L = 2.0, 0.45, 0.30
NZ = 55
DZ = 0.90 / NZ
KZ = [k for k in range(NZ) if (k + 0.5) * DZ <= L]      # column cells over the stem height


def load(name):
    with zipfile.ZipFile(CACHE) as z:
        b = z.read(name + '.npy')
    hl = struct.unpack('<H', b[8:10])[0]
    hdr = ast.literal_eval(b[10:10 + hl].decode('latin1'))
    d = b[10 + hl:]
    return hdr['shape'], struct.unpack('<%dd' % (len(d) // 8), d)


def baseline():
    """time -> (tip cell Wx, sampled Ux at tip cell, sampled Ux averaged over the stem,
                at-stem column Ux averaged over the stem height, elevation at the gauge column)."""
    _, t = load('times')
    (nt, nb, _), W = load('W')
    _, U = load('fluidU')
    (_, nz, _), Uc = load('Ucol')
    _, Ag = load('alpha_g')
    return {round(t[i], 1): (W[i * nb * 3], U[i * nb * 3], sum(U[(i * nb + j) * 3] for j in range(nb)) / nb,
                             sum(Uc[(i * nz + k) * 3] for k in KZ) / len(KZ), sum(Ag[i * nz:(i + 1) * nz]) * DZ)
            for i in range(nt)}


def run(tag):
    beam, cols = {}, {}
    for line in open(os.path.join(HERE, 'flume_sampling_runs', tag + '.dat')):
        if not line.startswith('#'):
            c = [float(x) for x in line.split()]
            beam[round(c[0], 1)] = (c[5], c[2], c[4])
    for line in open(os.path.join(HERE, 'flume_sampling_runs', tag + '_columns.dat')):
        if not line.startswith('#'):
            c = [float(x) for x in line.split()]
            us, ag = c[1 + NZ:1 + 2 * NZ], c[1 + 2 * NZ:1 + 3 * NZ]
            cols[round(c[0], 1)] = (sum(us[k] for k in KZ) / len(KZ), sum(ag) * DZ)
    return {t: beam[t] + cols[t] for t in beam if t in cols}


def fund(ts, xs):
    w, n = 2 * math.pi / T, len(ts)
    m = sum(xs) / n
    a = 2 / n * sum((x - m) * math.cos(w * t) for t, x in zip(ts, xs))
    b = 2 / n * sum((x - m) * math.sin(w * t) for t, x in zip(ts, xs))
    return math.hypot(a, b), math.degrees(math.atan2(b, a)), m


def wavenumber():
    w, k = 2 * math.pi / T, 1.0
    for _ in range(100):
        k = w * w / (9.81 * math.tanh(k * H))
    return k


def wrap(deg):
    return (deg + 180) % 360 - 180


def all_runs():
    return [('0.375 m (stored)', 0.375, baseline()), ('0.18 m', 0.18, run('ls018')), ('0.08 m', 0.08, run('ls008'))]


def window(runs, t_end=None):
    if t_end is None:
        t_end = min(max(r[2]) for r in runs)
    ts = [round(t_end - 3 * T + 0.1 * (i + 1), 1) for i in range(int(round(3 * T / 0.1)))]
    for name, _, d in runs:
        missing = [t for t in ts if t not in d]
        if missing:
            sys.exit(f'{name}: no output at {missing[:5]} ...')
    return ts


def metrics(runs, ts):
    """One dict per run with ranges, amplitudes (SI units) and phases (degrees)."""
    k, out = wavenumber(), []
    for name, ls, d in runs:
        col = lambda j: [d[t][j] for t in ts]
        aw, pw, mw = fund(ts, col(0))
        aut, put, _ = fund(ts, col(1))
        aum, pum, _ = fund(ts, col(2))
        aus, pus, _ = fund(ts, col(3))
        aeg, peg, _ = fund(ts, col(4))
        out.append(dict(name=name, ls=ls, rng=max(col(0)) - min(col(0)), aw=aw, pw=pw, mw=mw, aut=aut, put=put,
                        aum=aum, pum=pum, aus=aus, pus=pus, aeg=aeg, peg=peg, kls=math.degrees(k * ls)))
    return out


def main():
    runs = all_runs()
    ts = window(runs, float(sys.argv[1]) if len(sys.argv) > 1 else None)
    k = wavenumber()
    m = metrics(runs, ts)
    print(f'window {ts[0]} to {ts[-1]} s ({len(ts)} samples), k = {k:.4f} 1/m, wavelength {2*math.pi/k:.3f} m')

    print('\n1. response')
    print(f"{'l_s':18s} {'tip range':>10s} {'range/l':>8s} {'tip amp':>8s} {'tip mean':>9s} {'u_s tip':>8s} {'u_s mean':>9s} "
          f"{'tip lags u_s':>13s}")
    print(f"{'':18s} {'(mm)':>10s} {'':>8s} {'(mm)':>8s} {'(mm)':>9s} {'(cm/s)':>8s} {'(cm/s)':>9s} {'(deg)':>13s}")
    for r in m:
        print(f"{r['name']:18s} {1e3*r['rng']:10.2f} {r['rng']/L:8.4f} {1e3*r['aw']:8.2f} {1e3*r['mw']:9.2f} "
              f"{100*r['aut']:8.2f} {100*r['aum']:9.2f} {wrap(r['pw']-r['pum']):13.1f}")

    print('\n2. wave seen by each run, and lead of the sampled velocity over the velocity at the stem')
    print(f"{'l_s':18s} {'u_stem':>8s} {'eta_g':>8s} {'u_stem phase':>13s} {'lead, tip':>10s} {'lead, mean':>11s} {'k l_s':>7s}")
    print(f"{'':18s} {'(cm/s)':>8s} {'(cm)':>8s} {'(deg)':>13s} {'(deg)':>10s} {'(deg)':>11s} {'(deg)':>7s}")
    for r in m:
        print(f"{r['name']:18s} {100*r['aus']:8.2f} {100*r['aeg']:8.3f} {r['pus']:13.1f} {wrap(r['pus']-r['put']):10.1f} "
              f"{wrap(r['pus']-r['pum']):11.1f} {r['kls']:7.1f}")

    print('\n3. relative to the run at 0.375 m')
    b = m[0]
    for r in m[1:]:
        print(f"  {r['name']:8s} tip range {100*(r['rng']/b['rng']-1):+6.2f}%   sampled velocity, stem mean {100*(r['aum']/b['aum']-1):+6.2f}% "
              f"(squared {100*((r['aum']/b['aum'])**2-1):+6.2f}%), at the tip {100*(r['aut']/b['aut']-1):+6.2f}%")
    print(f"  sampled velocity (stem mean) over the velocity at the stem: "
          + ', '.join(f"{r['name']} {100*(r['aum']/r['aus']-1):+.1f}%" for r in m))
    print(f"  response with the velocity at the stem as input, (u_stem/u_s)^2 of the 0.375 m run: {100*((b['aus']/b['aum'])**2-1):+.1f}%")


if __name__ == '__main__':
    main()
