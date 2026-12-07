#!/usr/bin/env python3.11
"""Read the colour maps of Figures 14(a) and 14(c) of Jacobsen et al. (2019) through their own colour bars.

Input: figures/jacobsen_fig14a.png (distributed total force, mN/m) and figures/jacobsen_fig14c.png
(shear force, mN), the two panels that the submitted manuscript reproduced.
Method: the five labelled ticks of each colour bar fix a linear value scale along the bar, the bar then
serves as a lookup table, and every pixel of the map takes the value of the nearest bar colour.
Checks printed: value at the two ends of each bar, colour-match error, and the integral of the force map
from the tip downwards against the shear map (the two panels are independent images).
Compared with: the stored Cdn = 3, 4, 5 runs at the primary condition (mimic3_cache_*.npz).
"""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, '/Volumes/OpenFOAM/tmp/Thesis/flexVeg/analysis')
import mimic3_common as mc

FIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'figures')
L = mc.L_STEM
SPEC = {'force': dict(file='jacobsen_fig14a.png', labels=[100, 50, 0, -50, -100], unit='mN/m'),
        'shear': dict(file='jacobsen_fig14c.png', labels=[20, 10, 0, -10, -20], unit='mN')}
HEIGHTS = (0.97, 0.90, 0.75, 0.50, 0.25, 0.10, 0.03)


def runs_above(v, thr):
    out, start = [], None
    for i, x in enumerate(v):
        if x > thr and start is None:
            start = i
        if x <= thr and start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, len(v) - 1))
    return out


