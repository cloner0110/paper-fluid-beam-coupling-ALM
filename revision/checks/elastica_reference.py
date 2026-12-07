"""Inextensible Euler elastica for a horizontal cantilever under uniform
self-weight w (N/m) and a vertical tip load F (N). Pure Python, no dependencies.

theta(s): slope angle below the horizontal, s: arc length from the clamp.
  EI theta'' = -(F + w (L - s)) cos(theta),   theta(0) = 0,  theta'(L) = 0
Tip deflection: delta_y = int_0^L sin(theta) ds.
Solved by shooting on the root curvature with classical RK4 and bisection.
The step count is doubled to confirm the result is converged.
"""
from math import sin, cos, degrees

L, EI, w = 0.4, 0.02591, 0.758
loads = [0.0, 0.098, 0.196, 0.294, 0.392, 0.490, 0.588]
exp   = [0.089, 0.149, 0.195, 0.227, 0.251, 0.268, 0.281]
fv    = [0.0898, 0.1516, 0.1960, 0.2270, 0.2495, 0.2659, 0.2784]
chen  = [0.0898, 0.1516, 0.1960, 0.2272, 0.2495, 0.2659, 0.2784]

def integrate(F, k0, n):
    h = L / n
    th, k, dy, dx, s = 0.0, k0, 0.0, 0.0, 0.0
    def f(s, th, k):
        return k, -(F + w * (L - s)) * cos(th) / EI, sin(th), cos(th)
    for _ in range(n):
        a1 = f(s, th, k)
        a2 = f(s + h/2, th + h/2*a1[0], k + h/2*a1[1])
        a3 = f(s + h/2, th + h/2*a2[0], k + h/2*a2[1])
        a4 = f(s + h,   th + h*a3[0],   k + h*a3[1])
        th += h/6*(a1[0] + 2*a2[0] + 2*a3[0] + a4[0])
        k  += h/6*(a1[1] + 2*a2[1] + 2*a3[1] + a4[1])
        dy += h/6*(a1[2] + 2*a2[2] + 2*a3[2] + a4[2])
        dx += h/6*(a1[3] + 2*a2[3] + 2*a3[3] + a4[3])
        s  += h
    return th, k, dy, dx

def solve(F, n):
    lo, hi = 0.0, 80.0          # root curvature bracket (1/m)
    assert integrate(F, lo, n)[1] < 0 < integrate(F, hi, n)[1]
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if integrate(F, mid, n)[1] > 0: hi = mid
        else: lo = mid
    return integrate(F, 0.5 * (lo + hi), n)

print(f"{'F (N)':>6} {'exp':>6} {'Chen':>7} {'FV':>7} {'elastica n=4000':>16} {'n=8000':>10} {'FV-el (mm)':>11} {'FV vs el %':>10} {'tip angle':>9} {'tip x (m)':>9}")
for F, e, c, v in zip(loads, exp, chen, fv):
    th, k, d, x = solve(F, 4000)
    d2 = solve(F, 8000)[2]
    print(f"{F:6.3f} {e:6.3f} {c:7.4f} {v:7.4f} {d:16.7f} {d2:10.7f} {1e3*(v-d2):11.3f} {100*(v-d2)/d2:10.3f} {degrees(th):9.2f} {x:9.4f}")
print("linear beam, F = 0: w L^4 / (8 EI) = %.5f m" % (w*L**4/(8*EI)))
