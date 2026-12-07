#!/usr/bin/env python3
"""Which side of the beam does the ALM upstream sample come from when the flow
reverses?  Checked directly on the stored run data (pure Python, no numpy).

1. Wave flume: phase and amplitude of the sampled velocity (beam_0/fluidU)
   against the fluid velocity in the column at the stem, from the analysis
   caches.  A sample that stays on the paddle side leads the at-stem velocity
   by k*0.375 m over the whole cycle with the same amplitude.  A sample that
   switches sides with the relative velocity would show no net lead, an
   amplitude lower by cos(k*0.375 m), and a jump at every flow reversal.

2. Leaflet: at peak forward and peak return flow, compare the sampled velocity
   at a few beam cells with the fluid velocity in the cells flagged by
   cellMarker, and report where those cells lie relative to the leaflet.
"""
import ast
import math
import os
import re
import struct
import zipfile

FLUME_CACHE = '/Volumes/OpenFOAM/tmp/Thesis/flexVeg/analysis'
LEAFLET_CASE = '/Volumes/OpenFOAM/tmp/Thesis/leaflet/case/c1'

FLUME_RUNS = [('H040T20-cd4', 2.0), ('H040T20-cd3', 2.0), ('H040T20-cd5', 2.0),
              ('H110T20-cd2.4', 2.0), ('H070T25-cd3', 2.5), ('H070T15-cd4', 1.5)]
L_STEM, DZ_FLUME = 0.30, 0.90 / 55


def load_npy(npz, name):
    with zipfile.ZipFile(npz) as z:
        b = z.read(name + '.npy')
    hl = struct.unpack('<H', b[8:10])[0]
    hdr = ast.literal_eval(b[10:10 + hl].decode('latin1'))
    data = b[10 + hl:]
    return hdr['shape'], struct.unpack('<%dd' % (len(data) // 8), data)


def fundamental(ts, xs, T):
    """Amplitude and phase [deg] of x(t) ~ amp*cos(w t + phase)."""
    w, n = 2 * math.pi / T, len(ts)
    c = sum(xs) / n
    a = 2 / n * sum((x - c) * math.cos(w * t) for t, x in zip(ts, xs))
    b = 2 / n * sum((x - c) * math.sin(w * t) for t, x in zip(ts, xs))
    return math.hypot(a, b), math.degrees(math.atan2(-b, a))


def wrap(d):
    return (d + 180) % 360 - 180


def flume():
    print('WAVE FLUME: sampled velocity against the velocity at the stem '
          '(last three wave periods)')
    print(f'{"run":16s} {"s/l":>5s} {"sampled amp":>12s} {"at-stem amp":>12s} '
          f'{"lead [deg]":>11s} {"max step/amp":>13s}')
    for tag, T in FLUME_RUNS:
        npz = f'{FLUME_CACHE}/mimic3_cache_{tag}.npz'
        if not os.path.exists(npz):
            print(f'{tag:16s} cache not found')
            continue
        _, times = load_npy(npz, 'times')
        (nt, nb, _), fl = load_npy(npz, 'fluidU')
        (_, nz, _), uc = load_npy(npz, 'Ucol')
        idx = [i for i, t in enumerate(times) if t > times[-1] - 3 * T + 1e-6]
        ts = [times[i] for i in idx]
        for j in (0, 30):                       # beam cell, 0 = tip
            s_l = 1 - (j + 0.5) / nb
            kz = min(range(nz), key=lambda k: abs((k + 0.5) * DZ_FLUME - L_STEM * s_l))
            us = [fl[(i * nb + j) * 3] for i in idx]
            ul = [uc[(i * nz + kz) * 3] for i in idx]
            a_s, p_s = fundamental(ts, us, T)
            a_l, p_l = fundamental(ts, ul, T)
            step = max(abs(us[i + 1] - us[i]) for i in range(len(us) - 1)) / a_s
            print(f'{tag:16s} {s_l:5.2f} {a_s:12.4f} {a_l:12.4f} '
                  f'{wrap(p_s - p_l):+11.1f} {step:13.2f}')
    print('  (a smooth sinusoid at 20 samples per period has max step/amp = 0.31;'
          ' a switching sample would jump by about 1.1)\n')


def read_field(path):
    s = open(path).read()
    m = re.search(r'internalField\s+nonuniform\s+List<(\w+)>\s*\n?(\d+)\s*\(', s)
    kind, n, body = m.group(1), int(m.group(2)), s[m.end():]
    if kind == 'scalar':
        return [float(v) for v in body.split(')')[0].split()][:n]
    return [tuple(float(v) for v in mm.group(1).split())
            for mm in re.finditer(r'\(([-\d.eE+ ]+)\)', body)][:n]


def leaflet():
    nx, ny = 150, 38
    dx, dy = 0.04 / nx, 0.01 / ny
    x_root = 0.020
    print('LEAFLET C1: where the sampled velocity comes from')
    for t, label in (('3', 'peak forward flow'), ('3.5', 'peak return flow')):
        if not os.path.isdir(f'{LEAFLET_CASE}/{t}'):
            print(f'  t = {t} s not found')
            continue
        cm = read_field(f'{LEAFLET_CASE}/{t}/cellMarker')
        U = read_field(f'{LEAFLET_CASE}/{t}/U')
        fU = read_field(f'{LEAFLET_CASE}/{t}/beam_0/fluidU')
        W = read_field(f'{LEAFLET_CASE}/{t}/beam_0/W')
        marked = [c for c, v in enumerate(cm) if v > 0.5]
        print(f'  t = {t} s ({label}), inlet Ux = {U[nx * 19][0]:+.4f} m/s')
        for j in (10, 30, 50, 70):
            xb = x_root + W[j][0]
            best = min(marked, key=lambda c: (U[c][0] - fU[j][0]) ** 2
                       + (U[c][1] - fU[j][1]) ** 2)
            err = math.hypot(U[best][0] - fU[j][0], U[best][1] - fU[j][1])
            xs = ((best % nx) + 0.5) * dx
            side = 'inlet side' if xs < xb else 'outlet side'
            print(f'    beam cell {j:2d} at x = {xb * 1e3:5.2f} mm: sampled Ux = '
                  f'{fU[j][0]:+.5f} m/s = fluid cell at x = {xs * 1e3:5.2f} mm '
                  f'({(xs - xb) * 1e3:+.2f} mm, {side}), mismatch {err:.1e} m/s')


if __name__ == '__main__':
    flume()
    leaflet()
