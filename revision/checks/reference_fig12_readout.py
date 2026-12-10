#!/usr/bin/env python3
"""Read-out of Jacobsen et al. (2019), Figure 12(a,b): fitted inertia and drag coefficients of
Mimic 3 with l = 0.30 m (dark teal stars) against the Keulegan-Carpenter number.

The figure is vector graphics. The page is converted with `pdftocairo -svg`, the star markers are
the filled dark teal paths with ten vertices, and their centres are the centroids of those
vertices. The axes are calibrated on the grey gridlines of each panel:
  x: decade gridlines at KC = 1, 10, 100 (logarithmic),
  y: the bottom and top gridlines, which coincide with the frame and carry the tick labels
     0 and 4 in panel (a) and 0 and 10 in panel (b).
The KC values obtained agree with Table 3 of the reference to within 1%.

The drag coefficients read in this way are about 0.22 above those stored in
referenceData/flexibleVegetation/mimic3_fig12b_cd_l030.csv at every condition, i.e. a constant
vertical shift of about 1.4 pt on the page. Both are printed.

Usage: reference_fig12_readout.py [path to the PDF of the reference]
Needs pdftocairo (poppler). Pure Python otherwise.
"""
import collections
import math
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PDF = '/Volumes/OpenFOAM/tmp/Thesis/flexVeg/docs/jacobsenBakkerUijttewaalUittenbogaard2019.pdf'
PAGE = 21                                    # page of the PDF that carries Figure 12
STORED = os.path.join(HERE, '..', '..', 'referenceData', 'flexibleVegetation', 'mimic3_fig12b_cd_l030.csv')
TEAL = 'fill="rgb(0.392151%, 43.920898%, 54.510498%)"'
NUM = r'-?\d+(?:\.\d+)?(?:e-?\d+)?'
KC = collections.OrderedDict([('H040T10', 5.6), ('H040T20', 19.3), ('H070T15', 20.9), ('H070T25', 39.7),
                              ('H110T20', 55.1), ('H110T30', 72.8), ('H160T35', 108.4)])
YMAX = (4.0, 10.0)                           # top tick label of panels (a) and (b)


def panels(svg):
    """Bottom y, top y and decade gridline x of each panel, from the vertical grey gridlines."""
    pat = re.compile(r'<path[^>]*stroke="rgb\(87\.451172%[^>]*d="M (' + NUM + ') (' + NUM + ') L (' + NUM + ') (' + NUM
                     + r') " transform="matrix\((' + NUM + '), 0, 0, (' + NUM + '), (' + NUM + '), (' + NUM + r')\)"')
    frames = collections.OrderedDict()
    for m in pat.finditer(svg):
        x0, y0, x1, y1, a, d, tx, ty = map(float, m.groups())
        if abs(x0 - x1) < 1e-3 and abs(y1 - y0) > 30:
            frames.setdefault(round(ty, 2), []).append((round(tx + a * x0, 3), ty + d * y0, ty + d * y1))
    return [dict(bot=v[0][1], top=v[0][2], xs=sorted(set(x for x, _, _ in v))) for v in frames.values()]


def stars(svg):
    out = []
    for m in re.finditer(r'<path fill-rule="nonzero" ' + re.escape(TEAL) + r' fill-opacity="1" d="([^"]*)"/>', svg):
        pts = [(float(a), float(b)) for a, b in re.findall(r'[ML] (' + NUM + ') (' + NUM + ')', m.group(1))]
        if pts[0] == pts[-1]:
            pts = pts[:-1]
        if len(pts) == 10:
            out.append((sum(p[0] for p in pts) / 10, sum(p[1] for p in pts) / 10))
    return out


def main():
    pdf = sys.argv[1] if len(sys.argv) > 1 else PDF
    with tempfile.TemporaryDirectory() as tmp:
        svg_path = os.path.join(tmp, 'page.svg')
        subprocess.run(['pdftocairo', '-svg', '-f', str(PAGE), '-l', str(PAGE), pdf, svg_path], check=True)
        svg = open(svg_path).read()
    pan, mk = panels(svg), stars(svg)
    stored = {}
    if os.path.exists(STORED):
        for line in open(STORED):
            if not line.startswith('#'):
                c = line.strip().split(',')
                stored[c[0]] = (float(c[2]), float(c[3]))
    for k, name in enumerate(('(a) inertia coefficient C_M', '(b) drag coefficient C_D')):
        p = pan[k]
        x0, dec = p['xs'][0], p['xs'][1] - p['xs'][0]
        pts = sorted((10 ** ((cx - x0) / dec), YMAX[k] * (p['bot'] - cy) / (p['bot'] - p['top']))
                     for cx, cy in mk if p['top'] - 2 < cy < p['bot'] + 2)
        print(f'\nFigure 12{name}, Mimic 3, l = 0.30 m: {len(pts)} stars')
        for cond, kc in KC.items():
            vals = sorted(v for a, v in pts if abs(math.log10(a / kc)) < 0.012)
            line = f"  {cond}  KC = {kc:5.1f}   " + ', '.join(f'{v:.2f}' for v in vals)
            if k == 1 and cond in stored:
                line += f"      stored: {stored[cond][0]:.2f}, {stored[cond][1]:.2f}"
            print(line)


if __name__ == '__main__':
    main()
