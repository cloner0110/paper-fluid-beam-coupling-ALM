#!/usr/bin/env python3.11
"""Leaflet comparison panel of the revised manuscript, with case C1 drawn from the run the table reports.

The panel of the submitted manuscript (leaflet_panel.pdf, made by Thesis/leaflet/analysis/plot_leaflet_runs.py)
draws C1 from alm_data/normal_runs/data/Re10_St1.dat, which is the run at dt = 1e-4 s (half-amplitude
2.355 mm). The time-step study adopts dt = 5e-5 s, and the metrics table gives C1 for that run
(+2.91 / -1.74 mm, half-amplitude 2.32 mm). This script redraws the panel with C1 taken from
alm_data/timeStep/dt_5e-05.dat. Cases C2 to C4, the reference traces, the alignment and the style are
those of the original script, which is imported unchanged and left untouched.

scipy is not installed for python3.11, so the one scipy routine the original uses (savgol_filter, default
mode 'interp') is supplied here in numpy: least-squares polynomial coefficients for the interior and a
polynomial fit to the first and the last window for the edges, as scipy does.
Output: ../manuscript/figures/leaflet_panel_revised.pdf and a PNG copy in preview/.
"""
import os
import sys
import types

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def savgol_filter(x, window_length, polyorder):
    x = np.asarray(x, dtype=float)
    half = window_length // 2
    pos = np.arange(-half, half + 1)
    coeffs = np.linalg.pinv(np.vander(pos, polyorder + 1, increasing=True))[0]
    y = np.convolve(x, coeffs[::-1], mode='same')
    idx = np.arange(window_length)
    y[:half] = np.polyval(np.polyfit(idx, x[:window_length], polyorder), idx[:half])
    y[-half:] = np.polyval(np.polyfit(idx, x[-window_length:], polyorder), idx[-half:])
    return y


stub = types.ModuleType('scipy.signal')
stub.savgol_filter = savgol_filter
sys.modules.setdefault('scipy', types.ModuleType('scipy'))
sys.modules['scipy.signal'] = stub
sys.path.insert(0, '/Volumes/OpenFOAM/tmp/Thesis/leaflet/analysis')
import plot_leaflet_runs as plr  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
C1_RUN = plr.ROOT / 'alm_data' / 'timeStep' / 'dt_5e-05.dat'
_load_alm = plr.load_alm


def load_alm(key):
    if key == 'Re10_St1':
        arr = np.loadtxt(C1_RUN, skiprows=3)
        return arr[:, 0], arr[:, 1] * 1.0e3
    return _load_alm(key)


plr.load_alm = load_alm

fig, axes = plt.subplots(2, 2, figsize=(11.6, 8.4), sharex=True)
for ax, case in zip(axes.flat, plr.CASES):
    shift = plr.plot_case(ax, case, show_xlabel=(ax in axes[-1, :]), show_ylabel=(ax in axes[:, 0]))
    t, w = load_alm(case['key'])
    m = (t >= plr.T_MIN) & (t <= plr.T_MAX)
    print(f"{case['label']:18s} max {w[m].max():+.2f} min {w[m].min():+.2f} "
          f"half-range {(w[m].max() - w[m].min()) / 2:.2f} mm | shift removed {shift:+.3f} s")
fig.tight_layout()
out = os.path.join(HERE, '..', 'manuscript', 'figures', 'leaflet_panel_revised.pdf')
fig.savefig(out)
os.makedirs(os.path.join(HERE, 'preview'), exist_ok=True)
fig.savefig(os.path.join(HERE, 'preview', 'leaflet_panel_revised.png'), dpi=110)
print('saved', os.path.normpath(out))