def read_map(file, labels):
    im = np.asarray(Image.open(os.path.join(FIG, file)).convert('RGB')).astype(float)
    h, w, _ = im.shape
    coloured = np.abs(im - 255).sum(axis=2) > 60
    cols = runs_above(coloured.sum(axis=0), 0.35 * h)
    b0, b1 = cols[-1]                                  # colour bar: last coloured block of columns
    m0, m1 = cols[0][0], max(c[1] for c in cols[:-1])  # map: all blocks before it
    bar = im[:, (b0 + b1) // 2, :]
    rows = np.where(np.abs(bar - 255).sum(axis=1) > 40)[0]
    top, bot = rows.min(), rows.max()
    dark = (im[:, b1 + 8:w - 2, :].sum(axis=2) < 300).sum(axis=1)
    centres = [(a + b) / 2 for a, b in runs_above(dark, 0) if b - a > 6][:5]
    p = np.polyfit(centres, labels, 1)
    lut_rows = np.arange(top + 2, bot - 1)
    lut = im[top + 2:bot - 1, b0 + 5:b1 - 5, :].mean(axis=1)
    sub = im[top + 3:bot - 3, m0 + 3:m1 - 10, :]
    d = ((sub.reshape(-1, 1, 3) - lut[None, :, :]) ** 2).sum(axis=2)
    val = np.polyval(p, lut_rows)[d.argmin(axis=1)].reshape(sub.shape[:2])
    info = dict(top=np.polyval(p, top), bottom=np.polyval(p, bot), err=np.median(np.sqrt(d.min(axis=1))),
                t=81.0 + 4.0 * (3 + np.arange(sub.shape[1]) + 0.5) / (m1 - m0 + 1))   # t/T of each column
    return val, info                                   # val[row from tip to root, column over 4 periods]


def at_height(val, z):
    n = val.shape[0]
    i = int((1 - z) * n)
    return val[max(0, i - 2):i + 3].mean(axis=0)


maps, tcol = {}, {}
for name, s in SPEC.items():
    val, info = read_map(s['file'], s['labels'])
    maps[name] = val
    tcol[name] = info['t']
    print(f"{name}: colour bar runs from {info['bottom']:+.0f} to {info['top']:+.0f} {s['unit']} "
          f"(outermost labelled ticks {s['labels'][-1]:+d} and {s['labels'][0]:+d}), "
          f"median colour-match error {info['err']:.1f} of 255")

sim = {}
for tag in ('H040T20-cd3', 'H040T20-cd4', 'H040T20-cd5'):
    d = mc.load(tag)
    m = d['times'] > 26.0 + 1e-6
    f = -d['almForce'][m][:, :, 0] * 1000                 # mN/m, column 0 = tip
    n = f.shape[1]
    s_mid = d['s_over_l'] * L
    sim[tag] = dict(sl=d['s_over_l'], f=f, V=np.cumsum(f, axis=1) * L / n,
                    M=(f * s_mid).sum(axis=1) * L / n)    # root moment, mN m

for name in ('force', 'shear'):
    unit = SPEC[name]['unit']
    print(f"\n{name} ({unit}), minimum / maximum over the plotted periods")
    print('  height   reference        Cdn 3            Cdn 4            Cdn 5')
    for z in HEIGHTS:
        r = at_height(maps[name], z)
        line = f'  {z:5.2f}   {r.min():+6.1f} {r.max():+6.1f}'
        for tag, sdat in sim.items():
            i = np.argmin(abs(sdat['sl'] - z))
            x = sdat['f' if name == 'force' else 'V'][:, i]
            line += f'   {x.min():+6.1f} {x.max():+6.1f}'
        print(line)

# consistency of the two reference panels: integral of the force map from the tip against the shear map
fmap = maps['force']
n = fmap.shape[0]
V_from_f = np.cumsum(fmap, axis=0) * L / n               # mN, row 0 = tip
print('\nreference, shear from the integral of the force map against the shear map (mN)')
for z in (0.75, 0.50, 0.25, 0.03):
    a = V_from_f[int((1 - z) * n)]
    b = at_height(maps['shear'], z)
    print(f'  z/l {z:4.2f}: integral {a.min():+6.1f} {a.max():+6.1f} | shear map {b.min():+6.1f} {b.max():+6.1f}')

z_mid = (1 - (np.arange(n) + 0.5) / n) * L
M_ref = (fmap * z_mid[:, None]).sum(axis=0) * L / n      # mN m
print(f'\nroot bending moment range (mN m): reference {np.ptp(M_ref):.1f} '
      f'(min {M_ref.min():+.1f}, max {M_ref.max():+.1f})')
for tag, sdat in sim.items():
    print(f"  {tag}: {np.ptp(sdat['M']):.1f} (min {sdat['M'].min():+.1f}, max {sdat['M'].max():+.1f})")

# ---- values quoted in the revised manuscript -------------------------------------------------
smap = maps['shear']
ns = smap.shape[0]
V_root_map = smap[-max(3, ns // 40):].mean(axis=0)       # lowest 2.5% of the shear map
V_root_int = V_from_f[-1]                                # integral of the force map over the stem
nc = fmap.shape[1]
tt = np.linspace(0.0, 4.0, nc, endpoint=False)           # four periods across the map


def per_period(x, t):
    out = []
    for k in range(4):
        m = (t >= k) & (t < k + 1)
        out.append((x[m].min(), x[m].max()))
    return np.array(out)


print('\nreference base shear (mN), per period (min, max):')
for name, v, t in (('shear map, root', V_root_map, np.linspace(0, 4, smap.shape[1], endpoint=False)),
                   ('integral of force map', V_root_int, tt)):
    pp = per_period(v, t)
    print(f'  {name:22s} overall {v.min():+.1f} {v.max():+.1f} | mean of periods {pp[:, 0].mean():+.1f} '
          f'{pp[:, 1].mean():+.1f} | range {np.ptp(v):.1f}')
ppM = per_period(M_ref, tt)
print(f'reference root moment (mN m): overall {M_ref.min():+.2f} {M_ref.max():+.2f}, mean of periods '
      f'{ppM[:, 0].mean():+.2f} {ppM[:, 1].mean():+.2f}, range {np.ptp(M_ref):.2f}, '
      f'mean period range {(ppM[:, 1] - ppM[:, 0]).mean():.2f}')
i_pos, i_neg = V_root_int.argmax(), V_root_int.argmin()
print(f'reference load centroid at peak base shear: positive peak {M_ref[i_pos] / V_root_int[i_pos] / L:.3f} l, '
      f'negative peak {M_ref[i_neg] / V_root_int[i_neg] / L:.3f} l')
# centroid averaged over the instants within 5% of each peak
for sign, lab in ((1, 'positive'), (-1, 'negative')):
    sel = sign * V_root_int > 0.95 * (sign * V_root_int).max()
    print(f'   {lab} peaks, instants within 5% of the peak: centroid {np.mean(M_ref[sel] / V_root_int[sel]) / L:.3f} l')

print('\nsimulation, same quantities (last three periods):')
ref_rng_V, ref_rng_M = np.ptp(V_root_map), np.ptp(M_ref)
for tag, sdat in sim.items():
    Vb = sdat['V'][:, -1]
    M = sdat['M']
    ip, im = Vb.argmax(), Vb.argmin()
    print(f"  {tag}: base shear {Vb.min():+.1f} {Vb.max():+.1f} (range {np.ptp(Vb):.1f}, {100*np.ptp(Vb)/ref_rng_V:.0f}% of the "
          f"shear-map root, {100*np.ptp(Vb)/np.ptp(V_root_int):.0f}% of the force-map integral) | root moment range "
          f"{np.ptp(M):.2f} ({100*np.ptp(M)/ref_rng_M:.0f}%) | centroid at + peak {M[ip]/Vb[ip]/L:.3f} l, at - peak {M[im]/Vb[im]/L:.3f} l")

print('\nforce amplitude (half the range) by height, simulation at Cdn 4 over reference:')
for z in HEIGHTS:
    r = at_height(maps['force'], z)
    sd = sim['H040T20-cd4']
    i = np.argmin(abs(sd['sl'] - z))
    x = sd['f'][:, i]
    print(f'  {z:5.2f}: reference {np.ptp(r)/2:6.1f}, simulation {np.ptp(x)/2:6.1f}, ratio {np.ptp(x)/np.ptp(r):.2f}')

# ---- table for the repository (referenceData/flexibleVegetation) ------------------------------
t = tcol['force']
cols = [t, np.interp(t, tcol['shear'], V_root_map), M_ref]
names = ['t_over_T', 'V_root_mN', 'M_root_mNm']
for z in HEIGHTS:
    cols.append(at_height(maps['force'], z))
    names.append(f'f_mN_per_m_z{z:.2f}')
for z in HEIGHTS:
    cols.append(np.interp(t, tcol['shear'], at_height(maps['shear'], z)))
    names.append(f'V_mN_z{z:.2f}')
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference_readout')
os.makedirs(out, exist_ok=True)
path = os.path.join(out, 'mimic3_fig14ac_force_shear.csv')
header = [
    '# Jacobsen et al. (2019) Figures 14(a) and 14(c), Mimic 3, l = 0.30 m, wave H040T20:',
    '# distributed total force f (mN/m) and shear force V (mN) at seven heights z/l over four wave periods,',
    '# base shear V_root (lowest 2.5% of the shear map) and root bending moment M_root (integral of f z dz',
    '# over the force map, mN m). Read from the colour maps through their colour bars: the five labelled',
    '# ticks of each bar fix a linear scale and every pixel takes the value of the nearest bar colour.',
    '# The bars run to about +-143 mN/m and +-28 mN. The integral of the force map reproduces the shear',
    '# map to within about 1 mN.',
    ','.join(names)]
with open(path, 'w') as fh:
    fh.write('\n'.join(header) + '\n')
    for row in zip(*cols):
        fh.write(f'{row[0]:.4f},' + ','.join(f'{x:.2f}' for x in row[1:]) + '\n')
print('\nwrote', os.path.normpath(path), len(t), 'rows; t/T', round(t[0], 3), 'to', round(t[-1], 3),
      '| shear columns', len(tcol['shear']))
