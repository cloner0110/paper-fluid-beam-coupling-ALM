# Reference data

Reference data from the literature against which the three coupled benchmarks of the paper are
compared. The values were read from the figures of the cited articles and are stored here as
they are used for the figures and tables of the paper. Each directory carries the name of the
matching case in `cases/`.

The curves were digitised with [WebPlotDigitizer](https://automeris.io). The marker values of
Figures 5 and 12(b) of Jacobsen et al. (2019) were read from the vector graphics of the
published article, as the headers of those two files state, and the values of its Figures 14(a)
and 14(c) were read from the colour maps, as described below.

## beamInChannel

Zhang, Liu & Khoo (2012), *Int. J. Numer. Methods Eng.* 90, 1292-1320,
doi:10.1002/nme.4299.

| File | Content | Columns |
|---|---|---|
| `zhang2012_tip_displacement.dat` | History of the horizontal tip displacement of the beam | time (s), displacement (m) |

## oscillatingBeam

Zhang & Gay (2007), *J. Fluids Struct.* 23, 839-857, doi:10.1016/j.jfluidstructs.2007.01.001,
Figures 13 and 14. One file per (Re, St) pair, named after the case in `cases/oscillatingBeam`.

| File | Re | St | Columns |
|---|---|---|---|
| `C1_Re10_St1.csv` | 10 | 1.0 | time (s), horizontal position of the tip (cm) |
| `C2_Re1_St1.csv` | 1 | 1.0 | as above |
| `C3_Re1_St05.csv` | 1 | 0.5 | as above |
| `C4_Re10_St05.csv` | 10 | 0.5 | as above |

The leaflet root is at 2 cm, so the tip displacement in mm is `(position - 2) * 10`. The files
hold the digitised points as picked, without smoothing. The scatter of the digitised points is
0.04 to 0.07 mm.

## flexibleVegetation

Jacobsen, Bakker, Uijttewaal & Uittenbogaard (2019), *J. Fluid Mech.* 880, 1036-1069,
doi:10.1017/jfm.2019.739. Mimic 3, stem length l = 0.30 m.

| File | Source | Content | Columns |
|---|---|---|---|
| `mimic3_fig14d_tip.csv` | Figure 14(d) | Horizontal stem displacement at s/l = 1.00, wave H040T20 | t/T, x_s/l |
| `mimic3_fig14d_s0.75.csv` | Figure 14(d) | The same at s/l = 0.75 | t/T, x_s/l |
| `mimic3_fig14d_s0.50.csv` | Figure 14(d) | The same at s/l = 0.50 | t/T, x_s/l |
| `mimic3_fig14d_s0.25.csv` | Figure 14(d) | The same at s/l = 0.25 | t/T, x_s/l |
| `mimic3_fig14ac_force_shear.csv` | Figures 14(a) and 14(c) | Distributed total force and shear force at seven heights, base shear and root bending moment, wave H040T20 | see file header |
| `mimic3_fig5_metrics_l030.csv` | Figure 5 | Tip motion about its time mean, normalised by the wave excursion a_w, per wave condition | see file header |
| `mimic3_fig12b_cd_l030.csv` | Figure 12(b) | Fitted drag coefficient against KC, per wave condition | see file header |

The values of Figures 14(a) and 14(c) were read from the colour maps through their colour bars. The
five labelled ticks of each bar fix a linear scale, and every pixel of the map takes the value of
the nearest bar colour. The bars run to about +-143 mN/m and +-28 mN, and the integral of the force
map reproduces the shear map to within about 1 mN.

Here `s` is the arc length from the clamped root, `x_s` the horizontal displacement of the stem
and `T` the wave period. The time axis of Figure 14(d) is that of the experiment, which starts
at t/T = 81.
