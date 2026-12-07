#!/usr/bin/env python3
"""Stability estimate of the explicit actuator-line coupling for the channel
benchmark (Section 4), as quoted in Section 3.2.5 of the revised manuscript.

The drag acts on the beam as a damping that is evaluated at the start of the
step and held fixed.  Linearising f = (1/2) rho_f Cdn d |U_r| U_n about a
relative velocity U_r inclined at theta to the beam tangent gives, for motion
normal to the beam,
    c = (1/2) rho_f Cdn d U_r (1 + sin^2 theta)        [per unit length]
and the unrelaxed update  m (v^{n+1} - v^n)/dt = -c v^n  is stable for
    dt < 2 m / c,   m = rho_b A.
With the relaxation f^n = a f*^n + (1 - a) f^{n-1} the limit is multiplied by
(2 - a)/a.  Here c is averaged along the beam with the square of the first
bending mode of a cantilever as weight.  Pure Python, no numpy.
"""
import math
import re

CASE = '/Volumes/OpenFOAM/tmp/Thesis/beamInTunnel/case1/fineMesh_Case/fine'
TIME = '2.5'                       # steady state
RHO_B, RHO_F, A_SIDE, L_BEAM = 7800.0, 1000.0, 4e-4, 8e-3
CDN = 26.73


def read_vec(path):
    s = open(path).read()
    m = re.search(r'internalField\s+nonuniform\s+List<vector>\s*\n?(\d+)\s*\(', s)
    n, body = int(m.group(1)), s[m.end():]
    return [tuple(float(v) for v in mm.group(1).split())
            for mm in re.finditer(r'\(([-\d.eE+ ]+)\)', body)][:n]


def main():
    fU = read_vec(f'{CASE}/{TIME}/beam_0/fluidU')     # sampled fluid velocity
    W = read_vec(f'{CASE}/{TIME}/beam_0/W')           # beam displacement
    n = len(fU)
    ds = L_BEAM / n
    pos = [(W[i][0], (i + 0.5) * ds + W[i][1]) for i in range(n)]
    b1 = 1.8751
    sig = (math.cosh(b1) + math.cos(b1)) / (math.sinh(b1) + math.sin(b1))

    def phi(x):
        z = b1 * x
        return math.cosh(z) - math.cos(z) - sig * (math.sinh(z) - math.sin(z))

    num = den = 0.0
    for i in range(n):
        j0, j1 = max(0, i - 1), min(n - 1, i + 1)
        tx, ty = pos[j1][0] - pos[j0][0], pos[j1][1] - pos[j0][1]
        tm = math.hypot(tx, ty)
        tx, ty = tx / tm, ty / tm
        U = math.hypot(fU[i][0], fU[i][1])
        ut = fU[i][0] * tx + fU[i][1] * ty
        sin2 = max(0.0, 1.0 - (ut / U) ** 2) if U > 0 else 0.0
        w = phi((i + 0.5) / n) ** 2
        num += 0.5 * U * (1.0 + sin2) * w
        den += w
    c = RHO_F * CDN * A_SIDE * num / den
    m = RHO_B * A_SIDE ** 2
    print(f'beam cells {n}, tip displacement {W[-1][0] * 1e3:.2f} mm')
    print(f'mode-weighted damping c = {c:.4e} N s/m^2, mass m = {m:.4e} kg/m')
    print(f'stability estimate dt < 2 m / c = {2 * m / c:.2e} s '
          f'(time-step study: 2e-2 s stable, larger steps unstable)')
    for a in (1.0, 0.2):
        print(f'  with relaxation factor {a}: dt < {2 * m / c * (2 - a) / a:.2e} s')


if __name__ == '__main__':
    main()
