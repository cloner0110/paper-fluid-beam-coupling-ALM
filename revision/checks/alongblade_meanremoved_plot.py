#!/usr/bin/env python3.11
"""Preview for Referee 3, comment 27: the along-blade figure with mean-removed signals.

Same data, alignment, layout and style as plot_alongblade_timeseries.py (Thesis/flexVeg/analysis),
which draws mimic3_alongblade_timeseries.pdf. The only change is the ordinate: every curve, measured
and simulated, is drawn about its own mean over the plotted wave period, so the pre-tension offset
of the measured blade no longer enters the comparison.
The original figure is not touched. Output: ../manuscript/figures/mimic3_alongblade_meanremoved.pdf,
which the revised manuscript includes, and a copy with a PNG in preview/.
"""
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, '/Volumes/OpenFOAM/tmp/Thesis/flexVeg/analysis')
import mimic3_common as mc

HERE = os.path.dirname(os.path.abspath(__file__))
STATIONS = [1.00, 0.75, 0.50, 0.25]
TAGS = ('H040T20-cd3', 'H040T20-cd4', 'H040T20-cd5')
LBL = {tag: f'ALM, $C_{{dn}} = {mc.cdn_of(tag):g}$' for tag in TAGS}


def find_peaks(x, height=None):
    """Indices of the local maxima of x (scipy is not installed for python3.11)."""
    i = np.where((x[1:-1] > x[:-2]) & (x[1:-1] >= x[2:]))[0] + 1
    if height is not None:
        i = i[x[i] >= height]
    return i, None


def period_mean(t, x):
    """Time mean over the plotted period (trapezoidal, the digitised points are not equispaced)."""
    return np.trapezoid(x, t) / (t[-1] - t[0])


exp = {s: np.loadtxt(f'{mc.VAL_DIR}/{mc.EXP_CSV[s]}', delimiter=',') for s in STATIONS}
te, xe = exp[1.00][:, 0], exp[1.00][:, 1]
ep, _ = find_peaks(xe, height=0.02)
exp_peak_t = te[ep[-1]]
win_lo, win_hi = exp_peak_t - 1.0, exp_peak_t

runs = {}
for tag in TAGS:
    d = mc.load(tag)
    t, W, sl = d['times'], d['W'][:, :, 0], d['s_over_l']
    i_tip = np.argmin(abs(sl - 1.0))
    peaks, _ = find_peaks(W[:, i_tip])
    shift = exp_peak_t - t[peaks[-1]] / mc.T
    runs[tag] = dict(t=t / mc.T + shift, W=W, sl=sl)

plt.rcParams.update({**mc.FONTS, 'axes.labelsize': 15, 'xtick.labelsize': 12.5,
                     'ytick.labelsize': 12.5, 'legend.fontsize': 12.5})
fig, axes = plt.subplots(2, 2, figsize=(8.6, 6.2), sharex=True)

for ax, s in zip(axes.flat, STATIONS):
    tex, xex = exp[s][:, 0], exp[s][:, 1]
    me = (tex >= win_lo) & (tex <= win_hi)
    mean_e = period_mean(tex[me], xex[me])
    ye = xex[me] - mean_e
    ax.plot(tex[me] - win_lo, ye, color=mc.C_EXP, lw=1.6, ls='-',
            label='Experiment (Jacobsen 2019)', zorder=3)
    line = f's/l {s:.2f} | experiment mean {mean_e*300:+.2f} mm, max {ye.max()*300:+.2f}, min {ye.min()*300:+.2f} mm'
    for tag in TAGS:
        r = runs[tag]
        i = np.argmin(abs(r['sl'] - s))
        ms = (r['t'] >= win_lo - 1e-9) & (r['t'] <= win_hi + 1e-9)
        ys = r['W'][ms, i] / mc.L_STEM
        mean_s = period_mean(r['t'][ms], ys)
        ys = ys - mean_s
        ax.plot(r['t'][ms] - win_lo, ys, color=mc.COLOR[tag], lw=2.0, dashes=mc.DASH[tag],
                label=LBL[tag], zorder=4)
        line += f' | Cdn {mc.cdn_of(tag):g}: mean {mean_s*300:+.2f}, max {ys.max()*300:+.2f}, min {ys.min()*300:+.2f}'
    print(line)

    ax.axhline(0.0, color='0.55', lw=0.6, zorder=1)
    ax.set_ylim(-0.075, 0.075)
    ax.set_yticks(np.arange(-0.06, 0.061, 0.03))
    ax.set_xlim(-0.02, 1.02)
    ax.text(0.5, 0.94, f's/l = {s:.2f}', transform=ax.transAxes, ha='center', va='top',
            fontsize=13.5, zorder=6, bbox=dict(facecolor='white', alpha=0.75, edgecolor='none', pad=1.5))
    mc.apply_style4(ax)

for ax in axes[1]:
    ax.set_xlabel(r'$t/T$ ($-$)')
for ax in axes[:, 0]:
    ax.set_ylabel(r'$(x_s-\overline{x}_s)/l$ ($-$)')

handles, labels = axes[0, 0].get_legend_handles_labels()
fig.legend(handles, labels, frameon=False, loc='upper center', ncol=4, bbox_to_anchor=(0.5, 1.0), fontsize=12)
fig.tight_layout(rect=(0, 0, 1, 0.95))
out = os.path.join(HERE, 'preview')
os.makedirs(out, exist_ok=True)
fig.savefig(os.path.join(out, 'alongblade_meanremoved.pdf'))
fig.savefig(os.path.join(out, 'alongblade_meanremoved.png'), dpi=170)
ms = os.path.join(HERE, '..', 'manuscript', 'figures')
os.makedirs(ms, exist_ok=True)
fig.savefig(os.path.join(ms, 'mimic3_alongblade_meanremoved.pdf'))
print('saved', os.path.normpath(os.path.join(ms, 'mimic3_alongblade_meanremoved.pdf')))
