#!/usr/bin/env python3.11
"""Figure for the reply to Referee 3, comment 5: effect of the sampling distance in the wave flume.

Two panels in the style of the flume figures of the paper (mimic3_common.py, plot_style_preference.md):
serif text, saturated red / blue / magenta trio with dashes only, ticks inside, dotted grey grid,
shared frameless legend above the panels.
 (a) tip displacement about its mean over one wave period for the three sampling distances, simulated,
 (b) the same curves after each is shifted later by the wave travel time over its sampling distance.
Time is measured in each run from the instant of peak velocity in the fluid column at the stem.
Data and definitions are those of flume_sampling_compare.py.
Usage: flume_sampling_plot.py [t_end]   -> ../response/figures/flume_sampling_distance.pdf
"""
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np

import flume_sampling_compare as c

# included at 0.92 of the text width of the letter (shrink about 0.67), as the along-blade figure of the paper
plt.rcParams.update({'font.family': 'serif', 'axes.labelsize': 15, 'xtick.labelsize': 12.5,
                     'ytick.labelsize': 12.5, 'legend.fontsize': 12.5})
# parameter-sweep trio of the paper: baseline blue long dash, then red dash-dot and magenta dotted
COLOR = {0.375: '#1F4FA8', 0.18: '#E41A1C', 0.08: '#D63A8A'}
DASH = {0.375: (6, 3), 0.18: (6, 2.5, 1.5, 2.5), 0.08: (1.5, 2.0)}
LABEL = {0.375: r'$\ell_s = 0.375$ m (baseline)', 0.18: r'$\ell_s = 0.18$ m', 0.08: r'$\ell_s = 0.08$ m'}


def apply_style4(ax):
    for spine in ax.spines.values():
        spine.set_linewidth(0.8)
    ax.xaxis.set_minor_locator(ticker.AutoMinorLocator())
    ax.yaxis.set_minor_locator(ticker.AutoMinorLocator())
    ax.tick_params(which='both', direction='in', top=True, right=True)
    ax.tick_params(which='major', length=4)
    ax.tick_params(which='minor', length=2)
    ax.grid(True, which='major', ls=':', lw=0.5, color='0.82', zorder=0)


def period_curve(ts, xs, phase_deg):
    """Phase average over the three periods, mean removed, trigonometric interpolation over one period.
    Time is t/T measured from the instant of peak velocity at the stem."""
    n = len(ts) // 3
    x = np.mean(np.reshape(xs, (3, n)), axis=0)
    tau0 = (ts[0] / c.T - phase_deg / 360.0) % 1.0
    X = np.fft.rfft(x) / n
    fine = np.linspace(0.0, 1.0, 400, endpoint=False)
    y = np.zeros_like(fine)
    for h in range(1, len(X)):
        f = 1.0 if (n % 2 == 0 and h == n // 2) else 2.0
        y += f * (X[h] * np.exp(2j * np.pi * h * (fine - tau0))).real
    return fine, y


runs = c.all_runs()
ts = c.window(runs, float(sys.argv[1]) if len(sys.argv) > 1 else None)
m = c.metrics(runs, ts)

fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.55), sharey=True)
for (name, ls, d), r in zip(runs, m):
    fine, y = period_curve(ts, [d[t][0] for t in ts], r['pus'])
    for ax, shift in zip(axes, (0.0, r['kls'] / 360.0)):
        tt = (fine + shift) % 1.0
        order = np.argsort(tt)
        ax.plot(tt[order], y[order] / c.L, color=COLOR[ls], lw=2.0, dashes=DASH[ls], label=LABEL[ls], zorder=4)

for ax, text in zip(axes, ('(a) simulated', r'(b) shifted by $k\ell_s/\omega$')):
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.066, 0.066)
    ax.set_yticks(np.arange(-0.06, 0.061, 0.03))
    ax.set_xlabel(r'$t/T$ ($-$)')
    ax.text(0.5, 0.94, text, transform=ax.transAxes, ha='center', va='top', fontsize=13.5, zorder=6,
            bbox=dict(facecolor='white', alpha=0.75, edgecolor='none', pad=1.5))
    apply_style4(ax)
axes[0].set_ylabel(r'$(x_s-\overline{x}_s)/l$ ($-$)')

handles, labels = axes[0].get_legend_handles_labels()
fig.legend(handles, labels, frameon=False, loc='upper center', ncol=3, bbox_to_anchor=(0.5, 1.0), fontsize=12,
           handlelength=2.6)
fig.tight_layout(rect=(0, 0, 1, 0.91))
out = os.path.join(c.HERE, '..', 'response', 'figures')
os.makedirs(out, exist_ok=True)
path = os.path.join(out, 'flume_sampling_distance.pdf')
fig.savefig(path)
print('saved', os.path.normpath(path), '| window', ts[0], 'to', ts[-1], 's')
print('mean tip displacement (mm):', ', '.join(f"{r['name']} {1e3*r['mw']:+.2f}" for r in m))
