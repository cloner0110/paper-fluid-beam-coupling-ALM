#!/usr/bin/env python3
"""Wave-flume runs: quantities asked for by Referees 3 and 4, from the stored analysis
caches Thesis/flexVeg/analysis/mimic3_cache_<tag>.npz (last three wave periods).

 1. Sampled velocity and velocity in the fluid column at the stem for Cdn = 3, 4, 5.
 2. Base force, root bending moment and height of the load centroid.
 3. Raw, linearly corrected and quadratically corrected captured fractions.
 4. Added-mass dynamic amplification bound (Euler-Bernoulli first mode).
Pure Python.
"""
import ast
import math
import struct
import zipfile

C = '/Volumes/OpenFOAM/tmp/Thesis/flexVeg/analysis'
L, NB = 0.30, 60
DS = L / NB
DZ = 0.90 / 55                                  # vertical cell size of the stored mesh


def load(tag, name):
    with zipfile.ZipFile(f'{C}/mimic3_cache_{tag}.npz') as z:
        b = z.read(name + '.npy')
    hl = struct.unpack('<H', b[8:10])[0]
    hdr = ast.literal_eval(b[10:10 + hl].decode('latin1'))
    d = b[10 + hl:]
    return hdr['shape'], struct.unpack('<%dd' % (len(d) // 8), d)


def fund(ts, xs, T):
    w, n = 2 * math.pi / T, len(ts)
    m = sum(xs) / n
    a = 2 / n * sum((x - m) * math.cos(w * t) for t, x in zip(ts, xs))
    b = 2 / n * sum((x - m) * math.sin(w * t) for t, x in zip(ts, xs))
    return math.hypot(a, b), math.degrees(math.atan2(-b, a))


RUNS = [('H040T20-cd3', 2.0), ('H040T20-cd4', 2.0), ('H040T20-cd5', 2.0),
        ('H070T15-cd4', 1.5), ('H070T25-cd3', 2.5), ('H110T20-cd2.4', 2.0)]

print("1-2. last three periods; velocities in cm/s, forces in mN, moments in mN m")
print(f"{'run':15s} {'u_samp tip':>10s} {'u_samp mean':>11s} {'u_stem mean':>11s} {'u_stem max':>10s} {'u_stem min':>10s} "
      f"{'F max':>7s} {'F min':>7s} {'F range':>8s} {'M range':>8s} {'z_c/l':>6s} {'tip rng mm':>10s}")
res = {}
for tag, T in RUNS:
    _, t = load(tag, 'times')
    (nt, nb, _), W = load(tag, 'W')
    _, F = load(tag, 'almForce')
    _, U = load(tag, 'fluidU')
    (_, nz, _), Uc = load(tag, 'Ucol')
    idx = [i for i, x in enumerate(t) if x > t[-1] - 3 * T + 1e-6]
    ts = [t[i] for i in idx]
    # beam cell j: j = 0 is the tip, s (arc length from the root) = L - (j + 1/2) ds
    s = [L - (j + 0.5) * DS for j in range(nb)]
    kz = [k for k in range(nz) if (k + 0.5) * DZ <= L]                  # column cells over the stem height
    us_tip = [U[(i * nb) * 3] for i in idx]
    us_mean = [sum(U[(i * nb + j) * 3] for j in range(nb)) / nb for i in idx]
    uc_mean = [sum(Uc[(i * nz + k) * 3] for k in kz) / len(kz) for i in idx]
    Fb = [-sum(F[(i * nb + j) * 3] for j in range(nb)) * DS for i in idx]              # force on the stem
    # moment about the root of the horizontal load, lever arm = height of the deformed cell above the root
    Mb = [-sum(F[(i * nb + j) * 3] * (s[j] + W[(i * nb + j) * 3 + 2]) for j in range(nb)) * DS for i in idx]
    ip = max(range(len(Fb)), key=lambda k: Fb[k])
    tip = [W[(i * nb) * 3] for i in idx]
    a_tip, _ = fund(ts, us_tip, T)
    a_mean, _ = fund(ts, us_mean, T)
    a_col, _ = fund(ts, uc_mean, T)
    res[tag] = dict(tip=max(tip) - min(tip), ucmax=max(uc_mean), ucmin=min(uc_mean), acol=a_col)
    print(f"{tag:15s} {100*a_tip:10.2f} {100*a_mean:11.2f} {100*a_col:11.2f} {100*max(uc_mean):10.2f} {100*min(uc_mean):10.2f} "
          f"{1e3*max(Fb):7.2f} {1e3*min(Fb):7.2f} {1e3*(max(Fb)-min(Fb)):8.2f} {1e3*(max(Mb)-min(Mb)):8.3f} "
          f"{Mb[ip]/Fb[ip]/L:6.3f} {1e3*(max(tip)-min(tip)):10.2f}")

print("\n3. captured fraction of the measured tip range (measured values from the paper's tables)")
tab = [  # tag, T, u_w sim, u_w meas (cm/s), a_w meas (cm), measured dx/a_w
    ('H040T20-cd4', 2.0, 7.7, 7.7, 2.5, 1.41), ('H070T15-cd4', 1.5, 13.1, 11.2, 2.7, 2.41),
    ('H070T25-cd3', 2.5, 14.0, 12.7, 5.0, 1.48), ('H110T20-cd2.4', 2.0, 19.3, 22.0, 7.0, 2.21)]
print(f"{'run':15s} {'dx/a_w sim':>10s} {'meas':>6s} {'raw':>6s} {'linear':>7s} {'quadratic':>10s}")
for tag, T, us, um, aw, meas in tab:
    r = res[tag]['tip'] / (aw / 100) / meas
    print(f"{tag:15s} {res[tag]['tip']/(aw/100):10.2f} {meas:6.2f} {100*r:5.0f}% {100*r*um/us:6.0f}% {100*r*(um/us)**2:9.0f}%")

print("\n4. first bending period and dynamic amplification 1/(1-(Tn/T)^2), undamped")
EI, mb = 2.2e9 * 0.008 * 0.0016**3 / 12, 1090 * 0.008 * 0.0016
ma = 1000 * math.pi * 0.008**2 / 4              # added mass of a flat strip of width 8 mm, CM = 1
for name, m in (('model (no added mass)', mb), ('with added mass', mb + ma)):
    Tn = 2 * math.pi / (1.8751**2 * math.sqrt(EI / (m * L**4)))
    print(f"  {name:22s} Tn = {Tn:.3f} s : " + ", ".join(f"T={T}: {1/(1-(Tn/T)**2):.3f}" for T in (2.0, 1.5, 2.5)))
print(f"  EI = {EI:.6f} N m^2, structural mass {mb:.5f} kg/m, added mass {ma:.5f} kg/m")
