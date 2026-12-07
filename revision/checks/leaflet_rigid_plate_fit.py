#!/usr/bin/env python3
"""Morison fit of the unsteady rigid-plate force histories of the leaflet benchmark.

Stored body-fitted runs (Re = 10, plate of height L = 8 mm in the 10 mm channel, one cell
of span w = 0.212 mm, inlet velocity U(t) = U0 cos(omega t), U0 = 0.01 m/s):
  Thesis/leaflet/cfd_Analysis_cases/dragCalib/kcEffects_St1   (T = 1 s)
  Thesis/leaflet/cfd_Analysis_cases/dragCalib/kcEffects-St05  (T = 2 s)
Force on the plate from postProcessing/forces/0/force.dat (total_x), last two periods.

Fits, by linear least squares:
  (a) F = 1/2 rho Cd  A U|U|                  + rho CM (pi L^2/4) w dU/dt
  (b) F = 1/2 rho Cd1 A U0 U   (linear in U)  + rho CM (pi L^2/4) w dU/dt
with A = L w.  Pure Python.
"""
import math

ROOT = '/Volumes/OpenFOAM/tmp/Thesis/leaflet/cfd_Analysis_cases/dragCalib'
RHO, U0, L, W = 1000.0, 0.01, 0.008, 2.12e-4
A = L * W
VREF = math.pi * L * L / 4 * W


def solve2(rows, y):
    s11 = sum(r[0] * r[0] for r in rows); s12 = sum(r[0] * r[1] for r in rows); s22 = sum(r[1] * r[1] for r in rows)
    b1 = sum(r[0] * v for r, v in zip(rows, y)); b2 = sum(r[1] * v for r, v in zip(rows, y))
    det = s11 * s22 - s12 * s12
    a, b = (b1 * s22 - b2 * s12) / det, (s11 * b2 - s12 * b1) / det
    ss_res = sum((v - a * r[0] - b * r[1]) ** 2 for r, v in zip(rows, y))
    m = sum(y) / len(y)
    return a, b, 1 - ss_res / sum((v - m) ** 2 for v in y)


for case, T in (('kcEffects_St1', 1.0), ('kcEffects-St05', 2.0)):
    om = 2 * math.pi / T
    t, f = [], []
    for line in open(f'{ROOT}/{case}/postProcessing/forces/0/force.dat'):
        if line.startswith('#'):
            continue
        p = line.split()
        t.append(float(p[0])); f.append(float(p[1]))
    t_end = t[-1]                                   # last two whole periods of the record
    sel = [(a, b) for a, b in zip(t, f) if t_end - 2 * T < a <= t_end + 1e-9][::10]
    tt = [a for a, _ in sel]; ff = [b for _, b in sel]
    U = [U0 * math.cos(om * a) for a in tt]
    dU = [-U0 * om * math.sin(om * a) for a in tt]
    fmax, fmin = max(ff), min(ff)
    # phase of the force fundamental relative to the velocity
    c = 2 / len(tt) * sum(v * math.cos(om * a) for a, v in zip(tt, ff))
    s = 2 / len(tt) * sum(v * math.sin(om * a) for a, v in zip(tt, ff))
    lead = math.degrees(math.atan2(-s, c))
    qa, qb, qr2 = solve2([(0.5 * RHO * A * u * abs(u), RHO * VREF * d) for u, d in zip(U, dU)], ff)
    la, lb, lr2 = solve2([(0.5 * RHO * A * U0 * u, RHO * VREF * d) for u, d in zip(U, dU)], ff)
    KC = U0 * T / W
    print(f"{case}: T = {T} s, KC (on the thickness) = {KC:.0f}, window {tt[0]:.2f}-{tt[-1]:.2f} s")
    print(f"   force peaks {1e6*fmax:+.3f} / {1e6*fmin:+.3f} uN, peak-based Cd = {fmax/(0.5*RHO*A*U0*U0):.1f} / {-fmin/(0.5*RHO*A*U0*U0):.1f}")
    print(f"   force fundamental leads the velocity by {lead:+.1f} deg")
    print(f"   (a) quadratic drag + inertia: Cd  = {qa:6.1f}, CM = {qb:6.2f}, R^2 = {qr2:.4f}, "
          f"inertia/drag amplitude = {abs(qb)*RHO*VREF*U0*om/(qa*0.5*RHO*A*U0*U0):.3f}")
    print(f"   (b) linear drag + inertia   : Cd1 = {la:6.1f}, CM = {lb:6.2f}, R^2 = {lr2:.4f}, "
          f"inertia/drag amplitude = {abs(lb)*RHO*VREF*U0*om/(la*0.5*RHO*A*U0*U0):.3f}")
