#!/usr/bin/env python3.11
"""Figure 10(b) of the revised manuscript: sampling-distance panel of the channel case.

Same data, layout, fonts and colours as the sampling panel drawn by
figures/scripts/plot_beamtunnel_studies.py, which is left untouched. The only change is the
legend symbol: the sampling distance is written as the length ell_s, as in the revised text
(comments 7 and 11 of Reviewer 5), and no longer as r_s.
Output: ../manuscript/figures/sampling_study_paper_revised.pdf and a PNG copy in preview/.
"""
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

sys.path.insert(0, '/Volumes/OpenFOAM/tmp/Thesis/beamInTunnel/plots/scripts')
from _style import apply_style, load_dat, DATA, C_PRESENT, C_RED, C_MAGENTA, C_REF  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = {
    'font.family': 'serif',
    'axes.labelsize': 9.5,
    'xtick.labelsize': 8.5,
    'ytick.labelsize': 8.5,
    'legend.fontsize': 8.0,
    'mathtext.fontset': 'dejavuserif',
}
LW = 1.4
SAMPLING = [
    ("sampling_dist1.dat", r"$\ell_s = 0.53$ mm",          C_RED,     (6, 3)),
    ("sampling_dist2.dat", r"$\ell_s = 1.59$ mm",          '#FF7F00', (6, 2.5, 1.5, 2.5)),
    ("sampling_dist3.dat", r"$\ell_s = 3.18$ mm (base)",   C_PRESENT, (4, 2)),
    ("sampling_dist5.dat", r"$\ell_s = 3.71$ mm",          '#4DAF4A', (5, 2)),
    ("sampling_dist6.dat", r"$\ell_s = 4.77$ mm",          C_MAGENTA, (3, 1, 3, 1)),
    ("sampling_dist4.dat", r"$\ell_s = 6.36$ mm (upstream of inlet)", C_REF, (1.5, 2.0)),
]
# Figure 10: two panels at 0.48\textwidth, identical canvas to the kernel-width panel beside it.
F10 = dict(figsize=(3.54, 3.45), axrect=[0.145, 0.42, 0.815, 0.555], legend_top=0.295)

plt.rcParams.update(FONTS)
fig = plt.figure(figsize=F10['figsize'])
ax = fig.add_axes(F10['axrect'])
apply_style(ax)
handles = []
for dat, label, color, dashes in SAMPLING:
    data = load_dat(os.path.join(DATA, dat))
    if data.size == 0:
        raise SystemExit(f'missing or empty data file: {dat}')
    line, = ax.plot(data[:, 0], data[:, 1] * 1000, color=color, lw=LW, dashes=dashes, label=label)
    handles.append(line)
    print(f'{dat}: {len(data)} points, final tip displacement {data[-1, 1] * 1000:.3f} mm')
ax.set_xlabel('Time (s)')
ax.set_ylabel('Tip displacement (mm)')
ax.set_xlim(0, 2.5)
fig.legend(handles=handles, loc='upper center', ncol=1, bbox_to_anchor=(0.5, F10['legend_top']),
           frameon=False, handlelength=2.6, handletextpad=0.5, columnspacing=1.0,
           labelspacing=0.35, borderaxespad=0.0, title_fontsize=FONTS['legend.fontsize'])
out = os.path.join(HERE, '..', 'manuscript', 'figures', 'sampling_study_paper_revised.pdf')
fig.savefig(out)  # no tight bbox: identical canvas to the kernel-width panel
os.makedirs(os.path.join(HERE, 'preview'), exist_ok=True)
fig.savefig(os.path.join(HERE, 'preview', 'sampling_study_paper_revised.png'), dpi=200)
print('saved', os.path.normpath(out))
