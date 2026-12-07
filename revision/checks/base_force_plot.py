#!/usr/bin/env python3.11
"""Base-force figure of the flume section with the corrected experimental band.

Same data and style as plot_base_force.py (Thesis/flexVeg/analysis), which draws mimic3_base_force.pdf
with a band at +-20 mN. That value is only the outermost label of the colour bar of Figure 14(c) of
Jacobsen et al. (2019). The bar runs to about +-28 mN, and the base shear read through it oscillates
between about -26 and +26 mN (jacobsen_fig14_readout.py). The band is redrawn at those extrema.
The original figure is not touched. Output: ../manuscript/figures/mimic3_base_force_revised.pdf
"""
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt

sys.path.insert(0, '/Volumes/OpenFOAM/tmp/Thesis/flexVeg/analysis')
import mimic3_common as mc

HERE = os.path.dirname(os.path.abspath(__file__))
TAGS = ('H040T20-cd3', 'H040T20-cd4', 'H040T20-cd5')
V_LO, V_HI = -26.2, 25.9          # mN, root of the shear map of Figure 14(c), jacobsen_fig14_readout.py

plt.rcParams.update(mc.FONTS)
fig, ax = plt.subplots(figsize=(5.8, 4.4))

ax.axhspan(V_LO, V_HI, facecolor=mc.C_REF, alpha=0.14, zorder=1)
ax.axhline(V_HI, color=mc.C_REF, lw=0.8, ls='--', zorder=2)
ax.axhline(V_LO, color=mc.C_REF, lw=0.8, ls='--', zorder=2)
band = mpatches.Patch(facecolor=mc.C_REF, alpha=0.25, edgecolor=mc.C_REF, linestyle='--',
                      label='Base-shear extrema (Fig 14c)')

for tag in TAGS:
    d = mc.load(tag)
    t, fx, m = d['times'], d['base_fx'] * 1000, d['m']
    tt = (t - t[-1]) / d['wave']['T'] + 3.0
    print(f'{tag}: max {fx[m].max():+.1f} mN, min {fx[m].min():+.1f} mN')
    ax.plot(tt[m], fx[m], color=mc.COLOR[tag], lw=2.0, dashes=mc.DASH[tag],
            label=f'ALM, $C_{{dn}} = {mc.cdn_of(tag):g}$', zorder=3)

ax.set_xlabel(r'$t/T$ ($-$)')
ax.set_ylabel('Horizontal base force (mN)')
ax.set_xlim(-0.05, 3.05)
ax.set_ylim(-46, 52)
mc.apply_style4(ax)
h, _ = ax.get_legend_handles_labels()
ax.legend(handles=h + [band], frameon=False, loc='upper left', ncol=2, handlelength=2.4,
          handletextpad=0.5, columnspacing=1.2, fontsize=10.5)
fig.tight_layout()
out = os.path.join(HERE, '..', 'manuscript', 'figures', 'mimic3_base_force_revised.pdf')
fig.savefig(out)
fig.savefig(os.path.join(HERE, 'preview', 'base_force_revised.png'), dpi=150)
print('saved', os.path.normpath(out))
