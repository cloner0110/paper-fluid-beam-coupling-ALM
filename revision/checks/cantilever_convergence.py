#!/usr/bin/env python3
"""Mesh convergence of the beam solver on the large-deflection cantilever, and the
seven tip loads of Table A1 rerun.  Pure Python.

Solver values are the free-end vertical displacements written by beamFoam on xenosim,
/mnt/backup/cloner0110/paper-revision/cantilever-convergence/ (results.dat and the
loads_N80_q0.758 set), run on 2026-11-28 from the moorFV tutorial
largeDeflectionCantilever with only nSegments, the tip load and the write precision
changed (Newton tolerances 1e-13 in the mesh series).

Exact reference: inextensible Euler elastica, shooting with RK4 and bisection.
"""
from math import sin, cos, log

L = 0.4
E, b, h = 194.3e9, 0.025, 0.0004
EI = E * b * h**3 / 12                      # 0.0259067 N m^2, as the solver computes it


def integrate(F, w, k0, n):
    ds = L / n
    th, k, dy, s = 0.0, k0, 0.0, 0.0

    def f(s, th, k):
        return k, -(F + w * (L - s)) * cos(th) / EI, sin(th)
    for _ in range(n):
        a1 = f(s, th, k)
        a2 = f(s + ds/2, th + ds/2*a1[0], k + ds/2*a1[1])
        a3 = f(s + ds/2, th + ds/2*a2[0], k + ds/2*a2[1])
        a4 = f(s + ds, th + ds*a3[0], k + ds*a3[1])
        th += ds/6*(a1[0] + 2*a2[0] + 2*a3[0] + a4[0])
        k += ds/6*(a1[1] + 2*a2[1] + 2*a3[1] + a4[1])
        dy += ds/6*(a1[2] + 2*a2[2] + 2*a3[2] + a4[2])
        s += ds
    return k, dy


def elastica(F, w, n=8000):
    lo, hi = 0.0, 80.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if integrate(F, w, mid, n)[0] > 0:
            hi = mid
        else:
            lo = mid
    return integrate(F, w, 0.5 * (lo + hi), n)[1]


# ---- mesh series, F = 0.588 N, self-weight through rho*g ----------------------
w_g = 7730 * b * h * 9.81                   # 0.758313 N/m
mesh = [(10, 0.27771792076092), (20, 0.2782409259098), (40, 0.2783711671431),
        (80, 0.27840369517222), (160, 0.27841182515583), (320, 0.27841385752516),
        (640, 0.27841436560958)]
exact = elastica(0.588, w_g)
rich = mesh[-1][1] + (mesh[-1][1] - mesh[-2][1]) / 3
print(f"EI = {EI:.7f} N m^2, self-weight = {w_g:.6f} N/m")
print(f"elastica (inextensible), F = 0.588 N : {exact:.9f} m")
print(f"Richardson limit of the solver       : {rich:.9f} m "
      f"(differs from the elastica by {1e6*(rich-exact):+.2f} um, {100*(rich-exact)/exact:+.5f} %)")
print(f"{'N':>5} {'tip deflection (m)':>19} {'error vs limit (m)':>19} {'error (%)':>10} "
      f"{'ratio':>6} {'order':>6}")
prev = None
for n, d in mesh:
    e = rich - d
    if prev:
        print(f"{n:5d} {d:19.10f} {e:19.3e} {100*e/rich:10.5f} {prev/e:6.3f} {log(prev/e)/log(2):6.3f}")
    else:
        print(f"{n:5d} {d:19.10f} {e:19.3e} {100*e/rich:10.5f}")
    prev = e
print("order from successive differences:")
for i in range(2, len(mesh)):
    d0, d1, d2 = mesh[i-2][1], mesh[i-1][1], mesh[i][1]
    r = (d1 - d0) / (d2 - d1)
    print(f"  N = {mesh[i-2][0]:3d}, {mesh[i-1][0]:3d}, {mesh[i][0]:3d} : ratio {r:.4f}, order {log(r)/log(2):.4f}")

# ---- the seven loads of Table A1 on 80 cells, self-weight 0.758 N/m -----------
print("\nTable A1 rerun, 80 cells, distributed self-weight 0.758 N/m")
loads = [0.0, 0.098, 0.196, 0.294, 0.392, 0.490, 0.588]
table = [0.0898, 0.1516, 0.1960, 0.2270, 0.2495, 0.2659, 0.2784]      # "This work" as submitted
rerun = [0.089817827170452, 0.15160584251577, 0.19600390714178, 0.22718446105009,
         0.24947961757016, 0.26590872139069, 0.27839692755746]
print(f"{'F (N)':>6} {'table':>7} {'rerun':>10} {'4 dp':>7} {'elastica':>10} {'4 dp':>7} {'rerun-elastica (%)':>19}")
for F, t, r in zip(loads, table, rerun):
    el = elastica(F, 0.758)
    print(f"{F:6.3f} {t:7.4f} {r:10.6f} {r:7.4f} {el:10.6f} {el:7.4f} {100*(r-el)/el:19.4f}")
